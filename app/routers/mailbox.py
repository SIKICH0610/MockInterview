"""Sender mailboxes: every teacher connects their own Microsoft 365 mailbox here; the report email
page (admin) then picks which saved mailbox a batch is sent from. A teacher manages their own
mailbox, an admin any of them."""

import re
from urllib.parse import quote

from fastapi import APIRouter, Body, Depends, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..i18n import t
from ..services import mailer
from ..templating import templates

router = APIRouter(prefix="/mailbox")


def _back(msg=""):
    return RedirectResponse("/mailbox" + (f"?msg={quote(msg)}" if msg else ""), status_code=303)


def _here(request):
    """The site address this teacher is using right now (to come back to after Microsoft's page)."""
    h = request.headers
    proto = (h.get("x-forwarded-proto") or request.url.scheme).split(",")[0].strip()
    host = (h.get("x-forwarded-host") or h.get("host") or request.url.netloc).split(",")[0].strip()
    base = f"{proto}://{host}"
    return base if re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d+)?", base) else ""


def _plain(err, redirect=False):
    """Microsoft's error text in words a teacher can act on."""
    err = err or ""
    if "AADSTS7000218" in err:
        return t("mailbox.err_web_type") if redirect else t("mailbox.err_public_client")
    if "AADSTS9002327" in err:
        return t("mailbox.err_spa_type")
    if any(k in err for k in ("AADSTS65001", "AADSTS90094", "AADSTS900941", "consent_required")):
        return t("mailbox.err_consent")
    return err[:400]


def _mine(request, db, account_id):
    """The saved mailbox when this teacher may manage it, else None."""
    me = request.state.teacher
    a = mailer.account(db, account_id)
    if a is None or not (me.role == "admin" or a["owner_id"] == me.id):
        return None
    return a


@router.get("")
def mailbox_page(request: Request, msg: str = "", db: Session = Depends(get_db)):
    me = request.state.teacher
    rows = mailer.accounts(db)
    for a in rows:
        a["mine"] = a["owner_id"] == me.id
    if me.role != "admin":
        rows = [a for a in rows if a["mine"]]
    rows.sort(key=lambda a: (not a["mine"], a["addr"].lower()))
    db.commit()
    return templates.TemplateResponse(
        request,
        "mailbox.html",
        {"configured": mailer.is_configured(), "accounts": rows, "msg": msg, "is_admin": me.role == "admin",
         "redirect_uri": mailer.redirect_uri(_here(request)),
         "active": "admin" if me.role == "admin" else "home"},
    )


@router.get("/go")
def mailbox_go(request: Request, sender: str = "", db: Session = Depends(get_db)):
    """One click: straight to Microsoft's sign-in page; Microsoft sends the teacher back to /mailbox/callback."""
    here = _here(request)
    uri = mailer.redirect_uri(here)
    if not uri:
        return _back(t("mailbox.no_https"))
    sender = sender.strip()
    if sender:
        good, bad = mailer.split_emails(sender)
        if bad or len(good) != 1:
            return _back(t("msg.email_bad").format(bad=sender))
        sender = good[0]
    try:
        url = mailer.start_redirect(db, request.state.teacher.id, uri, here, sender)
    except mailer.MailError as e:
        return _back(str(e))
    return RedirectResponse(url, status_code=303)


@router.get("/callback")
def mailbox_callback(code: str = "", state: str = "", error: str = "", error_description: str = "",
                     db: Session = Depends(get_db)):
    """Microsoft returns here (always on the https address, where the teacher may not be signed in to the
    site, so this route is public: the one-time state says whose sign-in it is)."""
    try:
        result, detail, back = mailer.finish_redirect(db, state, code, (error + ": " + error_description) if error else "")
    except mailer.MailError as e:
        result, detail, back = "error", str(e), ""
    if result == "ok":
        msg = t("mailbox.connected").format(addr=detail)
    elif result == "none":
        msg = t("mailbox.expired")
    elif result == "expired":
        msg = t("mailbox.expired")
    elif result == "declined":
        msg = t("mailbox.declined")
    else:
        msg = _plain(detail, redirect=True)
    return RedirectResponse(f"{back}/mailbox?msg={quote(msg)}", status_code=303)


@router.post("/start")
def mailbox_start(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    sender = str(payload.get("sender") or "").strip()
    if sender:
        good, bad = mailer.split_emails(sender)
        if bad or len(good) != 1:
            return JSONResponse(status_code=400, content={"ok": False, "error": t("msg.email_bad").format(bad=sender)})
        sender = good[0]
    try:
        info = mailer.start_sign_in(db, request.state.teacher.id, sender)
    except mailer.MailError as e:
        return JSONResponse(status_code=502, content={"ok": False, "error": str(e)})
    return {"ok": True, **info}


@router.post("/poll")
def mailbox_poll(request: Request, db: Session = Depends(get_db)):
    try:
        state, detail = mailer.poll_sign_in(db, request.state.teacher.id)
    except mailer.MailError as e:
        return JSONResponse(status_code=502, content={"state": "error", "error": str(e)})
    if state == "ok":
        return {"state": state, "addr": detail}
    detail = _plain(detail)
    return {"state": state, "error": detail}


@router.post("/{aid}/disconnect")
def mailbox_disconnect(aid: int, request: Request, db: Session = Depends(get_db)):
    a = _mine(request, db, aid)
    if a is None:
        return _back(t("mailbox.not_yours"))
    mailer.disconnect(db, aid)
    return _back(t("mailbox.disconnected").format(addr=a["addr"]))


@router.post("/{aid}/test")
def mailbox_test(aid: int, request: Request, to: str = Form(...), db: Session = Depends(get_db)):
    a = _mine(request, db, aid)
    if a is None:
        return _back(t("mailbox.not_yours"))
    good, bad = mailer.split_emails(to)
    if bad or not good:
        return _back(t("msg.email_bad").format(bad=to))
    try:
        mailer.send(db, aid, good, [], t("mailbox.test_subject"), t("mailbox.test_body"), [])
    except mailer.NeedsReconnect:
        return _back(t("mailbox.reconnect_needed"))
    except mailer.MailError as e:
        return _back(f"{t('mailbox.test_failed')}: {e}")
    return _back(t("mailbox.test_sent").format(to=", ".join(good)))
