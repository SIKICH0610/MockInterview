from datetime import datetime

from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AssessSession, Event, Group, ItemRecord, Review, StageObs, Student, Summary, Teacher

from .. import leave

router = APIRouter(prefix="/api")


def _me(request: Request):
    return getattr(request.state, "teacher", None)


def _require_admin(request: Request):
    me = _me(request)
    if not me or me.role != "admin":
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin only"})
    return None


def _can_touch(me, st):
    """Teachers may only write records for students in their own groups."""
    if me is None:
        return False
    if me.role == "admin":
        return True
    g = st.group
    return bool(g and g.teacher_id == me.id)


FORBIDDEN = {"ok": False, "error": "not your group"}

# A distraction counts under Classroom Skills. Points taken off per distraction:
# 1 when the child followed after a reminder, 2 when they did not.
DISTRACTION_AREA = "CS"
DISTRACTION_POINTS = {"yes": 1, "no": 2}


def dragq_task(q):
    from .. import dragq

    return dragq.parse(q)


def _lock_student(db, student_id):
    """One save at a time per child. On PostgreSQL the second writer waits until the first has
    committed and then works from what was saved - so two people saving the same score at the same
    instant cannot silently overwrite each other (the later one gets the usual "someone else changed
    this" answer), and no duplicate rows are created. Released automatically at commit / rollback."""
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import text

        db.execute(text("SELECT pg_advisory_xact_lock(7240, :k)"), {"k": int(student_id)})


@router.post("/summary/ai")
def ai_summary(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """Draft / polish the Teacher's View with Claude. Returns a draft only;
    the teacher edits and saves it explicitly."""
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    me = _me(request)
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)

    from ..routers.report import collect_report_facts
    from ..services import ai

    facts = collect_report_facts(db, student)
    ok, result = ai.draft_teacher_view(facts, str(payload.get("draft") or ""))
    if not ok:
        return JSONResponse(status_code=200, content={"ok": False, "error": result})
    # The Chinese comment is adapted from the English draft so both PDFs say the
    # same thing. If only this step fails, still return the English draft.
    zh_ok, zh = ai.translate_teacher_view_zh(result)
    out = {"ok": True, "text": result}
    if zh_ok:
        out["text_zh"] = zh
    else:
        out["zh_error"] = zh
    return out


@router.post("/ainotes/generate")
def ainotes_generate(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """Parent wording for a child's notes: writes what is missing or out of date; `keys` writes those again."""
    from .. import ainotes

    student = db.get(Student, _coerce_int(payload.get("student_id")) or 0)
    me = _me(request)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    keys = payload.get("keys")
    keys = [str(k) for k in keys] if isinstance(keys, list) else None
    ok, err, n = ainotes.generate(db, student, keys, me.id if me else None)
    if not ok:
        return {"ok": False, "error": err}
    _, counts = ainotes.state(db, student)
    return {"ok": True, "written": n, "counts": counts}


@router.post("/ainotes/save")
def ainotes_save(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """A teacher's own parent wording for one note (one language)."""
    from .. import ainotes

    student = db.get(Student, _coerce_int(payload.get("student_id")) or 0)
    me = _me(request)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    lang = "zh" if payload.get("lang") == "zh" else "en"
    if not ainotes.save_edit(db, student, str(payload.get("key") or ""), lang, str(payload.get("text") or "")[:1000], me.id if me else None):
        return JSONResponse(status_code=400, content={"ok": False, "error": "no such note"})
    return {"ok": True}


@router.post("/summary/translate")
def ai_translate(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """Re-create the Chinese comment from the (teacher-edited) English one.
    Returns a draft only; the teacher saves it explicitly."""
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    me = _me(request)
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)

    from ..services import ai

    ok, result = ai.translate_teacher_view_zh(str(payload.get("text") or ""))
    if not ok:
        return JSONResponse(status_code=200, content={"ok": False, "error": result})
    return {"ok": True, "text_zh": result}


@router.post("/summary/save")
def save_summary(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    me = _me(request)
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)
    row = db.query(Summary).filter_by(student_id=student_id).first()
    if row is None:
        row = Summary(student_id=student_id)
        db.add(row)
    # Only touch the languages the client sent, so an older page that posts
    # just `text` never wipes the Chinese comment.
    if "text" in payload:
        row.text = str(payload.get("text") or "")
    if "text_zh" in payload:
        row.text_zh = str(payload.get("text_zh") or "")
    row.teacher_id = me.id if me else None
    db.commit()
    return {
        "ok": True,
        "by": me.name if me else "",
        "time": row.updated_at.strftime("%m-%d %H:%M"),
    }


def _serialize_record(rec, db):
    tname = ""
    if rec.teacher_id:
        t = db.get(Teacher, rec.teacher_id)
        tname = t.name if t else ""
    return {
        "student_id": rec.student_id,
        "code": rec.code,
        "status": rec.status,
        "academic": rec.academic,
        "expression": rec.expression,
        "trial": rec.trial,
        "indep": rec.indep,
        "note": rec.note or "",
        "rev": rec.rev,
        "by": tname,
        "drag": rec.drag or "",
        "in_chinese": bool(rec.in_chinese),
    }


def _coerce_int(v):
    if v is None or v == "":
        return None
    return int(v)


@router.get("/teachers/switchable")
def switchable_teachers(request: Request, db: Session = Depends(get_db)):
    me = _me(request)
    if not me or not (me.role == "admin" or getattr(request.state, "admin_return", False)):
        return JSONResponse(status_code=403, content={"ok": False})
    from .. import perm
    from ..auth import parse_token

    # the admin really behind this request (when impersonating a teacher: the one to return to)
    real = me if me.role == "admin" else db.get(Teacher, parse_token(request.cookies.get("admin_auth") or "") or 0)
    teachers = db.query(Teacher).filter_by(active=True).order_by(Teacher.name).all()
    return {
        "ok": True,
        "teachers": [
            {"id": te.id, "name": te.name, "role": te.role}
            for te in teachers
            if te.id != me.id and (perm.can_switch_into(real, te) or (real is not None and te.id == real.id))
        ],
    }


@router.post("/record/upsert")
def upsert_record(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    student_id = int(payload["student_id"])
    code = str(payload["code"])
    client_rev = int(payload.get("rev") or 0)

    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(_me(request), student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)

    rec = db.query(ItemRecord).filter_by(student_id=student_id, code=code).first()

    me = _me(request)
    teacher_id = me.id if me else _coerce_int(payload.get("teacher_id"))
    tname = ""
    if teacher_id:
        t = db.get(Teacher, teacher_id)
        tname = t.name if t else ""

    if rec is not None and client_rev != rec.rev:
        return JSONResponse(
            status_code=409,
            content={"ok": False, "conflict": True, "current": _serialize_record(rec, db)},
        )

    if rec is None:
        rec = ItemRecord(student_id=student_id, code=code, rev=0)
        db.add(rec)

    had_trial, had_academic = rec.trial, rec.academic
    keep_scored = False
    rec.academic = _coerce_int(payload.get("academic"))
    rec.expression = _coerce_int(payload.get("expression"))
    rec.trial = _coerce_int(payload.get("trial"))
    if "indep" in payload:  # counting tasks: done independently or not (older open pages do not send it)
        v = _coerce_int(payload.get("indep"))
        rec.indep = v if v in (0, 1, 2) else None
    # count questions: the score comes from the number right, nothing else (no "after a cue" level)
    from .. import bank as qbank
    from ..models import Question

    s = student.session
    q = db.query(Question).filter_by(paper_id=s.paper_id or qbank.default_paper_id(db), version=student.level, code=code).first()
    if q is not None and q.trial_max and not dragq_task(q):
        if rec.trial is None and had_trial is None and had_academic is not None:
            rec.academic = had_academic  # an older record with a score but no count: keep its score until a count is entered
            keep_scored = True
        else:
            rec.academic = qbank.count_score(q.trial_max, rec.trial)
    status = payload.get("status") or None
    if status not in (None, "scored", "not_observed", "not_completed"):
        status = None
    rec.status = "scored" if keep_scored and status is None else status
    rec.note = str(payload.get("note") or "")
    if "in_chinese" in payload:  # older open pages do not send it: leave it as it is
        rec.in_chinese = bool(payload.get("in_chinese"))
    rec.teacher_id = teacher_id
    rec.rev += 1
    rec.updated_at = datetime.now()
    leave.hold(db, request, me, student)  # this teacher finishes this child before moving on
    db.commit()
    return {"ok": True, "rev": rec.rev, "by": tname, "academic": rec.academic}


@router.post("/leave/unlock")
def leave_unlock(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """An admin code lets the teacher leave a child whose scores or comments are not complete."""
    student = db.get(Student, _coerce_int(payload.get("student_id")) or 0)
    me = _me(request)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    if not leave.code_ok(db, payload.get("code")):
        return JSONResponse(status_code=403, content={"ok": False, "error": "bad_code", "unset": not leave.get_code(db)})
    leave.release(db, request, me, student)
    db.commit()
    return {"ok": True}


@router.post("/drag/check")
def drag_check(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """The teacher tapped Check on a drag-on-tablet task: work out the score from where the child
    put the pieces, and record it as the task score (the teacher can still change it on the card)."""
    import json

    from .. import bank as qbank
    from .. import dragq
    from ..models import Question

    student = db.get(Student, int(payload["student_id"]))
    code = str(payload["code"])
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    me = _me(request)
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    s = student.session
    q = (db.query(Question).filter_by(paper_id=s.paper_id or qbank.default_paper_id(db), version=student.level, code=code).first())
    cfg = dragq.parse(q) if q else None
    if not cfg:
        return JSONResponse(status_code=400, content={"ok": False, "error": "no drag task"})
    placement = payload.get("placement") if isinstance(payload.get("placement"), dict) else {}
    res = dragq.score(cfg, placement)
    _lock_student(db, student.id)
    rec = db.query(ItemRecord).filter_by(student_id=student.id, code=code).first()
    if rec is None:
        rec = ItemRecord(student_id=student.id, code=code, rev=0)
        db.add(rec)
    rec.academic, rec.status = res["score"], "scored"
    if q.trial_max and res["total"] == q.trial_max:
        rec.trial = res["right"]  # a "x of N" question whose N is the number of pieces: the count comes with it
    slot_ids, piece_ids = {x["id"] for x in cfg["slots"]}, {x["id"] for x in cfg["pieces"]}
    keep = {}
    for pid, v in placement.items():  # only ids of this task are stored
        if pid in piece_ids and isinstance(v, dict) and v.get("slot") in slot_ids:
            try:
                keep[pid] = {"slot": v["slot"], "rot": int(v.get("rot") or 0) % 360}
            except (TypeError, ValueError):
                keep[pid] = {"slot": v["slot"], "rot": 0}
    rec.drag = json.dumps({"placement": keep, "score": res["score"], "right": res["right"], "total": res["total"],
                           "placed": res["placed"], "at": datetime.now().strftime("%Y-%m-%d %H:%M")}, separators=(",", ":"))
    rec.teacher_id = me.id if me else rec.teacher_id
    rec.rev = (rec.rev or 0) + 1
    rec.updated_at = datetime.now()
    leave.hold(db, request, me, student)
    db.commit()
    return {"ok": True, "result": res, "current": _serialize_record(rec, db)}


@router.post("/event/add")
def add_event(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(_me(request), student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)
    followed = str(payload.get("followed") or "")
    if followed in ("yes", "no"):
        # Distraction record: the teacher only says how many times, in which session, and whether the
        # child followed after a reminder. Area and points are worked out here (see DISTRACTION_POINTS).
        count = max(1, min(20, _coerce_int(payload.get("count")) or 1))
        ev = Event(
            student_id=student_id, category=DISTRACTION_AREA, stage=str(payload.get("stage") or ""),
            count=count, followed=followed, points=count * DISTRACTION_POINTS[followed],
            reason=str(payload.get("reason") or "").strip(), support="",
            teacher_id=(_me(request).id if _me(request) else _coerce_int(payload.get("teacher_id"))),
        )
    else:  # older free-form event
        ev = Event(
            student_id=student_id,
            category=str(payload.get("category") or "SEL"),
            stage=str(payload.get("stage") or ""),
            code=(payload.get("code") or None),
            points=_coerce_int(payload.get("points")) or 1,
            reason=str(payload.get("reason") or ""),
            support=str(payload.get("support") or ""),
            teacher_id=(_me(request).id if _me(request) else _coerce_int(payload.get("teacher_id"))),
        )
    db.add(ev)
    db.commit()
    tname = ""
    if ev.teacher_id:
        t = db.get(Teacher, ev.teacher_id)
        tname = t.name if t else ""
    return {
        "ok": True,
        "id": ev.id,
        "category": ev.category,
        "stage": ev.stage,
        "points": ev.points,
        "count": ev.count or 1,
        "followed": ev.followed or "",
        "reason": ev.reason,
        "support": ev.support,
        "by": tname,
        "time": ev.created_at.strftime("%H:%M"),
    }


@router.post("/event/set")
def set_distraction(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """The distraction counters of one child in one session part. Every distraction is either
    "came back after the reminder" (1 point) or "did not come back" (2 points), so a part has two
    counters. The page shows what is recorded and the teacher corrects it in place; a counter at 0
    has no record. Older separate records of the same kind are folded into one."""
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    me = _me(request)
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)
    stage = str(payload.get("stage") or "")
    # the team page only sends the two counters: the note written on the child's own page is kept
    keep_reason = "reason" not in payload
    reason = str(payload.get("reason") or "").strip()
    items = []
    for followed in ("yes", "no"):
        count = max(0, min(99, _coerce_int(payload.get(followed)) or 0))
        rows = (db.query(Event).filter(Event.student_id == student_id, Event.stage == stage, Event.followed == followed)
                .order_by(Event.created_at.desc(), Event.id.desc()).all())
        if count == 0:
            for r in rows:
                db.delete(r)
            continue
        ev = rows[0] if rows else Event(student_id=student_id, category=DISTRACTION_AREA, stage=stage, support="", followed=followed)
        if not rows:
            db.add(ev)
        for r in rows[1:]:
            db.delete(r)
        if keep_reason:
            reason = ev.reason or ""
        if (ev.count, ev.reason or "") != (count, reason):
            ev.teacher_id = me.id if me else ev.teacher_id  # only the counter that was changed gets a new "recorded by"
        ev.count, ev.points, ev.reason = count, count * DISTRACTION_POINTS[followed], reason
        db.flush()
        tname = ""
        if ev.teacher_id:
            t = db.get(Teacher, ev.teacher_id)
            tname = t.name if t else ""
        items.append({"id": ev.id, "stage": ev.stage, "count": ev.count, "followed": followed, "points": ev.points,
                      "reason": ev.reason, "by": tname, "time": (ev.created_at or datetime.now()).strftime("%H:%M")})
    db.commit()
    return {"ok": True, "items": items}


def _dz_items(db, student_id):
    """Every distraction record of a child, newest first, and the two totals."""
    rows = (db.query(Event).filter(Event.student_id == student_id, Event.followed.in_(("yes", "no")))
            .order_by(Event.created_at.desc(), Event.id.desc()).all())
    names = {t.id: t.name for t in db.query(Teacher).all()}
    totals = {"yes": 0, "no": 0}
    items = []
    for ev in rows:
        totals[ev.followed] += ev.count or 1
        items.append({"id": ev.id, "stage": ev.stage, "count": ev.count or 1, "followed": ev.followed, "points": ev.points,
                      "reason": ev.reason or "", "by": names.get(ev.teacher_id, ""),
                      "time": (ev.created_at or datetime.now()).strftime("%H:%M")})
    return items, totals


@router.post("/event/bump")
def bump_distraction(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """One tap on a distraction counter. The two counters ("came back" 1 point, "did not come back" 2 points)
    are shared by the whole session: every page shows the child's total. A tap adds one to the part the
    teacher is in; taking one back uses that part's record first, then the newest record of that kind."""
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    me = _me(request)
    if not _can_touch(me, student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    followed = str(payload.get("followed") or "")
    d = _coerce_int(payload.get("d")) or 0
    if followed not in ("yes", "no") or d not in (1, -1):
        return JSONResponse(status_code=400, content={"ok": False, "error": "bad request"})
    _lock_student(db, student_id)
    stage = str(payload.get("stage") or "")
    q = db.query(Event).filter(Event.student_id == student_id, Event.followed == followed)
    here = q.filter(Event.stage == stage).order_by(Event.created_at.desc(), Event.id.desc()).first()
    if d == 1:
        ev = here
        if ev is None:
            ev = Event(student_id=student_id, category=DISTRACTION_AREA, stage=stage, support="", followed=followed, count=0, reason="")
            db.add(ev)
        ev.count = min(99, (ev.count or 0) + 1)
        ev.teacher_id = me.id if me else ev.teacher_id
        ev.points = ev.count * DISTRACTION_POINTS[followed]
    else:
        ev = here or q.order_by(Event.created_at.desc(), Event.id.desc()).first()
        if ev is not None:
            if (ev.count or 1) <= 1:
                db.delete(ev)
            else:
                ev.count = (ev.count or 1) - 1
                ev.points = ev.count * DISTRACTION_POINTS[followed]
    db.commit()
    items, totals = _dz_items(db, student_id)
    return {"ok": True, "items": items, "totals": totals}


@router.post("/event/delete")
def delete_event(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    ev = db.get(Event, int(payload["id"]))
    if ev:
        if not _can_touch(_me(request), ev.student):
            return JSONResponse(status_code=403, content=FORBIDDEN)
        _lock_student(db, ev.student_id)
        if db.query(Event.id).filter_by(id=ev.id).first():  # not already removed by someone else
            db.delete(ev)
            db.commit()
    return {"ok": True}


@router.post("/stage/add")
def add_stage_obs(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(_me(request), student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)
    response = str(payload.get("response") or "")
    if response not in ("independent", "prompted", "none"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "bad response"})
    stage = str(payload.get("stage") or "")
    prompt_index = _coerce_int(payload.get("prompt_index"))

    matches = db.query(StageObs).filter_by(student_id=student_id, stage=stage).filter(
        StageObs.dim.is_(None)
    )
    if prompt_index is None:
        matches = matches.filter(StageObs.prompt_index.is_(None))
    else:
        matches = matches.filter(StageObs.prompt_index == prompt_index)
    rows = matches.order_by(StageObs.id).all()
    obs = rows[0] if rows else None
    for extra in rows[1:]:
        db.delete(extra)
    if obs is None:
        obs = StageObs(student_id=student_id, stage=stage, prompt_index=prompt_index, response=response)
        db.add(obs)
    obs.response = response
    note = str(payload.get("note") or "")
    if note:
        obs.note = note
    me = _me(request)
    obs.teacher_id = me.id if me else _coerce_int(payload.get("teacher_id"))
    db.commit()
    tname = ""
    if obs.teacher_id:
        te = db.get(Teacher, obs.teacher_id)
        tname = te.name if te else ""
    return {
        "ok": True,
        "id": obs.id,
        "prompt_index": obs.prompt_index,
        "response": obs.response,
        "note": obs.note,
        "by": tname,
        "time": obs.created_at.strftime("%H:%M"),
    }


@router.post("/stage/delete")
def delete_stage_obs(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    obs = db.get(StageObs, int(payload["id"]))
    if obs:
        if not _can_touch(_me(request), obs.student):
            return JSONResponse(status_code=403, content=FORBIDDEN)
        _lock_student(db, obs.student_id)
        # someone else may have removed it a moment ago: that is fine, it is gone either way
        if db.query(StageObs.id).filter_by(id=obs.id).first():
            db.delete(obs)
            db.commit()
    return {"ok": True}


@router.post("/stage/single")
def upsert_stage_single(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """Single-state stages: Separation and the general activity stages."""
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(_me(request), student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)
    stage = str(payload.get("stage") or "Separation")
    from ..stage_defs import stage_kind

    pid = student.session.paper_id if student.session else None
    if not pid:
        from ..models import Paper

        first = db.query(Paper.id).order_by(Paper.id).first()
        pid = first[0] if first else None
    allowed = (
        ("independent", "brief", "support", "not_observed", "")
        if stage == "Separation" or stage_kind(db, pid, stage) == "separation"
        else ("independent", "prompted", "none", "")
    )
    rows = (
        db.query(StageObs)
        .filter(
            StageObs.student_id == student_id,
            StageObs.stage == stage,
            StageObs.prompt_index.is_(None),
            StageObs.dim.is_(None),
        )
        .order_by(StageObs.id)
        .all()
    )
    obs = rows[0] if rows else None
    for extra in rows[1:]:
        db.delete(extra)
    if obs is None:
        obs = StageObs(student_id=student_id, stage=stage, response="")
        db.add(obs)
    response = payload.get("response")
    if response is not None:
        if response not in allowed:
            return JSONResponse(status_code=400, content={"ok": False, "error": "bad response"})
        obs.response = response
    if payload.get("note") is not None:
        obs.note = str(payload.get("note") or "")
    me = _me(request)
    obs.teacher_id = (me.id if me else _coerce_int(payload.get("teacher_id"))) or obs.teacher_id
    db.commit()
    tname = ""
    if obs.teacher_id:
        te = db.get(Teacher, obs.teacher_id)
        tname = te.name if te else ""
    return {"ok": True, "id": obs.id, "response": obs.response, "by": tname}


@router.post("/stage/dim")
def upsert_stage_dim(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """One value per (student, stage, dimension) from the group rubric."""
    from ..stage_defs import paper_dims

    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(_me(request), student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)

    stage = str(payload.get("stage") or "")
    dim = str(payload.get("dim") or "")
    value = str(payload.get("value") or "")
    dims = paper_dims(db, student.session.paper_id).get(stage, [])
    entry = next((d for d in dims if d["key"] == dim), None)
    if entry is None:
        return JSONResponse(status_code=400, content={"ok": False, "error": "bad dim"})
    if value and value not in [en for en, _ in entry["options"]]:
        return JSONResponse(status_code=400, content={"ok": False, "error": "bad value"})
    rows = (
        db.query(StageObs)
        .filter(
            StageObs.student_id == student_id,
            StageObs.stage == stage,
            StageObs.dim == dim,
        )
        .order_by(StageObs.id)
        .all()
    )
    obs = rows[0] if rows else None
    for extra in rows[1:]:
        db.delete(extra)
    if obs is None:
        obs = StageObs(student_id=student_id, stage=stage, dim=dim, response="")
        db.add(obs)
    obs.response = value
    me = _me(request)
    obs.teacher_id = (me.id if me else None) or obs.teacher_id
    db.commit()
    return {"ok": True}


@router.post("/review/toggle")
def toggle_review(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    student_id = int(payload["student_id"])
    student = db.get(Student, student_id)
    if not student:
        return JSONResponse(status_code=404, content={"ok": False, "error": "student not found"})
    if not _can_touch(_me(request), student):
        return JSONResponse(status_code=403, content=FORBIDDEN)
    _lock_student(db, student_id)
    row = db.query(Review).filter_by(student_id=student_id).first()
    if row:
        db.delete(row)
        db.commit()
        return {"ok": True, "confirmed": False}
    me = _me(request)
    row = Review(student_id=student_id, teacher_id=(me.id if me else _coerce_int(payload.get("teacher_id"))))
    db.add(row)
    db.commit()
    tname = ""
    if row.teacher_id:
        te = db.get(Teacher, row.teacher_id)
        tname = te.name if te else ""
    return {
        "ok": True,
        "confirmed": True,
        "by": tname,
        "time": row.created_at.strftime("%m-%d %H:%M"),
    }


@router.post("/student/group")
def set_student_group(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    denied = _require_admin(request)
    if denied:
        return denied
    st = db.get(Student, int(payload["student_id"]))
    if not st:
        return JSONResponse(status_code=404, content={"ok": False})
    gid = payload.get("group_id")
    st.group_id = int(gid) if gid else None
    db.commit()
    return {"ok": True}


@router.post("/groups/randomize")
def randomize_groups(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    denied = _require_admin(request)
    if denied:
        return denied
    import random

    from .. import bank as qbank
    from ..i18n import t

    sid = int(payload["session_id"])
    s = db.get(AssessSession, sid)
    groups = db.query(Group).filter_by(session_id=sid).order_by(Group.id).all()
    if not s or not groups:
        return JSONResponse(status_code=400, content={"ok": False, "error": "no groups"})
    students = db.query(Student).filter_by(session_id=sid).all()
    # grades may share a group (each child simply gets the task cards of their own grade): everyone is dealt out evenly
    random.shuffle(students)
    for i, st in enumerate(students):
        st.group_id = groups[i % len(groups)].id
    db.commit()
    message = t("gb.rand_done")
    empty = [g.name for g in groups[len(students):]]
    if empty:
        message += " " + t("gb.rand_empty").format(names=", ".join(empty))
    return {"ok": True, "message": message}


@router.post("/student/level")
def set_student_level(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    denied = _require_admin(request)
    if denied:
        return denied
    st = db.get(Student, int(payload["student_id"]))
    if not st:
        return JSONResponse(status_code=404, content={"ok": False})
    from .. import bank as qbank

    level = str(payload.get("level") or "")
    if level not in qbank.paper_levels(db, st.session.paper_id or qbank.default_paper_id(db)):
        return JSONResponse(status_code=400, content={"ok": False, "error": "bad level"})
    st.level = level  # the child stays in their group: a group may hold several grades
    db.commit()
    return {"ok": True, "ungrouped": False}


@router.post("/student/email")
def set_student_email(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    from ..i18n import t
    from ..services.mailer import split_emails

    denied = _require_admin(request)
    if denied:
        return denied
    st = db.get(Student, int(payload["student_id"]))
    if not st:
        return JSONResponse(status_code=404, content={"ok": False})
    good, bad = split_emails(str(payload.get("email") or ""))
    if bad:
        return JSONResponse(status_code=400, content={"ok": False, "error": t("msg.email_bad").format(bad=", ".join(bad))})
    value = ", ".join(good)
    if len(value) > 255:
        return JSONResponse(status_code=400, content={"ok": False, "error": "too long"})
    st.parent_email = value
    db.commit()
    return {"ok": True, "email": value}


@router.post("/group/teacher")
def set_group_teacher(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    denied = _require_admin(request)
    if denied:
        return denied
    g = db.get(Group, int(payload["group_id"]))
    if not g:
        return JSONResponse(status_code=404, content={"ok": False})
    tid = payload.get("teacher_id")
    old = db.get(Teacher, g.teacher_id) if g.teacher_id else None
    g.teacher_id = int(tid) if tid else None
    new = db.get(Teacher, g.teacher_id) if g.teacher_id else None
    # a name that ends with the old teacher's name ("106 · Jennifer", or just "Jennifer") follows the new teacher
    if old and new and old.id != new.id:
        head, sep, tail = g.name.rpartition(" · ")
        if tail.strip().lower() == old.name.strip().lower():
            name = (head + sep + new.name.strip())[:80]
            if not _group_name_taken(db, g, name):
                g.name = name
    db.commit()
    return {"ok": True, "name": g.name}


def _group_name_taken(db, g, name):
    key = name.strip().lower()
    return any(x.id != g.id and x.name.strip().lower() == key for x in db.query(Group).filter_by(session_id=g.session_id).all())


@router.post("/group/rename")
def rename_group(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    """Change a group's name. Children, their records and the teacher in charge stay as they are."""
    denied = _require_admin(request)
    if denied:
        return denied
    g = db.get(Group, int(payload["group_id"]))
    if not g:
        return JSONResponse(status_code=404, content={"ok": False})
    name = " ".join(str(payload.get("name") or "").split())[:80]
    if not name:
        return JSONResponse(status_code=400, content={"ok": False, "error": "empty", "name": g.name})
    if _group_name_taken(db, g, name):
        return JSONResponse(status_code=409, content={"ok": False, "error": "taken", "name": g.name})
    g.name = name
    db.commit()
    return {"ok": True, "name": g.name}
