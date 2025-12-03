#============================================================================
# SCRIPT 2: ADD GEOHASH
#============================================================================
cat > scripts/02_add_geohash.py << 'ENDSCRIPT'
#!/usr/bin/env python3
"""Add geohash to documents with coordinates"""
from pymongo import MongoClient, UpdateOne
import pygeohash as pgh
from tqdm import tqdm

MONGO_URI = "mongodb://localhost:27017/?replicaSet=rs0"

def add_geohash():
    print("="*70)
    print("GEOHASH GENERATION")
    print("="*70)
    
    client = MongoClient(MONGO_URI)
    db = client["traffic"]
    collection = db["traffic"]
    
    query = {
        "$and": [
            {"LATITUDE": {"$exists": True, "$ne": None}},
            {"LONGITUDE": {"$exists": True, "$ne": None}},
            {"geohash": {"$exists": False}}
        ]
    }
    
    total = collection.count_documents(query)
    print(f"\nDocuments needing geohash: {total:,}")
    
    if total == 0:
        print("✅ All documents have geohash!")
        return
    
    batch_size = 500
    operations = []
    processed = 0
    
    cursor = collection.find(query, {"_id": 1, "LATITUDE": 1, "LONGITUDE": 1})
    
    for doc in tqdm(cursor, total=total, desc="Generating"):
        try:
            lat = float(doc["LATITUDE"])
            lon = float(doc["LONGITUDE"])
            
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                geohash = pgh.encode(lat, lon, precision=6)
                operations.append(UpdateOne({"_id": doc["_id"]}, {"$set": {"geohash": geohash}}))
                
                if len(operations) >= batch_size:
                    collection.bulk_write(operations, ordered=False)
                    processed += len(operations)
                    operations = []
        except:
            continue
    
    if operations:
        collection.bulk_write(operations, ordered=False)
        processed += len(operations)
    
    print(f"\n✅ Complete! Updated: {processed:,}")
    print(f"Total with geohash: {collection.count_documents({'geohash': {'$exists': True}}):,}")

if __name__ == "__main__":
    add_geohash()
ENDSCRIPT

#fix_all_data.py # next file

#!/usr/bin/env python3
"""
Complete data cleanup before indexing
Fixes LOCATION field and prepares for index creation
"""
from pymongo import MongoClient, UpdateOne
from tqdm import tqdm
import re

MONGO_URI = "mongodb://localhost:27017/?replicaSet=rs0"

def fix_all_data():
    print("="*70)
    print("COMPLETE DATA CLEANUP")
    print("="*70)
    
    client = MongoClient(MONGO_URI)
    db = client["traffic"]
    collection = db["traffic"]
    
    total_docs = collection.count_documents({})
    print(f"\nTotal documents: {total_docs:,}")
    
    # ========================================================================
    # STEP 1: Fix LOCATION field (convert strings to GeoJSON)
    # ========================================================================
    print("\n" + "="*70)
    print("STEP 1: Fixing LOCATION field")
    print("="*70)
    
    # Find documents with bad LOCATION
    bad_location_query = {
        "$or": [
            {"LOCATION": {"$type": "string"}},  # String like "(0.0, 0.0)"
            {"LOCATION": {"$type": "int"}},     # Number
            {"LOCATION": {"$type": "double"}},  # Float
            {"LOCATION": {"$exists": False}},   # Missing
            {"LOCATION": None}                  # Null
        ]
    }
    
    bad_location_count = collection.count_documents(bad_location_query)
    print(f"Documents with bad LOCATION: {bad_location_count:,}")
    
    if bad_location_count > 0:
        print("Fixing LOCATION fields...")
        
        operations = []
        batch_size = 500
        processed = 0
        
        cursor = collection.find(bad_location_query, {"_id": 1, "LATITUDE": 1, "LONGITUDE": 1, "LOCATION": 1})
        
        for doc in tqdm(cursor, total=bad_location_count, desc="Converting"):
            try:
                lat = doc.get("LATITUDE")
                lon = doc.get("LONGITUDE")
                
                # Try to parse string LOCATION if it exists
                location = doc.get("LOCATION")
                if isinstance(location, str) and location:
                    # Parse "(40.7, -73.9)" format
                    match = re.match(r'\(([^,]+),\s*([^)]+)\)', location)
                    if match:
                        try:
                            lat = float(match.group(1))
                            lon = float(match.group(2))
                        except:
                            pass
                
                # Convert to float if needed
                if lat and not isinstance(lat, (int, float)):
                    try:
                        lat = float(lat)
                    except:
                        lat = None
                
                if lon and not isinstance(lon, (int, float)):
                    try:
                        lon = float(lon)
                    except:
                        lon = None
                
                # Validate coordinates (NYC bounds + exclude 0,0)
                if lat and lon:
                    if 40.0 <= lat <= 41.5 and -74.5 <= lon <= -73.5:
                        # Valid NYC coordinates
                        geojson = {
                            "type": "Point",
                            "coordinates": [float(lon), float(lat)]
                        }
                        operations.append(UpdateOne({"_id": doc["_id"]}, {"$set": {"LOCATION": geojson}}))
                    else:
                        # Invalid coordinates (including 0,0)
                        operations.append(UpdateOne({"_id": doc["_id"]}, {"$set": {"LOCATION": None}}))
                else:
                    # No valid coordinates
                    operations.append(UpdateOne({"_id": doc["_id"]}, {"$set": {"LOCATION": None}}))
                
                if len(operations) >= batch_size:
                    collection.bulk_write(operations, ordered=False)
                    processed += len(operations)
                    operations = []
            
            except Exception as e:
                # Set to null on error
                operations.append(UpdateOne({"_id": doc["_id"]}, {"$set": {"LOCATION": None}}))
        
        # Final batch
        if operations:
            collection.bulk_write(operations, ordered=False)
            processed += len(operations)
        
        print(f"✅ Fixed {processed:,} LOCATION fields")
    else:
        print("✅ All LOCATION fields are already GeoJSON")
    
    # Verify
    with_geojson = collection.count_documents({"LOCATION.type": "Point"})
    with_null = collection.count_documents({"LOCATION": None})
    print(f"\nResults:")
    print(f"   Valid GeoJSON: {with_geojson:,}")
    print(f"   Null locations: {with_null:,}")
    
    # ========================================================================
    # STEP 2: Clean COLLISION_ID issues
    # ========================================================================
    print("\n" + "="*70)
    print("STEP 2: Cleaning COLLISION_ID")
    print("="*70)
    
    # Delete documents with null/invalid COLLISION_ID
    null_query = {
        "$or": [
            {"COLLISION_ID": None},
            {"COLLISION_ID": ""},
            {"COLLISION_ID": {"$exists": False}}
        ]
    }
    
    null_count = collection.count_documents(null_query)
    if null_count > 0:
        print(f"Removing {null_count:,} documents with invalid COLLISION_ID...")
        result = collection.delete_many(null_query)
        print(f"✅ Deleted {result.deleted_count:,} documents")
    else:
        print("✅ No invalid COLLISION_ID found")
    
    # Remove duplicates
    print("Checking for duplicate COLLISION_IDs...")
    pipeline = [
        {"$group": {"_id": "$COLLISION_ID", "ids": {"$push": "$_id"}, "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 1}}}
    ]
    
    dups = list(collection.aggregate(pipeline))
    if dups:
        print(f"Found {len(dups):,} duplicate COLLISION_ID groups")
        deleted = 0
        for dup in tqdm(dups, desc="Removing duplicates"):
            # Keep first, delete rest
            for extra_id in dup["ids"][1:]:
                collection.delete_one({"_id": extra_id})
                deleted += 1
        print(f"✅ Removed {deleted:,} duplicate documents")
    else:
        print("✅ No duplicates found")
    
    # ========================================================================
    # FINAL SUMMARY
    # ========================================================================
    print("\n" + "="*70)
    print("CLEANUP SUMMARY")
    print("="*70)
    
    final_count = collection.count_documents({})
    with_geojson = collection.count_documents({"LOCATION.type": "Point"})
    with_geohash = collection.count_documents({"geohash": {"$exists": True}})
    
    print(f"\nFinal document count: {final_count:,}")
    print(f"With valid GeoJSON: {with_geojson:,} ({100*with_geojson/final_count:.1f}%)")
    print(f"With geohash: {with_geohash:,} ({100*with_geohash/final_count:.1f}%)")
    
    print("\n✅ Data cleanup complete! Ready for index creation.")
    print("\nNext step: python3 scripts/04_create_indexes.py")

if __name__ == "__main__":
    fix_all_data()
################ next file
nano scripts/04_create_indexes.py

#!/usr/bin/env python3
"""Create all indexes with correct naming"""
from pymongo import MongoClient, ASCENDING, DESCENDING
import time

MONGO_URI = "mongodb://localhost:27017/?replicaSet=rs0"

def create_indexes():
    print("="*70)
    print("INDEX CREATION")
    print("="*70)
    
    client = MongoClient(MONGO_URI)
    db = client["traffic"]
    collection = db["traffic"]
    
    # 1. Compound shard key (CORRECT NAME)
    print("\n1. Compound shard key index...")
    try:
        start = time.time()
        collection.create_index(
            [("geohash", ASCENDING), ("CRASH DATE", ASCENDING)],
            name="idx_shard_key_geohash_date"  # ✅ CORRECT NAME
        )
        print(f"   ✅ Created in {time.time()-start:.2f}s")
    except Exception as e:
        print(f"   ⚠️  {str(e)[:100]}")
    
    # 2. Temporal index (CORRECT NAME)
    print("\n2. Temporal index...")
    try:
        start = time.time()
        collection.create_index(
            [("CRASH DATE", DESCENDING)],
            name="idx_crash_date_desc"  # ✅ CORRECT NAME
        )
        print(f"   ✅ Created in {time.time()-start:.2f}s")
    except Exception as e:
        print(f"   ⚠️  {str(e)[:100]}")
    
    # 3. Unique COLLISION_ID (CORRECT NAME)
    print("\n3. Unique COLLISION_ID index...")
    # Remove duplicates first
    pipeline = [
        {"$group": {"_id": "$COLLISION_ID", "count": {"$sum": 1}, "docs": {"$push": "$_id"}}},
        {"$match": {"count": {"$gt": 1}}}
    ]
    dups = list(collection.aggregate(pipeline))
    if dups:
        for dup in dups:
            collection.delete_many({"_id": {"$in": dup["docs"][1:]}})
        print(f"   Removed {len(dups)} duplicates")
    
    try:
        start = time.time()
        collection.create_index(
            [("COLLISION_ID", ASCENDING)],
            name="idx_collision_id_unique",  # ✅ CORRECT NAME
            unique=True,
            sparse=True
        )
        print(f"   ✅ Created in {time.time()-start:.2f}s")
    except Exception as e:
        print(f"   ⚠️  {str(e)[:100]}")
    
    # 4. Borough index
    print("\n4. Borough index...")
    try:
        start = time.time()
        collection.create_index(
            [("BOROUGH", ASCENDING)],
            name="idx_borough"  # ✅ CORRECT NAME
        )
        print(f"   ✅ Created in {time.time()-start:.2f}s")
    except Exception as e:
        print(f"   ⚠️  {str(e)[:100]}")
    
    # 5. Geospatial 2dsphere
    # print("\n5. Geospatial 2dsphere index...")
    # try:
    #     start = time.time()
    #     collection.create_index(
    #         [("LOCATION", "2dsphere")],
    #         name="idx_location_2dsphere"  # ✅ CORRECT NAME
    #     )
    #     print(f"   ✅ Created in {time.time()-start:.2f}s")
    # except Exception as e:
    #     print(f"   ❌ Failed: {str(e)[:200]}")
    # Drop the partial index
    try:
        collection.drop_index("idx_location_2dsphere")
        print("✅ Dropped partial index")
    except Exception as e:
        print(f"⚠️  {e}")

    # Recreate WITHOUT partialFilterExpression
    start = time.time()
    collection.create_index(
        [("LOCATION", "2dsphere")],
        name="idx_location_2dsphere"
        # NO partialFilterExpression - index will handle invalid docs automatically
    )
    print(f"✅ Recreated 2dsphere index in {time.time()-start:.2f}s")

    print("\n✅ Fixed! Now test with: python3 scripts/07_test_queries.py")


    
    # Summary
    print("\n" + "="*70)
    print("INDEX SUMMARY")
    print("="*70)
    for idx in collection.list_indexes():
        unique = " [UNIQUE]" if idx.get("unique") else ""
        geo = " [GEOSPATIAL]" if "2dsphere" in str(idx.get("key")) else ""
        print(f"   ✅ {idx['name']}{unique}{geo}")
    
    stats = db.command("collStats", "traffic")
    print(f"\nIndex size: {stats['totalIndexSize']/(1024**2):.2f} MB")
    print(f"Data size: {stats['size']/(1024**2):.2f} MB")

if __name__ == "__main__":
    create_indexes()

#################### next file

cat > scripts/05_generate_embeddings.py << 'ENDSCRIPT'
#!/usr/bin/env python3
"""Generate embeddings with checkpoint support"""
from fastembed import TextEmbedding
from pymongo import MongoClient, UpdateOne
from bson import ObjectId
from tqdm import tqdm
import json
import os
import time
import argparse
from datetime import datetime

MONGO_URI = "mongodb://localhost:27017/?replicaSet=rs0"
CHECKPOINT_FILE = "/home/ubuntu/logs/embedding_checkpoint.json"
BATCH_SIZE = 500

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, 'r') as f:
            return json.load(f)
    return {"processed": 0, "last_id": None}

def save_checkpoint(checkpoint):
    checkpoint["last_updated"] = datetime.now().isoformat()
    # Convert ObjectId to string for JSON serialization
    if "last_id" in checkpoint and checkpoint["last_id"]:
        if not isinstance(checkpoint["last_id"], str):
            checkpoint["last_id"] = str(checkpoint["last_id"])
    os.makedirs(os.path.dirname(CHECKPOINT_FILE), exist_ok=True)
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(checkpoint, f, indent=2)

def create_crash_text(doc):
    parts = []
    for i in range(1, 6):
        factor = doc.get(f"CONTRIBUTING FACTOR VEHICLE {i}")
        if factor and str(factor) not in ["", "None", "Unspecified"]:
            parts.append(f"contributing factor: {factor}")
    for i in range(1, 6):
        vehicle = doc.get(f"VEHICLE TYPE CODE {i}")
        if vehicle and str(vehicle) not in ["", "None"]:
            parts.append(f"vehicle: {vehicle}")
    if doc.get("BOROUGH"):
        parts.append(f"borough: {doc['BOROUGH']}")
    if doc.get("ON STREET NAME"):
        parts.append(f"street: {doc['ON STREET NAME']}")
    injured = int(doc.get("NUMBER OF PERSONS INJURED", 0) or 0)
    killed = int(doc.get("NUMBER OF PERSONS KILLED", 0) or 0)
    if killed > 0:
        parts.append("fatal crash")
    elif injured > 0:
        parts.append(f"injury crash with {injured} injured")
    else:
        parts.append("property damage only")
    return " | ".join(parts) if parts else "traffic collision"

def generate_embeddings(limit=50000):
    print("="*70)
    print("EMBEDDING GENERATION")
    print("="*70)
    
    print("\nLoading FastEmbed model...")
    model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    print("✅ Model loaded!")
    
    client = MongoClient(MONGO_URI)
    db = client["traffic"]
    collection = db["traffic"]
    
    checkpoint = load_checkpoint()
    processed = checkpoint["processed"]
    
    print(f"\nTarget: {limit:,}")
    print(f"Already processed: {processed:,}")
    print(f"Remaining: {limit - processed:,}")
    
    if processed >= limit:
        print("✅ Target reached!")
        return
    
    query = {"$or": [{"crash_text_embedding": {"$exists": False}}, {"crash_text_embedding": None}]}
    if checkpoint.get("last_id"):
        # Convert string back to ObjectId for query
        last_id = checkpoint["last_id"]
        if isinstance(last_id, str):
            last_id = ObjectId(last_id)
        query["_id"] = {"$gt": last_id}
    
    remaining = limit - processed
    cursor = collection.find(query).sort("_id", 1).limit(remaining)
    
    batch_texts = []
    batch_ids = []
    start_time = time.time()
    
    for doc in tqdm(cursor, total=remaining, desc="Processing"):
        text = create_crash_text(doc)
        batch_texts.append(text)
        batch_ids.append(doc["_id"])
        
        if len(batch_texts) >= BATCH_SIZE:
            embeddings = list(model.embed(batch_texts))
            operations = [UpdateOne({"_id": doc_id}, {"$set": {"crash_text_embedding": emb.tolist(), "crash_text": txt}}) 
                         for doc_id, emb, txt in zip(batch_ids, embeddings, batch_texts)]
            collection.bulk_write(operations, ordered=False)
            processed += len(batch_ids)
            save_checkpoint({"processed": processed, "last_id": batch_ids[-1]})
            batch_texts = []
            batch_ids = []
    
    if batch_texts:
        embeddings = list(model.embed(batch_texts))
        operations = [UpdateOne({"_id": doc_id}, {"$set": {"crash_text_embedding": emb.tolist(), "crash_text": txt}}) 
                     for doc_id, emb, txt in zip(batch_ids, embeddings, batch_texts)]
        collection.bulk_write(operations, ordered=False)
        processed += len(batch_ids)
        save_checkpoint({"processed": processed, "last_id": batch_ids[-1]})
    
    elapsed = time.time() - start_time
    print(f"\n✅ Complete! Processed: {processed:,}")
    print(f"Time: {elapsed/60:.1f} min | Rate: {processed/elapsed:.1f} docs/sec")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50000)
    args = parser.parse_args()
    generate_embeddings(args.limit)
ENDSCRIPT

chmod +x scripts/05_generate_embeddings.py