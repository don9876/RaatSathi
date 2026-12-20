# Implementation and test record

20 December 2026 • Python 3.12.14 • Linux • local simulation

## Changes in order

1. Started from main at 3fbe634. Seeded isolated SQLite and tested A decline → B acceptance. Called the actual Cedar engine to verify allow for the assigned desk and deny for another desk.
2. Commit 1c529e6 added the HTTP workflow. Five tests passed. The initial sandboxed client stalled. Rerunning outside the restricted sandbox succeeded.
3. Commit 70eb621 added the launcher and two views. A three-tab Chromium test confirmed that a page reload preserves the case. The first screenshot showed a timestamp jammed against a status label. Limited the mobile line-break rule to the heading.
4. Commit bbb33ce added keyword drafts and the layout fix. Six tests passed. Expanded the browser test to check prefill changes and real expiry. Reran both suites after formatting.

## Reproduce

Run from an activated environment with requirements installed. Test databases are temporary and separate from demo.db.

```sh
python -m pytest -q
python -m pip install playwright==1.66.1
python -m playwright install chromium
python browser_test.py
```

The browser test prefers a system chromium executable. It needs port 8177, starts its own server, visits only local pages and refreshes demo-screen.png. The tested runner uses Chromium without its internal sandbox for this isolated smoke test. Do not browse external sites with these test settings.

| Check | Observed |
|---|---|
| test_retry | Idempotent replay, modified-body conflict, cross-desk denial, A decline, B acceptance and stale response rejection |
| test_cancel | Step-free bypass of A, repeat cancellation and stale B acceptance rejected |
| test_timeout | Injected time jump, two sweeps, exactly one successor |
| test_race | Concurrent decisions for A, one 200 and one 409. A stayed at zero with one offer at B. |
| test_inputs | Missing key denied, five-person case exhausted, malformed submissions rejected |
| test_draft | Hindi and Hinglish, ambiguous fields omitted, no dispatch |
| Chromium, 390 × 844 | Two draft changes, three tabs, reload, fallback and acceptance. Second request timed out with no remaining suitable desk. |

Starlette warns that its httpx TestClient adapter is deprecated. Recheck httpx2 compatibility before upgrading. The raw final run follows. IDs refer to synthetic test data only.

```text
......                                                                   [100%]
=============================== warnings summary ===============================
../.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /workspace/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
6 passed, 1 warning in 0.82s
INFO:     Started server process [5779]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8177 (Press CTRL+C to quit)
INFO:     Cedar Decide A -> A allowed=True
INFO:     offer 242840 desk A declined
INFO:     Cedar Decide B -> B allowed=True
INFO:     offer 909013 desk B accepted
INFO:     offer 43bc2a desk A expired
INFO:     Shutting down
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
INFO:     Finished server process [5779]
Space confirmed

Sarai Kale Khan · family · 4 people

Park Desk · declined
3:49:11 pm IST
East Desk · accepted
3:49:12 pm IST
New request
Automatic expiry OK
```

## Delhi directory increment

Parsed the saved public DUSIB report and checked all 383 unique records against the published totals. Nightly sums for 13–19 December 2026 were 6194, 6494, 6746, 6961, 6933, 6169 and 4285. NS 254 and 255 reported 47 and 83 respectively on the final night. No map coordinates in either sample detail page. The parser projects only public listing fields.
API tests passed (7 including the new invalid-import and isolation check). Mobile Chromium initially found horizontal overflow at 390px on the directory. Capped the article at its container width.
Numeric queries initially matched numbers in unrelated addresses. Switched digits-only queries to exact NS code matching. Final Chromium run passed directory lookup, seven history rows, empty results, form helper, decline, acceptance and expiry.

## Hosted search increment · 20 December 2026

1. Connected Strands to the snapshot through a read-only tool. Tested disabled mode, failure redaction and two Bedrock Converse calls with botocore transport stubbed. The first requested a real tool lookup, the second emitted a fake booking claim that was discarded.
2. Added Groq through the OpenAI-compatible adapter. Mocked AsyncCompletions.create and verified the configured host and NS 254 result. No live provider calls or real secrets.
3. Chromium checked the default hidden agent, intercepted the hosted response to check filtering and manual reset, then ran the existing three-tab demo. The provider tests and browser fixture are separate. Live account verification is pending.

```text
...........                                                              [100%]
11 passed in 2.96s
INFO:     Started server process [7300]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8177 (Press CTRL+C to quit)
INFO:     Cedar Decide A -> A allowed=True
INFO:     offer f592b3 desk A declined
INFO:     Cedar Decide B -> B allowed=True
INFO:     offer 58688c desk B accepted
INFO:     offer 5f033a desk A expired
INFO:     Shutting down
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
INFO:     Finished server process [7300]
Hosted search UI fixture + manual reset OK
Directory lookup and history OK
Space confirmed

Sarai Kale Khan · family · 4 people

Park Desk · declined
4:18:11 pm IST
East Desk · accepted
4:18:11 pm IST
New request
Automatic expiry OK

```

## Groq and requester interface

Consolidated intake into one action in web/index.html and web/site.js. GET /api/options selects the provider and disclosure. POST /api/draft retries with hosted=false on a failed hosted call. Manual submission remains separate. Simplified web/directory.html and preserved the historical occupancy warning. Acceptance changes internal fixture inventory only.

- pytest -q passed 15 tests.
- python browser_test.py passed at 390 × 844. Checked keyword mode, simulated hosted suggestions, missing people and cleared consent, simulated HTTP 503 fallback, directory search and reset, Park decline, East acceptance and subsequent expiry. Refreshed demo-screen.png.
- Live Groq inference still needs a key and a supported model. Follow README before recording.

## Capacity and response window

Three original desks capped families at four and the 30 second timeout exhausted options quickly. Expanded seed.json to nine desks and derived launcher credentials from the seed. Startup inserts missing desks only. engine.matches feeds both the preview and routing. Default expiry is now 300 seconds. A requester can withdraw the current offer and advance in one transaction. A cancelled offer followed by another offer displays as Skipped.

17 API tests passed including migration, eight-person step-free matching, stale and unauthorized skips and empty inventory. Chromium at 390 × 844 passed preview counts, decline, acceptance, expiry, manual advance and cancellation using a 12 second test override. Static directory entries remain separate from simulated inventory.

## Request dictation

Added web/voice.js to the requester only. The browser writes recognized text into the editable description and clears consent. No new API or credentials. All 17 API tests and the Chromium workflow passed. Mock speech events covered Hindi transcription, English locale selection, permission denial, cancellation and continuing to form suggestions. Real-device recognition remains unverified.

## Immediate speech failure

The previous browser error handler grouped network and capture failures with silence. Split these errors and added Groq recording through /api/transcribe. The original device error remains unknown. 18 API tests passed. Chromium recorded synthetic audio and submitted a nonempty clip to a mocked endpoint. Separate server test mocked the upstream Groq response. Physical mic and live Groq remain unverified. README records the orchestration boundary.

## Delhi Compass branch

Started from b0e8781 in a separate worktree. Earlier entries describe the original implementation and are superseded by README.md for this branch. No original database, API keys or user GPS used.

- Retrieved DUSIB NS detail pages. Parsed coordinates only. 383 records, 183 with usable coordinates, 173 distinct pairs, 200 without pins. Combined the catalog and operating inventory by NS code. Fresh delhi.db schema.
- Changed the credential model to support an all-desk local operator and optional desk-specific keys. Kept atomic capacity checks, rejections, expiry, cancellation, session restore and idempotent submission.
- Added Strands plan_shelter and arrange_visits. Exercised both in order with mocked Groq chat transport, including consent refusal, acceptance of a reviewed plan and fallback after rejection.
- Browser review caught key-required map tiles. Replaced provider with standard OpenStreetMap and visually verified Delhi streets. NS 23 walking preview from Kashmere Gate returned 712.7 metres, about ten minutes. Straight-line distance was 0.29 km.
- 21 pytest tests passed. Chromium checked mobile and desktop widths, Hindi, the three-turn intake, map selection, directory, two roles, decline, skip, reload, acceptance and cancellation. Repeated with blocked tiles. Audio used a synthetic Chromium microphone and a stub transcription endpoint. Real Groq credentials, live Bedrock, real microphone accuracy and device-specific speech synthesis remain unverified.

## Ask Saathi conversation audit

The previous prompt requested OK and the client ignored model prose. The client also ranked a default family of four at Kashmere Gate before intake. Removed the prefilled search, opened chat first, separated manual controls, retained consent and added recent exchanges to hosted turns. The client now renders the hosted reply as text. Only validated tool results affect requests. The offline parser has explicit prompts and uses the same stock query. Provider branding removed from user-facing copy.

23 API tests passed. Model transport was mocked for free-form history and the two-tool order. A repeated request against changed inventory produced a new top candidate. Chromium exercised the empty initial state, changes of location, manual search, chat-only review, decision flow, reset, a supplied free-form reply, and voice capture with synthetic audio. Live model access remains unverified. Simulated stock initialization and the three-attempt policy are still intentional.

## Compact interface

Removed redundant overview and directory captions, summary tiles and repeated manual selections. Collapsed voice options and deferred secondary chat actions until the first turn. Kept consent, simulation limits, voice privacy and the Delhi helpline. 23 API tests passed. Chromium checked chat and manual input, directory, Hindi, voice capture, desk decisions and the walking route.
Map regression check found a stale list before rendering. The app now filters cards before drawing current markers. The online browser run asserts the selected pin is in view.

## Short intake

Removed step-free and group consent fields from both entry paths. Chat needs a landmark and headcount only. A single person maps to individual, larger groups to family. Results stop at review until Send request. Existing SQLite databases rename consent_at to submitted_at. The legacy step_free flag is unused in matching and new requests write zero. 28 API tests passed including existing history migration and complete English and Hindi turns. Chromium passed manual submission, chat review without checkboxes, route preview, desk actions, and synthetic audio.

## UI copy cleanup

Removed standing notices in both languages from the header, chat, directory and details. The request status offers a direct availability check by phone. Operational limits remain in README.md. All 28 API tests and the browser flow passed.
