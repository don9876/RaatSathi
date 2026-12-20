# RaatSaathi

**Find a night shelter in Delhi and keep the group together.**

A nearby shelter may have room for one person but not a family of four. RaatSaathi checks whether the whole group fits, sends a request to one caretaker at a time and tries the next suitable shelter if the first declines or doesn’t respond.

Search in Hindi or English by text, voice or map. Compare walking routes, see past occupancy and follow the request from the same screen.

![RaatSaathi showing shelter options for five people near Anand Vihar](delhi.png)

## Run locally

You need Python 3.12. The core workflow runs without cloud credentials.

```sh
git clone https://github.com/don9876/AWS-Hackathon.git
cd AWS-Hackathon
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

If you downloaded the ZIP, open the extracted project folder and skip the first two commands. On Windows, create the environment with `py -3.12 -m venv .venv` and activate it with `.venv\Scripts\activate`.

Keep the terminal open. It prints a private key for the caretaker inbox.

## Try both sides of a request

1. Open [Find shelter](http://127.0.0.1:8000/) and enter **Four people near Kashmere Gate** or **आनंद विहार में चार लोग**.
2. Open **Details** to compare reported occupancy and walking directions. Card distances are measured directly from the starting point.
3. Choose a shelter and select **Send request**.
4. Open the [caretaker inbox](http://127.0.0.1:8000/desk) in a second tab. Sign in with the terminal key and decline the first request.
5. Watch the first tab update. Accept the next offer in the inbox and check the request history.

Each caretaker gets five minutes. The app tries up to three shelters. To see a timeout quickly, set `OFFER_TTL_SECONDS=15` before starting the server.

## How it works

- **Search** uses a Delhi landmark or a manually placed pin. Leaflet displays shelter locations on OpenStreetMap. Walking routes come from routing.openstreetmap.de.
- **Ask Saathi** uses keyword matching by default without credentials. With a hosted model configured, AWS Strands Agents interprets the conversation and calls tools to check requirements and propose an order for contacting shelters. Only the requester can send the request.
- **Coordination** runs on FastAPI and SQLite. The server checks capacity again when a caretaker accepts. If two groups compete for the last places, only one can take them. Cedar policies check access to each shelter’s inbox and decisions.

## Shelter data

The [directory](http://127.0.0.1:8000/directory) includes 383 records from the [Delhi Urban Shelter Improvement Board occupancy report](https://delhishelterboard.in/occupancy-report/) for 13–19 December 2026. Of these, 183 have coordinates within Delhi bounds. The others are searchable without pins.

The shelter listings are real. Available places, eligibility and caretaker responses are simulated. The app cannot reserve a bed. For current information, call the [Delhi shelter control room](https://delhishelterboard.in/main/?page_id=3346) at **14461**.

## Optional configuration

Copy [.env.example](.env.example) to `.env`, set the values you need and restart. Keep credentials private and run the app on localhost.

| Setting | Purpose |
| --- | --- |
| `GROQ_API_KEY` | Enables hosted conversation and voice transcription with the sample configuration |
| `MODEL_ID` | Selects a model with tool support |
| `OFFER_TTL_SECONDS` | Changes the time each caretaker has to respond |
| `DB_PATH` | Selects the SQLite file. Use a new filename for a fresh run |

Map tiles and walking routes require internet access. Voice input needs microphone permission. Online services may receive messages or recordings and charge for usage.

## Tests

Run `python -m pytest -q` for the API and workflow tests. For the browser suite, run

```sh
python -m pip install playwright
python -m playwright install chromium
python browser_test.py
```

The browser suite uses temporary data, synthetic audio and simulated service responses. Set `ONLINE_MAP=1` to include the public map and walking route. See the [API reference](openapi.json) or open [interactive docs](http://127.0.0.1:8000/docs) while the server is running.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). [Leaflet](web/leaflet-LICENSE) and [DM Sans](web/DM-LICENSE) are bundled with their licenses.
