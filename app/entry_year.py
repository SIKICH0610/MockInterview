"""The year the children of a session start school, shown on the report cover as "Grade in 2027".

School starts in the autumn. A session held before 1 August prepares children for that same autumn;
one held on or after 1 August is for the autumn of the next year:
    Nov 2026 -> 2027,  Mar 2027 -> 2027,  Jul 2027 -> 2027,  Sep 2027 -> 2028.
An admin can set the year of a session by hand; that always wins.
"""
import re
from datetime import date

CUTOFF_MONTH = 8  # August


def from_date(d):
    """d: "YYYY-MM-DD". Falls back to today when the date cannot be read."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(d or "").strip())
    y, mo = (int(m.group(1)), int(m.group(2))) if m else (date.today().year, date.today().month)
    return y if mo < CUTOFF_MONTH else y + 1


def of(session):
    return session.entry_year or from_date(session.date)
