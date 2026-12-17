"""Finish one child before moving on.

Once a teacher has recorded something for a child, they stay on that child's page until
- every task has a score (or "not observed" / "not completed"), and
- every task that is not at full marks has a comment.
An admin code (set on the accounts page) lets a teacher leave anyway; it is logged in the change history.
Admins are never held.
"""
import hmac
import json
from datetime import datetime

from fastapi import HTTPException, Request

CODE_KEY = "leave_code"
GUARDED = ("/wb/stage", "/wb/list", "/wb/review", "/wb/student/", "/wb/group")


def get_code(db):
    from .models import AppSetting

    row = db.get(AppSetting, CODE_KEY)
    return (row.value or "").strip() if row else ""


def set_code(db, value):
    from .models import AppSetting

    row = db.get(AppSetting, CODE_KEY)
    if row is None:
        row = AppSetting(key=CODE_KEY)
        db.add(row)
    row.value = (value or "").strip()[:64]


def code_ok(db, given):
    code = get_code(db)
    return bool(code) and hmac.compare_digest(code.encode(), str(given or "").strip().encode())


def missing(db, st):
    """[(code, "score" | "note")] still owed for this child; [] when nothing has been recorded yet."""
    from . import bank as qbank
    from .models import ItemRecord, Question

    s = st.session
    qs = (db.query(Question).filter_by(paper_id=s.paper_id or qbank.default_paper_id(db), version=st.level)
          .order_by(Question.sort).all())
    recs = {r.code: r for r in db.query(ItemRecord).filter_by(student_id=st.id).all()}
    codes = [q.code for q in qs]
    if not any(c in recs and (recs[c].status or (recs[c].note or "").strip()) for c in codes):
        return []
    out = []
    for c in codes:
        r = recs.get(c)
        note = (r.note or "").strip() if r else ""
        if r is None or not (r.status or note):
            out.append((c, "score"))
        elif not note and not (r.status == "scored" and r.academic == 2):
            out.append((c, "note"))
    return out


def exempt(request, teacher):
    """Only an admin's own account is free. An admin who switched into a teacher's account is held like that teacher."""
    return teacher is None or teacher.role == "admin"


def hold(db, request, teacher, student):
    """Called after a save: this teacher is now working on this child."""
    from .models import Teacher

    if exempt(request, teacher) or student.leave_ok:
        return
    t = db.get(Teacher, teacher.id)
    if t is not None and t.lock_student_id != student.id:
        t.lock_student_id = student.id


def held_student(db, request, teacher):
    """The child this teacher still has to finish, or None (and the hold is cleared when it no longer applies)."""
    from .models import Student, Teacher

    if exempt(request, teacher):
        return None
    t = db.get(Teacher, teacher.id)
    if t is None or not t.lock_student_id:
        return None
    st = db.get(Student, t.lock_student_id)
    if (st is None or st.absent or st.leave_ok or not (st.group and st.group.teacher_id == t.id)
            or not missing(db, st)):
        t.lock_student_id = None
        db.commit()
        return None
    return st


def release(db, request, teacher, student):
    """A correct admin code was entered for this child."""
    from .audit import ACTOR
    from .models import ChangeLog, Teacher

    student.leave_ok = True
    t = db.get(Teacher, teacher.id) if teacher else None
    if t is not None and t.lock_student_id == student.id:
        t.lock_student_id = None
    actor = ACTOR.get() or (teacher.id if teacher else None, teacher.name if teacher else "", "", "")
    owed = missing(db, student)
    db.add(ChangeLog(at=datetime.now(), actor_id=actor[0], actor_name=actor[1] or "", via_name=actor[2] or "",
                     session_id=student.session_id, student_id=student.id, student_name=student.name,
                     kind="roster", ref="leave_code", action="update",
                     changes=json.dumps({"leave_code": [None, ", ".join(c for c, _ in owed)[:300]]}, ensure_ascii=False),
                     source=(actor[3] or "")[:120]))


def guard(request: Request):
    """Router dependency for the teacher pages: send a held teacher back to the child they have not finished."""
    path = request.url.path
    if request.method != "GET" or not (path == "/wb" or path.startswith(GUARDED)):
        return
    teacher = getattr(request.state, "teacher", None)
    if exempt(request, teacher) or not getattr(teacher, "lock_student_id", None):
        return
    from .db import SessionLocal

    db = SessionLocal()
    try:
        st = held_student(db, request, teacher)
        sid = st.id if st else None
    finally:
        db.close()
    if sid and path != f"/wb/student/{sid}":
        raise HTTPException(status_code=303, headers={"Location": f"/wb/student/{sid}?stay=1"})
