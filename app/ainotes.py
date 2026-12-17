"""Teachers' short notes rewritten for parents.

A teacher's note is often a fragment ("can count herself, explain well"). For the parent view each note
gets one plain sentence in English and Chinese, saying the same thing and nothing more (rules: the prompt
in app/services/ai.py). The teacher's own words are never changed.

- A note is rewritten once and kept. It is made again only when the note or the result it belongs to changes.
- Wording a teacher edited is never overwritten automatically.
- A placeholder ("N/A", "not observed") is skipped; a note the AI cannot understand is marked unclear.
  In both cases parents see nothing for that note.
- The child's name is not sent: notes go out with CHILD in its place, and the name is put back here.
"""
import hashlib
import re
from datetime import datetime

PLACEHOLDER = re.compile(r"^\W*(n\s*/?\s*a|none|nil|no comment|nothing|ok|okay|hi|test|-+|not observed\b.*|not here\b.*|absent\b.*|无|没有|未观察.*)\W*$", re.I)
SCORE_WORDS = {2: "full marks (did it independently)", 1: "partial (after guidance / partly right)", 0: "not yet (0)"}


def first_name(st):
    return (st.name or "").split()[0] if (st.name or "").strip() else "The child"


def _hash(note, context):
    return hashlib.sha1((note.strip() + "|" + context).encode("utf-8")).hexdigest()


def sources(db, st):
    """Every note of this child that the report shows: [{"key", "note", "context"}], in report order."""
    from . import bank as qbank
    from .models import Event, ItemRecord, Question, StageObs
    from .stage_defs import paper_prompts

    s = st.session
    paper_id = s.paper_id or qbank.default_paper_id(db)
    out = []
    recs = {r.code: r for r in db.query(ItemRecord).filter_by(student_id=st.id).all()}
    for q in db.query(Question).filter_by(paper_id=paper_id, version=st.level).order_by(Question.sort).all():
        r = recs.get(q.code)
        if r is None or not (r.note or "").strip():
            continue
        if r.status == "not_observed":
            res = "not observed"
        elif r.status == "not_completed":
            res = "offered but not completed"
        else:
            res = SCORE_WORDS.get(r.academic, "no score")
            if q.trial_max and r.trial is not None:
                res += f"; {r.trial} of {q.trial_max} items right"
            if q.has_expression and r.expression is not None:
                res += f"; explaining aloud {r.expression} of 2"
        out.append({"key": f"task:{q.code}", "note": r.note.strip(),
                    "context": f"{q.domain} task - {q.ability} - \"{q.title}\". Result: {res}."})
    prompts = {}
    for o in db.query(StageObs).filter_by(student_id=st.id).order_by(StageObs.created_at, StageObs.id).all():
        if o.dim or not (o.note or "").strip():
            continue
        ctx = f"Group activity \"{o.stage}\"."
        if o.prompt_index:
            if o.stage not in prompts:
                prompts[o.stage] = paper_prompts(db, paper_id, o.stage)
            ps = prompts[o.stage]
            asked = ps[o.prompt_index - 1] if 0 < o.prompt_index <= len(ps) else ""
            how = {"independent": "answered on their own", "prompted": "answered after a prompt", "none": "did not answer"}.get(o.response, o.response)
            ctx += f" The teacher asked the group: \"{asked}\". The child {how}. The note is what the child said or did."
        elif o.response:
            ctx += f" Recorded: {o.response}."
        out.append({"key": f"obs:{o.id}", "note": o.note.strip(), "context": ctx})
    for ev in db.query(Event).filter_by(student_id=st.id).order_by(Event.created_at, Event.id).all():
        if not (ev.reason or "").strip():
            continue
        if ev.followed:
            ctx = (f"The child was distracted {ev.count or 1} time(s) during \"{ev.stage}\" and "
                   + ("came back after a reminder." if ev.followed == "yes" else "did not come back after a reminder."))
        else:
            ctx = f"A behaviour note during \"{ev.stage}\"."
        out.append({"key": f"ev:{ev.id}", "note": ev.reason.strip(), "context": ctx})
    return out


def state(db, st):
    """{key: {"note", "status": ok | unclear | skip | missing | stale, "en", "zh", "edited"}} and the counts."""
    from .models import AiNote

    rows = {r.key: r for r in db.query(AiNote).filter_by(student_id=st.id).all()}
    out = {}
    for src in sources(db, st):
        r = rows.get(src["key"])
        h = _hash(src["note"], src["context"])
        if r is None:
            status = "missing"
        elif r.src_hash != h:
            status = "stale"
        else:
            status = r.status or "ok"
        out[src["key"]] = {"note": src["note"], "status": status, "en": r.text_en if r else "", "zh": r.text_zh if r else "",
                           "edited": bool(r and r.edited), "changed": bool(r and r.edited and r.src_hash != h)}
        if r is not None and r.edited:  # a teacher's wording stays, even when the note changed afterwards
            out[src["key"]]["status"] = "ok"
    counts = {k: sum(1 for v in out.values() if v["status"] == k) for k in ("ok", "unclear", "skip", "missing", "stale")}
    return out, counts


def generate(db, st, keys=None, teacher_id=None):
    """Write the parent wording for every note that has none or whose note changed (or for `keys`, again).
    Returns (ok, error code or "", number written)."""
    from .models import AiNote
    from .services import ai

    rows = {r.key: r for r in db.query(AiNote).filter_by(student_id=st.id).all()}
    name = first_name(st)
    name_re = re.compile(r"\b(" + "|".join(re.escape(p) for p in (st.name or "").split() if len(p) > 1) + r")\b", re.I) if (st.name or "").strip() else None
    todo, ids = [], {}
    for src in sources(db, st):
        r = rows.get(src["key"])
        h = _hash(src["note"], src["context"])
        forced = keys is not None and src["key"] in keys
        if not forced and (keys is not None or (r is not None and (r.edited or r.src_hash == h))):
            continue
        if r is None:
            r = AiNote(student_id=st.id, key=src["key"])
            db.add(r)
            rows[src["key"]] = r
        r.src_hash, r.teacher_id, r.updated_at = h, teacher_id, datetime.now()
        if PLACEHOLDER.match(src["note"]):
            r.text_en, r.text_zh, r.status, r.edited = "", "", "skip", False
            continue
        nid = f"n{len(todo) + 1}"
        ids[nid] = r
        todo.append({"id": nid, "context": src["context"], "note": name_re.sub("CHILD", src["note"]) if name_re else src["note"]})
    if todo:
        ok, res = ai.rewrite_notes(todo)
        if not ok:
            db.rollback()
            return False, res, 0
        for nid, r in ids.items():
            got = res.get(nid) or {"en": "", "zh": "", "unclear": True}
            r.edited = False
            if got["unclear"]:
                r.text_en, r.text_zh, r.status = "", "", "unclear"
            else:
                r.text_en, r.text_zh, r.status = got["en"].replace("CHILD", name), got["zh"].replace("CHILD", name), "ok"
    db.commit()
    return True, "", len(todo)


def save_edit(db, st, key, lang, text, teacher_id=None):
    """A teacher's own wording for one note, in one language. Empty text = show nothing to parents."""
    from .models import AiNote

    src = next((x for x in sources(db, st) if x["key"] == key), None)
    if src is None:
        return False
    r = db.query(AiNote).filter_by(student_id=st.id, key=key).first()
    if r is None:
        r = AiNote(student_id=st.id, key=key, text_en="", text_zh="")
        db.add(r)
    if lang == "zh":
        r.text_zh = text.strip()
    else:
        r.text_en = text.strip()
    r.src_hash, r.status, r.edited, r.teacher_id, r.updated_at = _hash(src["note"], src["context"]), "ok", True, teacher_id, datetime.now()
    db.commit()
    return True


def ensure(db, st):
    """Called when the parent view or the PDF of a child opens: write, once, whatever has never been written -
    the parent wording of notes that have none (or whose note changed), and the Teacher's View when it is
    still empty. Returns "" or an error code; never raises."""
    from .models import ItemRecord, Summary
    from .services import ai

    err = ""
    try:
        _, counts = state(db, st)
        need_notes = counts["missing"] + counts["stale"] > 0
        sm = db.query(Summary).filter_by(student_id=st.id).first()
        has_results = db.query(ItemRecord.id).filter(ItemRecord.student_id == st.id, ItemRecord.status != None).first() is not None
        need_view = has_results and (sm is None or not ((sm.text or "").strip() or (sm.text_zh or "").strip()))
        if not (need_notes or need_view):
            return ""
        if not ai.is_configured():
            return "not_configured"
        if need_notes:
            ok, e, _ = generate(db, st)
            if not ok:
                err = e
        if need_view:
            from .routers.report import collect_report_facts

            ok, text = ai.draft_teacher_view(collect_report_facts(db, st))
            if ok:
                zok, zh = ai.translate_teacher_view_zh(text)
                sm = db.query(Summary).filter_by(student_id=st.id).first()
                if sm is None:
                    sm = Summary(student_id=st.id)
                    db.add(sm)
                if not ((sm.text or "").strip() or (sm.text_zh or "").strip()):  # nobody wrote one meanwhile
                    sm.text, sm.text_zh = text, (zh if zok else "")
                db.commit()
            else:
                err = err or text
    except Exception as e:  # two views opening at once, a network hiccup: the report still opens
        db.rollback()
        err = err or type(e).__name__
    return err
