# Traffic Safety Analytics Platform (TSAP)

This repository now contains a lightweight full-stack prototype for the Traffic Safety Analytics Platform (TSAP). It mirrors the NYPD TrafficStat dashboard in React while a Flask API simulates MongoDB-backed collections using the provided `sample.csv` crash data.

## Project Layout

- `frontend/` – Vite + React single-page app with a dark-themed TSAP dashboard, dynamic table, Leaflet map, and metric insight panel.
- `backend/` – Flask API that loads `sample.csv`, derives mock MongoDB-style collections, and exposes REST endpoints for the UI.
- `sample.csv` – Source crash data used to populate the simulated collections.

## Backend (Flask)

1. `cd backend`
2. Create a virtual environment (recommended):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the API:
   ```bash
   flask --app app run --debug
   ```
   The service listens on `http://127.0.0.1:5000`.

### Key endpoints

- `GET /api/traffic-stats?borough=All` – Aggregated metrics per period (week-to-date, 28-day, year-to-date) for the dashboard table.
- `GET /api/incidents?borough=All` – Recent crash points for mapping.
- `GET /api/mock-collections` – Raw simulated MongoDB collections (`collisions_summary`, `fatalities_summary`, `incidents`).
- `GET /api/nlq?queryId=...` – Returns the mocked natural-language query response (table rows + map incidents) for one of the TSAP presets.
- `GET /api/filters` – Drop-down values for borough/precinct selectors.

The `TrafficDataStore` class builds the mock collections at startup by transforming `sample.csv`, mimicking the shape of sharded MongoDB documents.

## Frontend (React + Vite)

1. `cd frontend`
2. Install Node dependencies (Node 20+ is recommended because Vite 7 targets the Node 20 runtime):
   ```bash
   npm install
   ```
3. Start the dev server:
   ```bash
   npm run dev
   ```
   Vite serves the TSAP UI on `http://127.0.0.1:5173`. A proxy in `vite.config.js` forwards `/api/*` requests to the Flask backend.

The UI renders:
- A TSAP traffic table styled after the provided screenshot with clickable metrics and delta colouring.
- An OpenStreetMap-based incident map (via `react-leaflet`) showing markers for recent crashes.
- A side panel summarising the selected metric across time windows.
- A Natural Language Query (NLQ) card where you can pick from three predefined conversational prompts, view table results, and see the highlighted incidents on the map.

## Working with the Prototype

- Start the backend first (`flask --app app run --debug`).
- In a separate terminal, start the frontend (`npm run dev`).
- Open the Vite URL, choose boroughs, and click metrics to populate the TSAP insight panel.
- Run an NLQ preset at the bottom of the page to populate the demo conversational results and highlight their locations on the map.

If you inspect `GET /api/mock-collections`, you will see the simulated documents that stand in for MongoDB collections based on the dashboard metrics. These collections back the computed stats returned to the UI.

## Next Steps

- Swap the in-memory mock collections for a real MongoDB connection when ready.
- Extend `/api/traffic-stats` to respect precinct filters once that data becomes available.
- Layer in NLQ endpoints once the vector-search prototype is ready.
