# CityTraffic NLQ & Analytics

Distributed analytics platform for NYC traffic collision data with geohash-based sharding, LLM-powered natural language queries, and vector search — built as part of **Distributed Database Systems** coursework at Arizona State University.

## Highlights

- **2M+ records** ingested from NYC Motor Vehicle Collisions dataset
- **P95 latency <600ms** for spatio-temporal queries using geohash-based sharding (RF=3)
- **Natural language query interface** — ask questions like "Show crashes near Times Square last month" and get results
- **Vector search** via FastEmbed embeddings for semantic similarity queries
- **Geospatial indexing** with MongoDB `$nearSphere` for radius-based crash lookups

## Architecture

```
┌──────────────────────────────────────────────────────┐
│                   React Frontend                      │
│         NLQ Input → Map Visualization → Charts        │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────────┐
│                   Flask API Layer                      │
│          LLM Query Translation + Aggregation           │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────────┐
│           MongoDB Replica Set (3 nodes)                │
│   Geohash Sharding │ Vector Search │ Geo Indexes       │
│              2M+ NYC Collision Records                  │
└──────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technologies |
|-------|-------------|
| Frontend | React, Leaflet/Mapbox for visualization |
| Backend | Flask, Python |
| Database | MongoDB (replica set, geohash sharding) |
| ML/NLP | FastEmbed for vector embeddings, LLM for NLQ translation |
| Pipeline | Apache Airflow for data ingestion orchestration |
| Testing | Locust for load testing |

## Pipeline Scripts

| Script | Purpose |
|--------|---------|
| `01_import_data.py` | Import 2M+ NYC crash records from CSV into MongoDB |
| `02_add_geohash.py` | Compute and add geohash fields for sharding |
| `03_fix_all_data.py` | Data cleaning and normalization |
| `04_create_indexes.py` | Create geospatial, compound, and text indexes |
| `05_generate_embeddings_fixed.py` | Generate FastEmbed vector embeddings with checkpointing |
| `06_check_status.py` | Verify data integrity and embedding coverage |
| `07_test_queries.py` | Geospatial query benchmarks (Times Square, borough, date range) |

## Query Examples

```python
# Geospatial: Crashes within 500m of Times Square
db.traffic.find({
    "LOCATION": {
        "$nearSphere": {
            "$geometry": {"type": "Point", "coordinates": [-73.9855, 40.7580]},
            "$maxDistance": 500
        }
    }
})

# Natural Language: "fatal crashes in Brooklyn last year"
# → LLM translates to MongoDB aggregation pipeline automatically
```

## Setup

```bash
# Prerequisites: MongoDB replica set (3 nodes), Python 3.10+
pip install pymongo fastembed tqdm flask

# Import data
python 01_import_data.py
python 02_add_geohash.py
python 03_fix_all_data.py
python 04_create_indexes.py
python 05_generate_embeddings_fixed.py

# Run tests
python 07_test_queries.py
```

## Author

**Pradeep Reddy Venuthurla** — MS Computer Science, Arizona State University
