#!/usr/bin/env python3
"""
Example script showing how to use the MongoDB EC2 connection
"""
from connect_mongodb_ec2 import connect_to_mongodb

def example_usage():
    """Example of how to query MongoDB on EC2"""
    
    # Connect to MongoDB
    tunnel, client, db, collection = connect_to_mongodb(test_connection=True)
    
    if not tunnel or not client:
        print("Failed to connect")
        return
    
    try:
        # Example 1: Count documents
        total = collection.count_documents({})
        print(f"\n📊 Total documents: {total:,}")
        
        # Example 2: Find recent crashes
        print("\n🔍 Finding 5 most recent crashes...")
        recent = collection.find().sort("CRASH DATE", -1).limit(5)
        for doc in recent:
            print(f"   - {doc.get('CRASH DATE')}: {doc.get('BOROUGH', 'Unknown')}")
        
        # Example 3: Query by borough
        print("\n🔍 Finding crashes in Brooklyn...")
        brooklyn_count = collection.count_documents({"BOROUGH": "BROOKLYN"})
        print(f"   Total Brooklyn crashes: {brooklyn_count:,}")
        
        # Example 4: Query with geohash
        print("\n🔍 Finding crashes with geohash...")
        with_geohash = collection.count_documents({"geohash": {"$exists": True}})
        print(f"   Crashes with geohash: {with_geohash:,}")
        
        # Example 5: Sample document
        print("\n📄 Sample document:")
        sample = collection.find_one()
        if sample:
            for key in ["COLLISION_ID", "CRASH DATE", "BOROUGH", "LATITUDE", "LONGITUDE"]:
                if key in sample:
                    print(f"   {key}: {sample[key]}")
        
    finally:
        # Always close the connection
        if client:
            client.close()
        if tunnel:
            tunnel.stop()
        print("\n✅ Connection closed")

if __name__ == "__main__":
    example_usage()

