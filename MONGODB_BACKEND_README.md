# MongoDB Backend Setup

This document explains how to use the new MongoDB-based backend with vector search functionality.

## Changes Made

1. **Backend (`backend/app_mongodb.py`)**:
   - Connects to MongoDB on EC2 via SSH tunnel
   - Queries MongoDB instead of CSV file
   - Implements vector search using embeddings
   - All API endpoints now serve data from MongoDB

2. **Frontend (`frontend/src/App.jsx`)**:
   - Replaced preset query dropdown with text input box
   - Added vector search functionality
   - Users can now type natural language queries

## Setup Instructions

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

This will install:
- Flask
- pymongo
- paramiko (for SSH tunneling)
- fastembed (for embeddings)
- numpy

### 2. Run the MongoDB Backend

```bash
cd backend
python app_mongodb.py
```

The backend will:
- Connect to MongoDB on EC2 via SSH tunnel
- Load the embedding model (first time may take a moment)
- Start Flask server on port 5000

### 3. Run the Frontend

In a separate terminal:

```bash
cd frontend
npm run dev
```

## API Endpoints

### Existing Endpoints (Updated to use MongoDB)
- `GET /api/filters` - Get boroughs and filters
- `GET /api/traffic-stats?borough=All` - Get traffic statistics
- `GET /api/incidents?borough=All` - Get recent incidents

### New Endpoint
- `POST /api/vector-search` - Vector search using natural language
  ```json
  {
    "query": "Find collisions with injuries in Brooklyn",
    "limit": 10
  }
  ```

## How Vector Search Works

1. User types a natural language query in the text input box
2. Frontend sends POST request to `/api/vector-search`
3. Backend:
   - Generates embedding for the query using FastEmbed
   - Searches MongoDB documents with `crash_text_embedding` field
   - Calculates cosine similarity between query and document embeddings
   - Returns top matching documents
4. Results are displayed in a table and highlighted on the map

## Notes

- The backend uses the same SSH tunnel connection as `connect_mongodb_ec2.py`
- Vector search requires documents to have `crash_text_embedding` field
- Only documents with embeddings will be searched
- The embedding model (BAAI/bge-small-en-v1.5) is loaded on first use

## Troubleshooting

1. **Connection fails**: Make sure EC2 instance is running and SSH tunnel can be established
2. **No search results**: Check if documents have `crash_text_embedding` field populated
3. **Slow search**: Vector search processes up to 5000 documents. For better performance, consider using MongoDB Atlas vector search or limiting the search scope

