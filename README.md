# Alcovia Assistant Tools

FastAPI service exposing the brief's eight safe, AI-callable tools. Layered modular monolith: `app/api.py` (HTTP), `app/tools/` (handlers), `app/policy.py` (authorization), `app/services/` (rules), and `app/store.py` (state).

## Run

Requires Python 3.11+.

```bash
python scripts/tasks.py install
python scripts/tasks.py run
```

The service is available at `http://127.0.0.1:8000` (Uvicorn binds `0.0.0.0`). `make install` and `make run` are equivalent shortcuts. **Run one worker only**: state and the deterministic action counter are held in memory.

Endpoints:

- `GET /health` → `{"ok": true}`
- `GET /tools` → names, model-facing descriptions, and JSON schemas
- `POST /tools/<tool_name>` → success/error envelope
- `POST /reset` → restores source data and clears `actions_log.jsonl`

## Verify

```bash
python scripts/tasks.py check   # format, lint, mypy, compile, full suite, >=90% coverage
python scripts/tasks.py smoke   # real server; health, tools, all tools, reset
python scripts/tasks.py load    # 50 users, 60 seconds, latency/error thresholds
```

The same commands are available through `make check`, `make smoke`, and `make load`. Tests cover unit logic, every tool through HTTP, all sample-call contracts, multi-call sequences, cross-family/role-spoofing attacks, malformed and fuzzed input, concurrency, a real-process smoke test, and Locust load.

## What I found in the data

- `sessions.json` has 69 rows but 68 IDs: `S057` is an exact duplicate. It is collapsed only because every field agrees; conflicting duplicates would fail startup rather than be guessed.
- IDs and names are inconsistent: `ST011` has surrounding whitespace, `L010` uses lowercase `st003`, and progress dates mix `YYYY-MM-DD` with `DD/MM/YYYY`. ASCII IDs are trimmed/uppercased, names are whitespace/case-normalized for matching, and source dates are normalized for output.
- Session status and time disagree: past `S006` is still `scheduled`, while future `S009` is `cancelled`. `upcoming` therefore means a future, scheduled session; `past` means a session that has started.
- Session timestamps use both `+05:30` and `Z`. Comparisons use instants; output is canonicalized to Asia/Kolkata. The fixed “now” is only `data/meta.json` (`2026-12-21T10:00:00+05:30`), never the system clock.
- The timetable contains mentor overlaps, so rescheduling checks both the same student and the same mentor.
- `ST015` has no roadmap or progress records: its roadmap is `not_found`, while progress is an honest empty list. `ST013` is paused.
- Two FAQ topics have conflicting answers, and two FAQs are coach-internal. Conflicting public FAQs are returned newest-first with `updated_at`; internal FAQs are coach-only. Because the notice-period and monthly-limit answers conflict, neither is enforced as a hard rule.

## Decisions and safety boundaries

- Access must be supported by **both** relationship files. Teens see themselves, parents see linked children, and coaches see assigned students. Unknown and unauthorized student/session IDs return the same generic `forbidden` response to prevent enumeration.
- Parents/teens receive family summaries only. Assigned coaches may also receive internal session notes and internal FAQs.
- Teens and linked parents may reschedule and escalate; coaches may not reschedule or create escalations; any authorized role may submit feedback. Paused students keep read/escalation/feedback access but cannot reschedule.
- Reschedules require an aware ISO datetime in the future. Past, completed, cancelled, paused, winter-break (30 December–3 January), same-time, student-clash, and mentor-clash changes are refused. Each success atomically changes state and appends one JSON line to `actions_log.jsonl`; refusals change and log nothing.
- Coach IDs for escalations come only from student data, never tool arguments. User text is stored as inert data, not interpreted as instructions.
- FAQ matching is explainable token relevance, not semantic guessing. If the source does not support an answer, the tool returns an empty result or a typed error instead of a nearest match.

Known limit: data and tasks are process-local, so this is a single-process reference implementation rather than a durable production backend.
