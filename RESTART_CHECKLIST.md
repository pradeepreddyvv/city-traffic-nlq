# Restart Checklist

## ✅ Ready to Restart

### Backend (`backend/app.py`)
- ✅ MongoDB connection via SSH tunnel
- ✅ Vector search with dimension validation
- ✅ Borough and precinct filtering
- ✅ Incident map with GeoJSON and LAT/LON support
- ✅ All API endpoints working

### Frontend (`frontend/src/App.jsx`)
- ✅ Vector search text input (replaced preset dropdown)
- ✅ Borough filter updates map
- ✅ Precinct filter updates based on borough
- ✅ Error handling for vector search

### Dependencies
- ✅ All required packages installed (fastembed, pymongo, paramiko, numpy)

## 🚀 Restart Steps

1. **Stop current backend** (if running):
   ```bash
   # Press Ctrl+C in the terminal running the backend
   ```

2. **Start backend**:
   ```bash
   cd backend
   python app.py
   # or
   flask run
   ```

3. **Start frontend** (in separate terminal):
   ```bash
   cd frontend
   npm run dev
   ```

## ✅ Test After Restart

1. **Borough Filter**: Change borough → Map should update
2. **Vector Search**: Type a query → Should return results
3. **Incident Map**: Should show markers for selected borough

## 📊 Current Status

- **Total Documents**: 2,210,447
- **Documents with Embeddings**: 2,358 (0.1%)
- **Embedding Dimension**: 384 (BAAI/bge-small-en-v1.5)
- **Vector Search**: ✅ Working (tested successfully)

## ⚠️ Notes

- Vector search only searches documents with embeddings (currently 0.1% of total)
- Documents with invalid embeddings are automatically skipped
- Embedding model loads on first vector search request

