# RaatSaathi

RaatSaathi helps people find night shelters in Delhi. Enter a landmark and the number of people who need a place to stay. You can compare nearby shelters on a map, check walking routes and follow a request as caretakers respond.

The directory uses public DUSIB records. Available places and caretaker decisions are simulated. The app cannot reserve a bed. For help in Delhi, call **14461**.

![Shelter search near Anand Vihar](delhi.png)

## Run locally

Use Python 3.12. From the project folder, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

On Windows, use `py -3.12 -m venv .venv` and `.venv\Scripts\activate` for the first two commands.

Open [RaatSaathi](http://127.0.0.1:8000/) and keep the terminal open. It prints a private key for the [caretaker inbox](http://127.0.0.1:8000/desk).

## Try a request

1. Type “Four people near Kashmere Gate” or choose **Manual search**. You can also set a starting point on the map.
2. Open **Details** to see occupancy history and walking directions. Distances on the cards are direct distances from your starting point.
3. Choose a shelter and select **Send request**.
4. Open the caretaker inbox in another tab and sign in with the terminal key. Decline the first request to see it move to the next shelter. Accept it there and check the original tab.

Each desk has five minutes to respond. The app tries up to three desks and keeps the group together. Refreshing the requester tab restores the request. Closing that tab loses its access key.

## Configuration

The directory, manual search, keyword matching and caretaker inbox work without credentials. Map tiles and walking routes require internet access.

For conversational search and voice transcription, copy `.env.example` to `.env`, fill in the service credentials and restart. Keep this file private. Online services can receive chat messages or recordings and may charge for usage. Voice input needs microphone permission. Recordings stop after 30 seconds.

Use `OFFER_TTL_SECONDS` to change the response window. Set `DB_PATH` to a new filename for a fresh set of available places. The default is `delhi.db`. Keep the server on localhost.

## Directory

The [shelter directory](http://127.0.0.1:8000/directory) contains 383 records from the [DUSIB occupancy report](https://delhishelterboard.in/occupancy-report/) for 13–19 December 2026. Of these, 183 have coordinates within Delhi bounds. The remaining records are searchable without pins. Check the official listing before travelling.

## Tests

Run `python -m pytest -q` for the API tests. To test the browser workflow with a temporary database, run

```sh
python -m pip install playwright
python -m playwright install chromium
python browser_test.py
```

The browser test uses synthetic audio and simulated service responses. Set `ONLINE_MAP=1` to include public map tiles and a walking route. API documentation is available at [localhost:8000/docs](http://127.0.0.1:8000/docs).

Map data © OpenStreetMap contributors. Walking routes use routing.openstreetmap.de. Leaflet and DM Sans licenses are in `web/`.
