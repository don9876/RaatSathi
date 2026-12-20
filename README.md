# RaatSaathi · Delhi

Find a Delhi night shelter, keep a group together and follow one request across up to three desks. The directory and request flow share 383 DUSIB identities. Inventory, eligibility and decisions are simulated. Nothing contacts a real shelter or reserves a bed. Use fictional examples. For real assistance, confirm with the [Delhi shelter control room](https://delhishelterboard.in/main/?page_id=3346) at 14461.

![Delhi request screen](delhi.png)

## Run locally

Use Python 3.12. From the project directory run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\activate` before installing. Open [Find shelter](http://127.0.0.1:8000/), [Directory](http://127.0.0.1:8000/directory) and [Caretaker](http://127.0.0.1:8000/desk). The terminal prints one private local console key for all desks. Keep it out of recordings. Configure OPERATOR_KEY to persist it, or DESK_KEY_23 for a key limited to NS 23. Use distinct secrets of at least eight characters. The default operator key rotates on restart.

No AWS credentials, local model, GPS or background notification services are required. Use a single local process. The map uses online tiles and the street route requires connectivity. With tiles blocked, the app retains a coordinate grid, public points, manual inputs, keyword parsing, the local directory and the entire desk workflow.

## Two-minute walkthrough

1. Open the caretaker console in a second tab, sign in and leave it open. Start on a fresh database. Ask Saathi opens automatically on the requester page. Send “Kashmere Gate, 4 people” for immediate results. Alternatively give the landmark first, then “चार” when asked how many. Chat maps one person to Individual and larger groups to Family. Try Read aloud if your browser has the selected voice. Expand **Voice input** to choose the language and tap **Speak**. Spoken input requires microphone permission on localhost or HTTPS.
2. Inspect the proposed sequence of up to three options. The blue dot is the selected start and gold is the first choice. Open Details for NS 23 to compare seven nights of reported occupancy, walking distance and straight-line distance. Close the dialog. Changing the filters or choosing another card replaces the suggested sequence.
3. Select **Send request** and watch the countdown. Decline the first offer from the caretaker console. The next appears automatically. Accept it and return to the requester. Show the recorded outcome and time. For a quick timeout demonstration start with `OFFER_TTL_SECONDS=15 python run.py`. Each new offer normally gets 300 seconds.
4. Open Directory and filter by NS 254. The official entry has no usable coordinates in this snapshot. The details stay available without a fabricated route. Try the Hindi toggle before starting another request. Changing language reloads the screen and resets the unsent draft.

## AI and voice

Copy .env.example to .env, set GROQ_API_KEY, verify MODEL_ID supports tools on your account, then restart. Keep secrets server-side. The launcher reads .env without overriding exported values. AGENT_PROVIDER=off disables hosted services. AGENT_INTAKE_ENABLED=0 disables hosted intake only. For Bedrock set AGENT_PROVIDER=bedrock, AWS_REGION, an available Converse tool model ID and boto3 credentials with model invocation access.

- Ask Saathi passes the current reply and structured fields to a fresh AWS Strands agent. plan_shelter merges needs and checks missing fields. arrange_visits can reorder all three eligible candidates. The browser sends up to six recent exchanges, language, and structured needs. The chat shows the model's own answer as plain text. Tool inputs and results control the selection and the reviewed request. Free-form text cannot create a request. The model can still make mistakes, so verify information in the cards.
- Keyword mode uses deterministic prompts and parsing when hosted intake is disabled or unavailable. Check GET /api/options for intake_enabled. The server logs only the exception type for hosted failures. No model runs in keyword mode. Start over clears chat context. Manual search is available separately. The initial map shows the directory without a preselected origin or group. An answer without a search tool call does not create a new shortlist.
- The requester reviews the results and selects Send request. Matching and retry execution use SQLite transactions independently of the model. The stored order is rechecked at each handoff. A full desk is bypassed. Only a caretaker can accept. There is no autonomous calling or external dispatch.
- Groq voice uses MediaRecorder with a 30-second limit. Stop uploads the recording through the server to whisper-large-v3-turbo. Close the assistant during recording to discard. Without Groq or supported recording formats, compatible browsers can use their speech recognition service. Text remains editable. Read aloud uses browser speech synthesis. Service availability and pronunciation depend on the browser and device.
- Hosted services may charge for text and audio. Do not submit identifying information. Treat manual map pins as public meeting points. The server stores the selected start with submitted requests. Tiles reveal the viewed region. Walking directions send endpoints to routing.openstreetmap.de or Google Maps on user action. No device location is requested.

## Data and maintenance

[Occupancy report](https://delhishelterboard.in/occupancy-report/) for 13–19 December 2026, cached in directory.json. coordinates.py reads each public NS detail page. It extracts numeric pairs, normalizes reversed axes and rejects points outside Delhi bounds. The snapshot contains 183 records with points at 173 distinct coordinates. These are source-reported points without field verification. Other records remain selectable. Filters use names, codes and published capacity. Search places uses the 22 curated landmarks and mapped shelter labels. There is no general street-address geocoder.

The default delhi.db is independent of the old branch's demo.db. Use a fresh DB_PATH after data or schema changes, or for repeatable demos. Existing balances persist. To update public data run python directory.py, then python coordinates.py with a fresh points.json after backing up both files. Inspect changes and source labels before restarting with a new database. Follow source terms and rate limits. A new data snapshot can change the test order.

## Code and API

| Module | Responsibility |
|---|---|
| run.py, main.py | Startup, configuration, scheduler, FastAPI, authentication, HTTP errors |
| geography.py, coordinates.py, directory.py | Source data, map bounds, Haversine distance and simulated eligibility |
| engine.py, schema.sql, desk.cedar | Atomic offers, seat deduction, deadlines, cancellation, Cedar checks |
| concierge.py, assistant.py, intake.py | Multi-turn planning, read-only directory tool, keyword and legacy draft helpers |
| web/index.html, site.js, style.css, voice.js | Bilingual screens, Leaflet, audio, session recovery and polling |
| test_flow.py, test_agent.py, browser_test.py | Regression tests, provider fixtures and browser flow |

See openapi.json or /docs. All paths below start with /api.

| Method and path | Usage |
|---|---|
| GET /options, /catalog, /directory | Landmarks and flags, enriched stock, raw historical report |
| POST /guide | Text, memory, history and language. Returns optional generated reply, fields, next question, citywide total, proposed order and mode |
| POST /assistant, /draft | Hosted directory search and legacy field extraction |
| POST /transcribe?language=hi or en | WebM, MP4 or Ogg bytes up to 4 MB |
| POST /matches | Preview the ranked pool without creating an offer |
| POST /requests | Provide area, people and group, optionally a preferred ID and up to two backup IDs. Reuse the same X-Request-Key UUID v4 for retries |
| GET /requests/current | History, next options, deadline and server time under the same key |
| POST /requests/current/cancel, /requests/current/next/{oid} | Cancel or advance the specified pending offer |
| GET /desk, POST /offers/{oid}/decision | X-Desk-Key for one desk or trusted local operator. Decide with accept or decline |

The local operator has cross-desk authority. Per-desk tokens are scoped separately. Keep the application on loopback. Hosted routes have no public access controls or billing protection. The request credential is tab-scoped. Closing the tab loses access and the server still processes expiry.

## Verification

Run `python -m pytest -q`. For browser tests install Playwright and Chromium with `python -m pip install playwright` and `python -m playwright install chromium`, then run `python browser_test.py`. The default blocks map tiles and uses synthetic audio. `ONLINE_MAP=1 python browser_test.py` loads external tiles, tries a walking route and refreshes delhi.png. See TRACE.md for the execution record.

Leaflet 1.9.4 and DM Sans are bundled with licenses in web/. © OpenStreetMap contributors. Follow the [tile policy](https://operations.osmfoundation.org/policies/tiles/) and use the public routing service only for light interactive requests.
