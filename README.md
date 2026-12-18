# Alcovia Assistant Tools

A FastAPI service exposing eight AI-callable tools for student records, progress, FAQs, sessions, rescheduling, escalations, and feedback. Authorization is centralized in `app/policy.py`.

## Run it

Requires Python 3.11+; works on Windows, macOS, and Linux.

```bash
python scripts/tasks.py install
python scripts/tasks.py run
```

The API runs at `http://127.0.0.1:8000`. Use one worker: records and counters are in memory. `make install` and `make run` are equivalent shortcuts.

## Call it

`GET /tools` lists every tool and its exact JSON schema; `GET /health` is a readiness check. Call `POST /tools/{tool_name}` with this envelope:

```json
{"caller_id": "ST001", "role": "teen", "args": {"student_id": "ST001"}}
```

`role` is `teen`, `parent`, or `coach`. Example:

```bash
curl -X POST http://127.0.0.1:8000/tools/list_students -H "Content-Type: application/json" -d '{"caller_id":"P001","role":"parent","args":{}}'
```

Success: `{"ok": true, "data": {...}}`. Expected tool errors also use HTTP 200: `{"ok": false, "error": {"code": "...", "message": "..."}}`. Codes: `forbidden`, `not_found`, `invalid_request`, `needs_clarification`.

## Who can access what

Relationships must match both sources. Teens see themselves, parents see linked children, and coaches see assigned students. Unknown or unauthorized IDs share one generic `forbidden` response.

| Tool | Access and behaviour |
|---|---|
| `list_students` | Lists visible students; optional partial `name` filters within that scope. |
| `get_roadmap` | Returns one authorized student's goals and milestones. |
| `list_sessions` | Returns one authorized student's sessions; optional `status`: `upcoming`, `past`, or omitted. |
| `get_progress` | Returns dated entries; optional inclusive `from`/`to` use `YYYY-MM-DD`. |
| `search_faqs` | Returns relevant public FAQs; coaches may also receive internal FAQs. |
| `reschedule_session` | Teens and linked parents may move an authorized upcoming session; not coaches. |
| `escalate_to_coach` | Teens and linked parents may create a task for the assigned coach; not coaches. |
| `log_feedback` | Teens, linked parents, and assigned coaches may record feedback. |

Family-facing callers see safe session summaries; assigned coaches also see internal notes. Escalation coach IDs come from student data, never arguments. `POST /reset` restores records and clears the log.

## Verify it

```bash
python scripts/tasks.py check   # format, lint, type-check, compile, test, coverage
python scripts/tasks.py smoke   # start a real server and exercise every tool
python scripts/tasks.py load    # 50 users for 60 seconds
```

Use `make check`, `make smoke`, and `make load` for the same tasks. Tests cover units, contracts, sequences, attacks, fuzzing, concurrency, smoke, and load.

## Findings and decisions

- `sessions.json` has 69 rows but 68 IDs: `S057` is exact-duplicate data and is collapsed only because every field agrees. A conflict fails startup instead of being guessed.
- IDs and dates are inconsistent. IDs are trimmed and ASCII-uppercased; progress dates accept `YYYY-MM-DD` or `DD/MM/YYYY`; timestamps use `Asia/Kolkata`. `ST015` lacks roadmap/progress records; `ST013` is paused. Paused students retain read, escalation, and feedback access but cannot reschedule.
- Reference time comes only from `data/meta.json` (`2026-12-21T10:00:00+05:30`), never the system clock, making filters and date checks deterministic.
- Reschedules require an aware future datetime. Past, completed, cancelled, paused, winter-break (**30 December 2026 through 3 January 2027**), same-time, and timetable clashes are refused.
- Successful actions atomically update state and append one JSON line to `actions_log.jsonl`; refused actions change and log nothing. User text is inert data.
- Conflicting public FAQs are returned newest-first. Notice-period and monthly-limit conflicts are not hard rules. FAQ matching is deterministic and source-backed; unsupported questions return no guess.
- `caller_id` and `role` must come from a trusted authenticated context. The API adds no authentication layer; do not expose it directly to untrusted clients.

### Limits

State and tasks are process-local, so this is a single-process reference implementation, not a durable backend. The HTTP service trusts the upstream identity boundary.
