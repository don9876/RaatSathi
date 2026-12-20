# RaatSaathi · Delhi winter shelter demo

A helper submits one request for a group. Each eligible desk gets a chance to confirm room for the entire group. The simulation uses fictional desks, stock and distances. It sends nothing to DUSIB. Never use it to direct someone to a real shelter or enter sensitive information.

## Run locally

Use Python 3.12 and a modern browser. From the project directory on macOS or Linux run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\activate` before the last two commands. Initial dependency installation requires internet. The demo runs offline with no AWS keys, account, model or build step. Use one server process. Keep the terminal private because it prints the nine temporary desk keys.

## Show the flow in two minutes

1. Start with fresh stock. Open [the requester](http://127.0.0.1:8000/) and two separate [caretaker tabs](http://127.0.0.1:8000/desk). Paste the launcher's A key into one desk and B into the other. An already open desk needs its new key after restart.
2. In the requester tab expand the text helper, type **SKK chaar log family**, then click Suggest details. Check the fields. Leave step-free unchecked and check consent for the fictional group. Click Send request.
3. Point out that Market Desk is closer but only serves individuals. Decline at Park Desk within five minutes. Watch the original tab switch to East Desk. Accept there. Show the timestamp and zero remaining spaces at East Desk. The terminal shows Cedar authorizing each decision.
4. Send a second identical request. Expand the match preview before sending. East no longer fits. Move from Park to Garden using the button or wait for expiry. Each desk gets five minutes by default. Set `OFFER_TTL_SECONDS=600` before launch for ten minutes. Existing offers keep their original deadlines. The server checks expiry every second and tabs refresh every two seconds. A caretaker must sign in and accept manually.
5. Show the wrong-desk denial with `python -m pytest -q -s --log-cli-level=INFO -k test_retry`. Never film the keys. Explain that manual caretaker decisions and database updates are separate from Cedar's authorization.

![Mobile confirmation after a decline](demo-screen.png)

Startup adds missing desks without resetting existing balances. Stock persists in demo.db across restarts. Stop with Ctrl+C, then use a new file for a clean run, for example `DB_PATH=take2.db python run.py` on Linux or macOS. PORT changes the local port. DESK_KEY_A through DESK_KEY_I optionally override generated tokens with distinct secrets of at least eight characters. run.py reads .env with existing environment variables taking precedence. Keep them out of Git.

## Implementation map

| File | Interface and responsibility |
|---|---|
| run.py | Launcher and temporary token setup. Binds to localhost by default. |
| web/index.html, web/style.css | Responsive page for GET / and /desk |
| web/site.js | Form review, status timeline, private per-tab keys, retry, desk decisions and polling |
| main.py | FastAPI application, validators, startup, expiry timer, all HTTP routes |
| intake.py | Offline keyword matching and optional Strands draft suggestions for area, group size and group type. |
| engine.py | SQLite transaction boundaries, ranking, fallback, deadlines, policy calls and transition logs |
| desk.cedar | AWS-originated [Cedar](https://docs.cedarpolicy.com/) checks that a caretaker owns the target shelter. [cedarpy](https://pypi.org/project/cedarpy/) is a third-party Python binding to the Rust engine. |
| schema.sql, seed.json | Constraints and fictional fixtures based around two Delhi landmarks |
| test_flow.py, browser_test.py | Isolated API and headless mobile browser checks |
| openapi.json | Generated request schemas. Interactive view at http://127.0.0.1:8000/docs with internet for Swagger assets. |

## API and state

| Operation | Handler | Behaviour |
|---|---|---|
| POST /api/matches | preview | Same fields as a request with consent false. Returns ranked desks without opening a case. Capacity can change before acceptance. |
| POST /api/requests/current/next/{oid} | skip | Close this pending offer and advance to the nearest eligible alternative. Requires the request key. Returns 409 if stale or no alternative remains. |
| GET /api/options | options | Area aliases, model flag and timing |
| POST /api/draft | draft | Text to suggested fields only. Review every value. |
| POST /api/requests | create | Body below. First create returns 201, same key and body replay returns 200. Changed payload returns 409. |
| GET /api/requests/current | current | State, group fields, server time and chronological offer history |
| POST /api/requests/current/cancel | cancel | Idempotently cancel a waiting case. Other closed cases return 409. |
| GET /api/desk | inbox | Desk label, available count, pending cards and expiry |
| POST /api/offers/{oid}/decision | act | Body {"decision":"accept"} or {"decision":"decline"}. Returns outcome and remaining stock. |

Example create body

```json
{"area":"SKK","group":"family","people":4,"step_free":false,"consent":true}
```

Request routes require X-Request-Key, a fresh private UUID v4 per case, hashed in storage. Keep it on retries. Closing the tab loses the status credential. Desk and decision routes use X-Desk-Key. Invalid credentials return 401, wrong desk 403, stale offer 409 and invalid fields 422. A draft accepts only text for processing and never submits a case.

Each write acquires BEGIN IMMEDIATE. Rank eligible untried desks by fixture distance and ID. Pending consumes no capacity. Expiry, decline or insufficient space triggers a new offer within the same transaction. A partial unique index prevents multiple pending or accepted destinations. Acceptance conditionally decrements places and reroutes other pending groups that no longer fit. Confirmed, cancelled and exhausted cases are terminal. Restart sweeps overdue offers. All stored timestamps are UTC.

## Handoff and limits

See [TRACE.md](TRACE.md) for test evidence and reproduction. The original concept was narrowed to local human approvals. The interface is English. Hindi and Romanised input support covers selected words only. The helper can misread informal numbers. Always review size, location, accessibility and consent.

Next steps in priority order

1. Smoke-test Strands intake and directory search with the chosen hosted model. Verify Hindi, Hinglish, English and ambiguous prompts. Physical microphone testing and automated calls remain pending.
2. Before a pilot, involve actual operators. Establish live capacity updates, arrivals, releases, withdrawal after confirmation and escalation. Add authenticated staff, secure transport, retention controls, rate limits, accessibility review and a privacy assessment. No real-time government inventory is assumed.
3. For larger deployments replace the one-worker timer and SQLite with durable scheduled work and transactional storage. Validate concurrency again.

The [Delhi shelter directory](https://delhishelterboard.in/main/?page_id=3346) is the source of the Delhi control room number. Do not call it for testing. The [event rules](https://www.wemakedevs.org/aws/winter/rules) require a public repository and disclosure of AI tools. Development assistance used OpenAI Codex. No public release is performed here.

## Real Delhi directory (read-only)

Open [the directory](http://127.0.0.1:8000/directory) or follow the link from the demo. Try Sarai Kale Khan, then compare NS 254 and 255. Expand Nightly occupancy for seven dates. The family checkbox searches the listing text only. It cannot establish eligibility. The name filter uses substrings so try a shorter spelling if needed.

GET /api/directory serves directory.json. Source: [DUSIB occupancy report](https://delhishelterboard.in/occupancy-report/), retrieved 20 December 2026. Snapshot covers 13–19 December 2026. The records include code, location label, listed capacity and reported nightly occupancy. Unknown values remain null. No staff contacts or real reservations. Reported counts cannot guarantee current space. The demo desks remain separate.

Run `python directory.py` manually with network access to replace the snapshot from one public report. It validates date structure, field counts and unique IDs before replacing the file. Check updated dates, row count and nightly sums against the source before sharing any refresh. HTML changes may require editing parse(). No automatic crawling. Precise locations and map search are deferred. Sample detail pages 254 and 255 lacked coordinates.

## Optional hosted directory agent

By default manual search and Cedar work with no credentials. No local model is needed. Run the updated requirements install above. Copy .env.example to .env in this folder, pick **one** configuration and restart python run.py. Keep the ignored .env private. Never put keys in the UI or a recording.

| Setting | Amazon Bedrock | Groq |
|---|---|---|
| AGENT_PROVIDER | bedrock | groq |
| MODEL_ID | Tool-capable Converse model or inference profile enabled in your region | Active Groq model ID supporting function calling |
| AWS_REGION | Required, e.g. us-east-1 | Leave blank |
| Credentials | Use your normal boto3 credential chain, such as AWS_PROFILE with a signed-in AWS CLI profile. Allow bedrock:InvokeModel for the selected model. | Set GROQ_API_KEY in .env |

Open /directory. Verify the provider notice. Submit "Sarai Kale Khan mein chaar logon ki family ke liye shelter". Check the filters, dated results and terminal tool count. Expected examples on this snapshot are NS 254 and 255. Verify the UI never claims a reservation. Provider calls may incur charges. Return AGENT_PROVIDER to off and restart to disable. A configured provider flag is not a credentials check.

POST /api/assistant accepts {"text":"NS 254"} up to 400 characters. assistant.py creates a fresh Strands agent per call. It uses nonstreaming Bedrock or the OpenAI-compatible Groq endpoint. Only search_directory is exposed. The provider receives the question and tool metadata including matching codes and count. Use synthetic inputs only. The server returns the last tool query, dates and local records, never model-generated prose. The family filter checks name text. Group size filters total capacity only. Missing tool use yields clarify. Disabled or failed requests return 503. After 25 seconds the API times out and manual filters remain usable. Never exposes a booking tool. No automatic transfer to a second provider.

The hosted adapters have been exercised with simulated transport responses. Actual model access, multilingual tool selection, cost and latency still require a live smoke test. Test before recording.

## Optional hosted requester intake

For Groq, copy `.env.example` to `.env` if starting fresh. Add your private `GROQ_API_KEY`, verify the sample model is available on your account and restart with `python run.py`. For an existing configuration set `AGENT_PROVIDER=groq`, `AGENT_INTAKE_ENABLED=1` and a tool-capable `MODEL_ID`. Set `AGENT_INTAKE_ENABLED=0` for keyword-only intake while keeping hosted directory search.

Expand **Speak or type your request**. The provider notice appears when hosted suggestions are active. **Suggest details** sends the description only on click. Without configuration the same button uses keyword matching. On hosted failure the browser retries once using the keyword parser. No local model runs. Use fictional descriptions and omit personal details.

Try “Sarai Kale Khan mein chaar logon ki family” and review the proposed area, four people and family group. Then try “SKK family” and verify that the form asks for the group size. The tool accepts the two demo areas, groups of one to eight, and the family or individual group type. Review every field and set accessibility and consent yourself. Sending the request is a separate form action.

API callers can set `"hosted": true` when posting to `/api/draft`. The response fields come from the validated Strands tool. If a provider times out or fails, use the offline helper or complete the form directly.

## Voice input

On a supported browser over HTTPS or localhost, expand **Speak or type your request**, select Hindi or English (India), tap **Speak** and allow microphone access. Try “सराय काले खां में चार लोगों का परिवार”. Review the transcript and tap **Suggest details**. Verify every field before consenting and sending. Cancel stops dictation. Typing remains available without microphone permission.

With AGENT_PROVIDER=groq and GROQ_API_KEY set, web/voice.js prefers MediaRecorder. Look for the Groq notice. Tap Stop or wait 30 seconds to send audio through POST /api/transcribe?language=hi (or en). Close the section while recording to discard. The server accepts WebM, MP4 or Ogg up to 4 MB and forwards the clip in memory to Groq whisper-large-v3-turbo. The app does not persist audio. Provider charges and privacy terms apply. Keep this unauthenticated endpoint on localhost. Add access controls and rate limits before public deployment.

Without Groq configuration or a supported recording format, the browser may offer its own speech recognition service. Check the notice before speaking. An immediate network error can indicate that the browser cannot reach that service. Typing remains available.

## Orchestration boundary

The hosted Strands agents separately extract fields (intake.py) and query historical records (assistant.py). Neither receives control of a case. The requester reviews and submits. engine.py filters and ranks desks, advances offers and handles timeouts. Caretakers decide and Cedar checks authorization. There is no multi-turn planner, spoken reply, external contact or live booking. Groq transcription is independent of the chat model.
