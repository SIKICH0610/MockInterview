# Think Academy SV · Assessment Workbench

A web app for running in-person TK/K (pre-kindergarten and kindergarten) mock-interview assessments at Think Academy Silicon Valley. Teachers score children live on iPads, the app checks that every record is complete, and it produces bilingual (English/Chinese) parent reports as PDFs.

**Stack:** FastAPI · SQLAlchemy · PostgreSQL (SQLite for local development) · Jinja2 · vanilla JS · Playwright (server-side PDF) · OpenAI / Anthropic API (AI-drafted comments) · Microsoft Graph (report emails)

It is in use at Think Academy and was tested for concurrent use by multiple teachers scoring the same session.

---

## Features

### Scoring workflow
- **Import:** upload Think Academy class exports or registration-order exports. The app reads names, student IDs and grades, and detects TK vs. K automatically.
- **Grouping:** one-click random grouping balanced across TK/K, drag-and-drop to move children, and teacher assignment per group. Scoring unlocks only after every child has a group and a level.
- **Group activities:** four fixed stages (Separation, Self Introduction, Story Time, Cutting & Drawing), each scored on several rubric dimensions.
- **Individual interview:** 12 tasks per child (6 math, 6 English). Each task records an academic score (0 = not yet, 1 = with guidance, 2 = independent), an expression score, and the number of correct sub-items where a task has several.
- **Review matrix:** every child × every task, with missing entries highlighted. Click a cell to fill it in. Each child is signed off by a named reviewer.
- **Question banks:** each session uses a question bank. A new assessment is made by copying and editing a bank, so past sessions keep their original questions and rubrics.
- **English / Chinese interface**, remembered per device.

### Data integrity
- Every score autosaves immediately.
- **Optimistic concurrency control:** each record carries a version number, and a stale write returns HTTP 409 instead of silently overwriting another teacher's change.
- **Live updates:** when one teacher saves, other open pages for that session refresh the changed parts (Server-Sent Events, with a polling fallback).
- **Change log:** every change to a child's results or the roster is written to an append-only audit table, in the same transaction as the save (who, when, field, before → after).
- Unanswered tasks stay blank and are never counted as 0.

### Parent reports
- Bilingual report pages and PDFs: cover page, performance overview, a seven-skill radar chart (child vs. session average), task-by-task results, group activities, and social-emotional/classroom skills.
- Peer comparison within the same session and level (average, rank, percentile). The comparison baseline can switch between this session, all sessions using the same question bank, or a date range.
- Auto-generated analysis paragraphs from rule-based templates that only state recorded facts.
- **AI-drafted teacher comments:** a draft in English from the recorded results, then a faithful Chinese version. Drafts only fill the editor; a teacher must review and save them.
- **Parent-friendly notes:** teachers' short notes ("can count herself, explain well") are rewritten as one plain sentence in each language. The child's name is replaced with a placeholder before the note is sent to the AI provider, and wording a teacher has edited is never overwritten.
- Server-side PDF rendering with headless Chromium (Playwright). PDFs are stored in the database, and a whole session can be archived in one click (PDFs plus a CSV score summary).
- **Report emails:** each family receives its own child's PDF, sent from the teacher's own Microsoft 365 mailbox through Microsoft Graph (OAuth; no mailbox passwords stored; tokens encrypted at rest).

### Accounts and security
- All pages require login. Roles: `admin` (full access) and `teacher` (workbench only; entries are tied to the signed-in teacher).
- Passwords are stored as salted PBKDF2 hashes; sessions are signed.

---

## Running locally

Requires Python 3.11+.

```bash
pip install -r requirements.txt
python -m playwright install chromium     # only needed for PDF generation
python -m uvicorn app.main:app --host 0.0.0.0 --port 8008
```

Open http://localhost:8008. iPads on the same Wi-Fi can open `http://<computer-ip>:8008`.

Production runs on PostgreSQL, set with `MI_DATABASE_URL=postgresql+psycopg://...`. Without that variable the app uses a local SQLite file at `data/app.db`, which is convenient for development. New columns are added to existing tables automatically at startup (`app/schema.py`).

On first start the app creates an admin account. Change its password right away under **Admin → Teachers**.

AI comments need an API key in `data/openai_key.txt` or `data/anthropic_key.txt`. These files are git-ignored.

`sample_students.csv` shows the import format.

In production the app runs on Linux under systemd behind nginx, with two worker processes kept in sync through PostgreSQL LISTEN/NOTIFY, and a daily `pg_dump` backup.

---

## Project layout

```
app/
  main.py            FastAPI app and startup
  models.py          SQLAlchemy models
  routers/           admin, workbench, report, mailbox, API endpoints
  services/          analysis (report text), ai (prompts), mailer (Microsoft Graph)
  live.py            live updates across open pages
  ainotes.py         parent-facing rewrites of teachers' short notes
  templates/         Jinja2 pages, including report.html
  static/            app.js, style.css
scripts/             maintenance scripts (database copy, backups, mail token refresh)
deploy/              systemd, nginx and environment templates
```

---

## Planned
- Audio notes per child (table already in place)
- A searchable report library and cross-session analysis
- AI speech-to-text for teacher notes
