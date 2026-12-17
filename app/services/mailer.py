"""Report emails through Microsoft Graph, sent from a teacher's (or a shared) Microsoft 365 mailbox.

Setup (see DEPLOY.md): IT registers an app in Azure (public client flows on,
delegated Mail.Send + offline_access [+ Mail.Send.Shared for a shared mailbox]),
the server gets MI_MS_CLIENT_ID and MI_MS_TENANT_ID, and each teacher connects their
own mailbox once on 发件邮箱 (/mailbox) by signing in with a code at Microsoft's page.
Every connected mailbox is kept; the send page picks which one a batch goes out from.
No password or client secret is stored; the refresh tokens are encrypted in the DB.
"""

import base64
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

from cryptography.fernet import Fernet, InvalidToken

EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z]{2,}$")
# Graph's sendMail takes attachments inline up to ~4 MB per request (base64 adds a third).
MAX_ATTACH_BYTES = 2_800_000


class MailError(Exception):
    pass


class NeedsReconnect(MailError):
    """The stored sign-in no longer works (password changed, expired, revoked)."""


# ---------- addresses / text ----------

def split_emails(text):
    """'a@x.com; B@y.com, a@x.com' -> (['a@x.com', 'B@y.com'], ['bad tokens'])."""
    good, bad, seen = [], [], set()
    for tok in re.split(r"[,;\s]+", text or ""):
        tok = tok.strip().strip("<>")
        if not tok:
            continue
        if not EMAIL_RE.match(tok):
            bad.append(tok)
            continue
        if tok.lower() not in seen:
            seen.add(tok.lower())
            good.append(tok)
    return good, bad


def fill(template, values):
    """Replace {name}-style placeholders; unknown braces are left as typed."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), template or "")


def default_bcc():
    return os.environ.get("MI_MAIL_BCC", "").strip()


# ---------- configuration ----------

def _cfg():
    return {
        "client_id": os.environ.get("MI_MS_CLIENT_ID", "").strip(),
        # optional: only when the Azure app is given a secret (then its redirect address is of the "Web" kind)
        "client_secret": os.environ.get("MI_MS_CLIENT_SECRET", "").strip(),
        "tenant_id": os.environ.get("MI_MS_TENANT_ID", "").strip(),
        "login": os.environ.get("MI_MS_LOGIN_BASE", "https://login.microsoftonline.com").rstrip("/"),
        "graph": os.environ.get("MI_MS_GRAPH_BASE", "https://graph.microsoft.com").rstrip("/"),
    }


def is_configured():
    c = _cfg()
    return bool(c["client_id"] and c["tenant_id"])


def _client(extra):
    """The fields every token request carries."""
    c = _cfg()
    d = {"client_id": c["client_id"], **extra}
    if c["client_secret"]:
        d["client_secret"] = c["client_secret"]
    return d


def redirect_uri(request_base=""):
    """Where Microsoft sends a teacher back after the sign-in page, or "" when the site has no https
    address (Microsoft only returns to https). First match: MI_MS_REDIRECT_BASE, an https MI_PUBLIC_URL,
    the server's https tunnel address, the address this request came in on."""
    cands = [os.environ.get("MI_MS_REDIRECT_BASE", ""), os.environ.get("MI_PUBLIC_URL", "")]
    try:
        with open(os.environ.get("MI_TUNNEL_URL_FILE", "/var/lib/mockinterview/tunnel_url.txt")) as f:
            cands.append(f.read())
    except OSError:
        pass
    cands.append(request_base or "")
    test = os.environ.get("MI_MS_LOGIN_BASE", "").startswith("http://127.0.0.1")  # local tests only
    for c in cands:
        c = c.strip().rstrip("/")
        if re.fullmatch(r"https://[A-Za-z0-9.\-]+(:\d+)?", c) or (test and re.fullmatch(r"http://127\.0\.0\.1:\d+", c)):
            return c + "/mailbox/callback"
    return ""


def _scopes(sender):
    s = ["https://graph.microsoft.com/Mail.Send", "https://graph.microsoft.com/User.Read", "offline_access"]
    if sender:
        s.append("https://graph.microsoft.com/Mail.Send.Shared")
    return " ".join(s)


# ---------- token encryption ----------

def _fernet():
    from ..auth import _secret

    secret = _secret()
    if isinstance(secret, str):
        secret = secret.encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"mail-token:" + secret).digest()))


def _enc(text):
    return _fernet().encrypt(text.encode()).decode() if text else ""


def _dec(text):
    if not text:
        return ""
    try:
        return _fernet().decrypt(text.encode()).decode()
    except (InvalidToken, ValueError):
        return ""  # MI_SECRET_KEY changed -> treated as not connected


# ---------- HTTP ----------

def _request(method, url, data=None, headers=None, form=False):
    body = None
    headers = dict(headers or {})
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read()
        status = e.code
    except urllib.error.URLError as e:
        raise MailError(f"cannot reach Microsoft: {e.reason}") from e
    try:
        payload = json.loads(raw) if raw else {}
    except ValueError:
        payload = {"raw": raw[:300].decode("utf-8", "replace")}
    return status, payload


def _token_url():
    c = _cfg()
    return f"{c['login']}/{urllib.parse.quote(c['tenant_id'])}/oauth2/v2.0/token"


def _graph_error(payload):
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, dict):
        return f"{err.get('code', '')}: {err.get('message', '')}".strip(": ")
    if isinstance(err, str):
        return f"{err}: {payload.get('error_description', '')}".split("\r\n")[0]
    return str(payload)[:300]


# ---------- the stored connections ----------
# One row per connected mailbox. A row with no account yet is a teacher's sign-in in progress.

def _get(db, account_id, lock=False):
    from ..models import MailAccount

    q = db.query(MailAccount).filter_by(id=int(account_id or 0))
    if lock:
        q = q.with_for_update()
    return q.first()


def _info(row, names):
    live = bool(row.refresh_token and _dec(row.refresh_token))
    return {
        "id": row.id,
        "addr": row.sender or row.account,
        "account": row.account,
        "sender": row.sender,
        "connected": live,
        "owner_id": row.connected_by,
        "owner": names.get(row.connected_by, ""),
        "connected_at": row.connected_at,
        "last_error": row.last_error or "",
    }


def accounts(db, only_connected=False):
    """Every saved mailbox (what the mailbox page and the send page list), by address."""
    from ..models import MailAccount, Teacher

    rows = db.query(MailAccount).filter(MailAccount.account != "").all()
    names = dict(db.query(Teacher.id, Teacher.name).all()) if rows else {}
    out = [_info(r, names) for r in rows]
    if only_connected:
        out = [a for a in out if a["connected"]]
    return sorted(out, key=lambda a: a["addr"].lower())


def account(db, account_id):
    from ..models import Teacher

    row = _get(db, account_id)
    if row is None or not row.account:
        return None
    names = dict(db.query(Teacher.id, Teacher.name).filter(Teacher.id == row.connected_by).all())
    return _info(row, names)


def _pending(db, teacher_id, create=False):
    from ..models import MailAccount

    row = (
        db.query(MailAccount)
        .filter(MailAccount.account == "", MailAccount.connected_by == teacher_id)
        .with_for_update()
        .first()
    )
    if row is None and create:
        row = MailAccount(account="", connected_by=teacher_id)
        db.add(row)
        db.flush()
    return row


def start_sign_in(db, teacher_id, sender=""):
    """Begin Microsoft's sign-in-with-a-code for this teacher. Returns the code and where to type it."""
    if not is_configured():
        raise MailError("MI_MS_CLIENT_ID / MI_MS_TENANT_ID not set on the server")
    c = _cfg()
    st, p = _request(
        "POST",
        f"{c['login']}/{urllib.parse.quote(c['tenant_id'])}/oauth2/v2.0/devicecode",
        {"client_id": c["client_id"], "scope": _scopes(sender)},
        form=True,
    )
    if st != 200 or "device_code" not in p:
        raise MailError(_graph_error(p))
    row = _pending(db, teacher_id, create=True)
    row.pending_code = _enc(p["device_code"])
    row.pending_sender = sender
    row.pending_until = dt.datetime.now() + dt.timedelta(seconds=int(p.get("expires_in", 900)))
    db.commit()
    return {
        "user_code": p["user_code"],
        "verification_uri": p.get("verification_uri", "https://microsoft.com/devicelogin"),
        "interval": int(p.get("interval", 5)),
        "expires_in": int(p.get("expires_in", 900)),
    }


def poll_sign_in(db, teacher_id):
    """-> ('pending' | 'slow_down' | 'ok' | 'expired' | 'declined' | 'none' | 'error', error text or the address)."""
    from ..models import MailAccount

    row = _pending(db, teacher_id)
    code = _dec(row.pending_code) if row is not None else ""
    if not code or code.startswith("{"):  # "{": a sign-in through the Microsoft page is under way instead
        db.commit()
        return "none", ""
    if row.pending_until and row.pending_until < dt.datetime.now():
        db.delete(row)
        db.commit()
        return "expired", ""
    c = _cfg()
    st, p = _request(
        "POST",
        _token_url(),
        _client({"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": code}),
        form=True,
    )
    if st != 200:
        err = p.get("error", "")
        if err in ("authorization_pending", "slow_down"):
            db.commit()
            return ("pending" if err == "authorization_pending" else "slow_down"), ""
        db.delete(row)
        db.commit()
        if err == "expired_token":
            return "expired", ""
        if err in ("authorization_declined", "access_denied"):
            return "declined", _graph_error(p)
        return "error", _graph_error(p)

    return _store(db, row, teacher_id, p)


def _store(db, row, teacher_id, p):
    """Keeps the tokens Microsoft just issued for this teacher's sign-in (row: their sign-in in progress)."""
    from ..models import MailAccount

    c = _cfg()
    access = p["access_token"]
    gs, me = _request("GET", f"{c['graph']}/v1.0/me?$select=mail,userPrincipalName", headers={"Authorization": f"Bearer {access}"})
    acct = ((me.get("mail") or me.get("userPrincipalName") or "") if gs == 200 else "").strip()
    sender = row.pending_sender or ""
    if not acct or not p.get("refresh_token"):
        db.delete(row)
        db.commit()
        return "error", ("no refresh token returned (offline_access permission missing?)" if acct else "could not read the mailbox address")
    # the same mailbox connected before (by anyone): refresh that entry instead of keeping two
    same = [
        r for r in db.query(MailAccount).filter(MailAccount.account != "", MailAccount.id != row.id).with_for_update().all()
        if r.account.lower() == acct.lower() and (r.sender or "").lower() == sender.lower()
    ]
    if same:
        db.delete(row)
        row = same[0]
    row.account = acct
    row.sender = sender
    row.access_token = _enc(access)
    row.refresh_token = _enc(p["refresh_token"])
    row.expires_at = dt.datetime.now() + dt.timedelta(seconds=int(p.get("expires_in", 3600)))
    row.pending_code = ""
    row.pending_sender = ""
    row.pending_until = None
    row.connected_by = teacher_id
    row.connected_at = dt.datetime.now()
    row.last_error = ""
    db.commit()
    return "ok", sender or acct


# ---------- sign-in on Microsoft's own page (needs an https address to come back to) ----------

def start_redirect(db, teacher_id, uri, back, sender=""):
    """-> the Microsoft sign-in address to send this teacher to. uri: redirect_uri(); back: the site
    address the teacher is using, to land on afterwards."""
    if not is_configured():
        raise MailError("MI_MS_CLIENT_ID / MI_MS_TENANT_ID not set on the server")
    verifier = secrets.token_urlsafe(48)
    secret = secrets.token_urlsafe(24)
    row = _pending(db, teacher_id, create=True)
    row.pending_code = _enc(json.dumps({"v": verifier, "s": secret, "r": uri, "b": back}))
    row.pending_sender = sender
    row.pending_until = dt.datetime.now() + dt.timedelta(minutes=15)
    db.commit()
    c = _cfg()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    q = {
        "client_id": c["client_id"], "response_type": "code", "redirect_uri": uri, "response_mode": "query",
        "scope": _scopes(sender), "state": f"{row.id}.{secret}", "prompt": "select_account",
        "code_challenge": challenge, "code_challenge_method": "S256",
    }
    return f"{c['login']}/{urllib.parse.quote(c['tenant_id'])}/oauth2/v2.0/authorize?" + urllib.parse.urlencode(q)


def finish_redirect(db, state, code, error=""):
    """Microsoft sent the teacher back. -> (state as poll_sign_in, error text or the address, where to land)."""
    from ..models import MailAccount

    rid, _, secret = (state or "").partition(".")
    row = db.query(MailAccount).filter_by(id=int(rid)).with_for_update().first() if rid.isdigit() else None
    try:
        pend = json.loads(_dec(row.pending_code)) if row is not None and not row.account else {}
    except ValueError:
        pend = {}
    if not pend or not secret or not secrets.compare_digest(str(pend.get("s", "")), secret):
        db.commit()
        return "none", "", ""
    back = pend.get("b", "")
    if error or not code:
        db.delete(row)
        db.commit()
        return ("declined" if "access_denied" in error else "error"), error, back
    if row.pending_until and row.pending_until < dt.datetime.now():
        db.delete(row)
        db.commit()
        return "expired", "", back
    st, p = _request(
        "POST",
        _token_url(),
        _client({"grant_type": "authorization_code", "code": code, "redirect_uri": pend["r"], "code_verifier": pend["v"]}),
        form=True,
    )
    if st != 200:
        db.delete(row)
        db.commit()
        return "error", _graph_error(p), back
    return (*_store(db, row, row.connected_by, p), back)


def disconnect(db, account_id):
    """Forgets a mailbox: its stored sign-in is deleted."""
    row = _get(db, account_id, lock=True)
    if row is not None:
        db.delete(row)
    db.commit()


def _access_token(db, account_id):
    """A valid access token for that mailbox, refreshing (and storing the rotated refresh token) when needed.
    The row lock keeps two workers from refreshing at once."""
    row = _get(db, account_id, lock=True)
    if row is None or not row.account:
        db.commit()
        raise NeedsReconnect("mailbox not connected")
    access = _dec(row.access_token)
    if access and row.expires_at and row.expires_at > dt.datetime.now() + dt.timedelta(seconds=120):
        db.commit()
        return access, row.sender
    refresh = _dec(row.refresh_token)
    if not refresh:
        db.commit()
        raise NeedsReconnect("mailbox not connected")
    c = _cfg()
    st, p = _request(
        "POST",
        _token_url(),
        _client({"grant_type": "refresh_token", "refresh_token": refresh, "scope": _scopes(row.sender)}),
        form=True,
    )
    if st != 200:
        msg = _graph_error(p)
        if p.get("error") in ("invalid_grant", "interaction_required", "invalid_client", "unauthorized_client"):
            row.access_token = row.refresh_token = ""
            row.last_error = msg
            db.commit()
            raise NeedsReconnect(msg)
        db.commit()
        raise MailError(msg)
    row.access_token = _enc(p["access_token"])
    if p.get("refresh_token"):
        row.refresh_token = _enc(p["refresh_token"])
    row.expires_at = dt.datetime.now() + dt.timedelta(seconds=int(p.get("expires_in", 3600)))
    row.last_error = ""
    db.commit()
    return p["access_token"], row.sender


def send(db, account_id, to, bcc, subject, body, attachments):
    """Sends one email from that saved mailbox. attachments: [(filename, bytes)].
    BCC recipients are hidden from the other recipients (Graph bccRecipients)."""
    if not is_configured():
        raise MailError("MI_MS_CLIENT_ID / MI_MS_TENANT_ID not set on the server")
    total = sum(len(d) for _, d in attachments)
    if total > MAX_ATTACH_BYTES:
        raise MailError(f"attachments too large ({total // 1024} KB, limit {MAX_ATTACH_BYTES // 1024} KB)")
    token, sender = _access_token(db, account_id)
    msg = {
        "subject": subject,
        "body": {"contentType": "Text", "content": body},
        "toRecipients": [{"emailAddress": {"address": a}} for a in to],
        "bccRecipients": [{"emailAddress": {"address": a}} for a in bcc],
        "attachments": [
            {
                "@odata.type": "#microsoft.graph.fileAttachment",
                "name": name,
                "contentType": "application/pdf",
                "contentBytes": base64.b64encode(data).decode(),
            }
            for name, data in attachments
        ],
    }
    if sender:
        msg["from"] = {"emailAddress": {"address": sender}}
    c = _cfg()
    path = f"/v1.0/users/{urllib.parse.quote(sender)}/sendMail" if sender else "/v1.0/me/sendMail"
    st, p = _request(
        "POST",
        c["graph"] + path,
        {"message": msg, "saveToSentItems": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    if st not in (200, 202):
        raise MailError(f"Microsoft mail service: HTTP {st} {_graph_error(p)}".strip())


def keep_alive(db):
    """Refresh every stored sign-in now (run daily by deploy/mockinterview-mailrefresh.timer),
    so a long break between sessions never lets one expire from disuse.
    -> a summary line; raises MailError when any mailbox could not be refreshed."""
    from ..models import MailAccount

    if not is_configured():
        return "not connected"
    ids = [a["id"] for a in accounts(db, only_connected=True)]
    db.commit()
    if not ids:
        return "not connected"
    failed = []
    for i in ids:
        try:
            row = db.query(MailAccount).filter_by(id=i).with_for_update().first()
            row.expires_at = None  # force a refresh
            db.commit()
            _access_token(db, i)
        except MailError as e:
            db.rollback()
            failed.append(f"#{i}: {e}")
    if failed:
        raise MailError(f"{len(failed)} of {len(ids)} mailboxes need attention - " + "; ".join(failed)[:500])
    return f"refreshed {len(ids)}"
