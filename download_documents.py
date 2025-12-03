#!/usr/bin/env python3
"""
Download and inspect documents from MongoDB
"""
import json
from connect_mongodb_ec2 import connect_to_mongodb
from pymongo import MongoClient

def download_and_inspect_documents(limit=10):
    """Download documents and check for columns and geohash"""
    
    print("="*70)
    print("DOWNLOADING AND INSPECTING MONGODB DOCUMENTS")
    print("="*70)
    
    # Connect to MongoDB
    tunnel, client, db, collection = connect_to_mongodb(test_connection=False)
    
    if not tunnel or not client:
        print("❌ Failed to connect to MongoDB")
        return
    
    try:
        # Try both collection names
        collections_to_try = ["traffic", "collisions"]
        target_collection = None
        
        for coll_name in collections_to_try:
            if coll_name in db.list_collection_names():
                target_collection = db[coll_name]
                print(f"\n✅ Found collection: {coll_name}")
                break
        
        if target_collection is None:
            print(f"\n❌ Neither 'traffic' nor 'collisions' collection found")
            print(f"Available collections: {db.list_collection_names()}")
            return
        
        # Get document count
        total_docs = target_collection.count_documents({})
        print(f"📊 Total documents in collection: {total_docs:,}")
        
        # Download documents
        print(f"\n📥 Downloading {limit} documents...")
        documents = list(target_collection.find().limit(limit))
        
        if not documents:
            print("❌ No documents found")
            return
        
        print(f"✅ Downloaded {len(documents)} documents\n")
        
        # Analyze columns across all documents
        all_columns = set()
        documents_with_geohash = 0
        documents_with_location = 0
        
        for i, doc in enumerate(documents, 1):
            # Keep _id for now, we'll handle it when displaying
            all_columns.update(doc.keys())
            
            if 'geohash' in doc:
                documents_with_geohash += 1
            if 'LOCATION' in doc:
                documents_with_location += 1
        
        # Print summary
        print("="*70)
        print("DOCUMENT ANALYSIS SUMMARY")
        print("="*70)
        print(f"\n📋 Total unique columns found: {len(all_columns)}")
        print(f"📍 Documents with geohash: {documents_with_geohash}/{len(documents)}")
        print(f"📍 Documents with LOCATION: {documents_with_location}/{len(documents)}")
        
        # List all columns
        print(f"\n📝 All columns found:")
        sorted_columns = sorted(all_columns)
        for col in sorted_columns:
            # Count how many documents have this column
            count = sum(1 for doc in documents if col in doc)
            percentage = (count / len(documents)) * 100
            marker = "✅" if count == len(documents) else f"⚠️  ({count}/{len(documents)})"
            print(f"   {marker} {col}")
        
        # Check for geohash specifically
        print(f"\n🔍 Geohash Analysis:")
        if documents_with_geohash > 0:
            print(f"   ✅ Geohash field is present in {documents_with_geohash} documents")
            # Show sample geohash values
            geohash_samples = [doc.get('geohash') for doc in documents if doc.get('geohash')]
            if geohash_samples:
                print(f"   Sample geohash values: {geohash_samples[:3]}")
        else:
            print(f"   ❌ No documents have geohash field")
        
        # Check for LOCATION field
        print(f"\n🔍 LOCATION Field Analysis:")
        if documents_with_location > 0:
            print(f"   ✅ LOCATION field is present in {documents_with_location} documents")
            # Check LOCATION type
            location_types = {}
            for doc in documents:
                if 'LOCATION' in doc:
                    loc = doc['LOCATION']
                    loc_type = type(loc).__name__
                    if loc_type == 'dict' and 'type' in loc:
                        loc_type = f"GeoJSON ({loc.get('type')})"
                    location_types[loc_type] = location_types.get(loc_type, 0) + 1
            print(f"   LOCATION types: {location_types}")
        else:
            print(f"   ❌ No documents have LOCATION field")
        
        # Show sample documents
        print("\n" + "="*70)
        print("SAMPLE DOCUMENTS (first 2)")
        print("="*70)
        
        for i, doc in enumerate(documents[:2], 1):
            print(f"\n📄 Document {i}:")
            # Create a copy for display (convert ObjectId to string)
            display_doc = {}
            for key, value in doc.items():
                if key == '_id':
                    display_doc[key] = str(value)
                else:
                    display_doc[key] = value
            # Pretty print with indentation
            doc_str = json.dumps(display_doc, indent=2, default=str)
            # Truncate if too long
            if len(doc_str) > 1500:
                doc_str = doc_str[:1500] + "\n   ... (truncated)"
            print(doc_str)
        
        # Save all documents to a file
        output_file = "downloaded_documents.json"
        with open(output_file, 'w') as f:
            json.dump(documents, f, indent=2, default=str)
        print(f"\n💾 Saved all {len(documents)} documents to: {output_file}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Close connection
        if client:
            client.close()
        if tunnel:
            tunnel.stop()
        print("\n✅ Connection closed")

if __name__ == "__main__":
    download_and_inspect_documents(limit=10)

