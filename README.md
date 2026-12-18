# Alcovia Assistant Tools

A FastAPI service exposing eight AI-callable tools for students, roadmaps, sessions, progress, FAQs, rescheduling, escalations, and feedback. HTTP routes validate requests, `app/policy.py` owns authorization, services own business rules, and `app/store.py` owns state.

## Start the service

Python 3.11 or newer is required. These commands work on Windows, macOS, and Linux.

```bash
python scripts/tasks.py install
python scripts/tasks.py run
```

The API is available at `http://127.0.0.1:8000`; Uvicorn listens on all interfaces. Run one worker because records and counters are held in memory. `make install` and `make run` are equivalent shortcuts.

## Call the API

`GET /tools` lists every tool and its exact JSON schema. `GET /health` is a readiness check. Call a tool with `POST /tools/{tool_name}`:

```json
{"caller_id": "ST001", "role": "teen", "args": {"student_id": "ST001"}}
```

`role` must be `teen`, `parent`, or `coach`. Example:

```bash
curl -X POST http://127.0.0.1:8000/tools/list_students -H "Content-Type: application/json" -d '{"caller_id":"P001","role":"parent","args":{}}'
```

Success returns `{"ok": true, "data": {...}}`. Expected tool errors also use HTTP 200 and return `{"ok": false, "error": {"code": "...", "message": "..."}}`. Codes are `forbidden`, `not_found`, `invalid_request`, and `needs_clarification`.

## Who can access what

Relationships must match **both** source files. Teens see themselves, parents see linked children, and coaches see assigned students. Unknown and unauthorized IDs receive the same generic `forbidden` response to prevent discovery.

| Tool | Access and behaviour |
|---|---|
| `list_students` | Lists visible students; optional partial `name` filters after access is applied. |
| `get_roadmap` | Returns goals and milestones for one authorized student. |
| `list_sessions` | Returns one student's sessions; optional `status` is `upcoming`, `past`, or omitted. |
| `get_progress` | Returns dated entries; optional inclusive `from` and `to` use `YYYY-MM-DD`. |
| `search_faqs` | Returns relevant public FAQs; coaches may also receive internal FAQs. |
| `reschedule_session` | Teens and linked parents may move an authorized upcoming session; coaches may not. |
| `escalate_to_coach` | Teens and linked parents may create a task for the assigned coach; coaches may not. |
| `log_feedback` | Teens, linked parents, and assigned coaches may record feedback. |

Teens and parents receive family-safe session summaries; only assigned coaches see internal notes. Escalation coach IDs come from student data, never tool arguments. `POST /reset` restores source records and clears `actions_log.jsonl`.

## Verify the submission

```bash
python scripts/tasks.py check   # format, lint, type-check, compile, test, coverage
python scripts/tasks.py smoke   # start a real server and exercise every tool
python scripts/tasks.py load    # 50 users for 60 seconds
```

Use `make check`, `make smoke`, and `make load` for the same tasks. Tests cover unit logic, HTTP and sample-call contracts, sequences, role-spoofing attacks, malformed and fuzzed input, concurrency, a real server, and load.

## Findings and safety decisions

- `sessions.json` has 69 rows but 68 IDs: `S057` is an exact duplicate and is collapsed only because every field agrees. A conflicting duplicate fails startup instead of being guessed.
- IDs and dates are inconsistent. IDs are trimmed and ASCII-uppercased; progress dates accept `YYYY-MM-DD` or `DD/MM/YYYY`; timestamps are normalized to `Asia/Kolkata`.
- Session status and time sometimes disagree. `ST015` has no roadmap or progress records, and `ST013` is paused. Paused students keep read, escalation, and feedback access but cannot reschedule.
- Reference time comes only from `data/meta.json` (`2026-12-21T10:00:00+05:30`), never the system clock, so filters and future-date checks are deterministic.
- Reschedules require an aware future datetime. Past, completed, cancelled, paused, winter-break (**30 December 2026 through 3 January 2027**), same-time, student-clash, and mentor-clash changes are refused.
- Successful actions atomically update state and append one JSON line to `actions_log.jsonl`; refused actions change and log nothing. User text is stored as inert data.
- Conflicting public FAQs are returned newest-first with `updated_at`. Conflicting notice-period and monthly-limit answers are not hard rules. FAQ matching is deterministic and source-backed, so unsupported questions return no guess.
- The API expects `caller_id` and `role` from a trusted authenticated context. It adds no authentication layer; do not expose it directly to untrusted clients.

### Known limits

State and tasks are process-local, so this is a single-process reference implementation rather than a durable backend. The HTTP service also trusts the upstream identity boundary described above.
