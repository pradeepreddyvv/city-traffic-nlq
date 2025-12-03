#!/usr/bin/env python3
"""
Script to connect to MongoDB running on EC2 instance via SSH tunnel

MongoDB Replica Set Configuration:
- Replica Set Name: rs0
- Members (private IPs):
  * main: 172.31.75.213:27017
  * Ashish: 172.31.73.157:27017
  * amulya: 172.31.76.167:27017

Direct connection URI (when connecting from within EC2 network):
MONGO_URI = "mongodb://172.31.75.213:27017,172.31.73.157:27017,172.31.76.167:27017/?replicaSet=rs0"
client = MongoClient(MONGO_URI)

This script creates an SSH tunnel to one EC2 instance and connects through it.
MongoDB on EC2 will handle replica set communication with other members internally.
"""
import os
import socket
import threading
import time
from pathlib import Path
import paramiko
from pymongo import MongoClient
import sys

# Configuration
PROJECT_ROOT = Path(__file__).parent
EC2_ADDRESS_FILE = PROJECT_ROOT / "aws_ec2_address"
PEM_FILE = PROJECT_ROOT / "dds_city_traffic.pem"

# Default MongoDB settings
MONGO_HOST = "localhost"  # On EC2, MongoDB is on localhost
MONGO_PORT = 27017
MONGO_DB = "traffic"
MONGO_COLLECTION = "traffic"

# Replica Set Configuration
# These are the private IPs of the 3 EC2 instances in the replica set
# main: 172.31.75.213, Ashish: 172.31.73.157, amulya: 172.31.76.167
REPLICA_SET_MEMBERS = [
    "172.31.75.213:27017",  # main
    "172.31.73.157:27017",  # Ashish
    "172.31.76.167:27017"   # amulya
]
REPLICA_SET_NAME = "rs0"

# SSH tunnel settings
SSH_USERNAME = "ubuntu"  # Default EC2 username
LOCAL_BIND_PORT = 27018  # Local port to forward to


def read_ec2_address():
    """Read EC2 public IP from aws_ec2_address file"""
    try:
        with open(EC2_ADDRESS_FILE, 'r') as f:
            lines = f.readlines()
            for i, line in enumerate(lines):
                if 'public' in line.lower() and i + 1 < len(lines):
                    # Next line should be the IP
                    ip = lines[i + 1].strip()
                    if ip and not ip.startswith('#'):
                        return ip
        # Fallback: try to find any IP address
        with open(EC2_ADDRESS_FILE, 'r') as f:
            for line in f:
                line = line.strip()
                # Simple IP validation
                if line and '.' in line and len(line.split('.')) == 4:
                    try:
                        parts = line.split('.')
                        if all(0 <= int(p) <= 255 for p in parts):
                            return line
                    except ValueError:
                        continue
        return None
    except FileNotFoundError:
        print(f"❌ Error: {EC2_ADDRESS_FILE} not found")
        return None
    except Exception as e:
        print(f"❌ Error reading EC2 address: {e}")
        return None


def read_mongo_credentials():
    """Read MongoDB username and password from aws_ec2_address file"""
    username = None
    password = None
    try:
        with open(EC2_ADDRESS_FILE, 'r') as f:
            lines = f.readlines()
            for i, line in enumerate(lines):
                line_lower = line.lower().strip()
                if 'mongo username' in line_lower and i + 1 < len(lines):
                    username = lines[i + 1].strip()
                elif 'mongo password' in line_lower and i + 1 < len(lines):
                    password = lines[i + 1].strip()
        return username, password
    except Exception as e:
        print(f"⚠️  Warning: Could not read MongoDB credentials: {e}")
        return None, None


def create_mongo_uri(username=None, password=None, port=LOCAL_BIND_PORT, use_replica_set=True):
    """
    Create MongoDB connection URI
    
    When connecting through SSH tunnel:
    - We connect to localhost:port (tunneled to EC2)
    - MongoDB on EC2 will handle replica set communication with other members
    - We specify replicaSet=rs0 so the client knows it's a replica set
    """
    if use_replica_set:
        replica_param = f"?replicaSet={REPLICA_SET_NAME}"
    else:
        replica_param = ""
    
    # Build URI - when tunneling, we connect to localhost:port
    # The MongoDB instance on EC2 will communicate with other replica set members
    if username and password:
        if replica_param:
            return f"mongodb://{username}:{password}@localhost:{port}/{replica_param}"
        else:
            return f"mongodb://{username}:{password}@localhost:{port}"
    else:
        if replica_param:
            return f"mongodb://localhost:{port}/{replica_param}"
        else:
            return f"mongodb://localhost:{port}"


def create_direct_replica_set_uri(username=None, password=None):
    """
    Create MongoDB URI with all replica set members (for reference)
    This is used when connecting directly from within EC2 network
    """
    members_str = ",".join(REPLICA_SET_MEMBERS)
    if username and password:
        return f"mongodb://{username}:{password}@{members_str}/?replicaSet={REPLICA_SET_NAME}"
    else:
        return f"mongodb://{members_str}/?replicaSet={REPLICA_SET_NAME}"


class SSHTunnel:
    """Simple SSH tunnel using paramiko"""
    def __init__(self, ssh_host, ssh_port, ssh_username, ssh_pkey, remote_host, remote_port, local_port):
        self.ssh_host = ssh_host
        self.ssh_port = ssh_port
        self.ssh_username = ssh_username
        self.ssh_pkey = ssh_pkey
        self.remote_host = remote_host
        self.remote_port = remote_port
        self.local_port = local_port
        self.ssh_client = None
        self.transport = None
        self.local_socket = None
        self.server_thread = None
        self.running = False
    
    def start(self):
        """Start the SSH tunnel"""
        # Connect to SSH server
        self.ssh_client = paramiko.SSHClient()
        self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        # Load private key - try different key types
        private_key = None
        key_errors = []
        
        # Try RSA key first (most common for EC2)
        try:
            private_key = paramiko.RSAKey.from_private_key_file(self.ssh_pkey)
        except Exception as e:
            key_errors.append(f"RSA: {str(e)}")
        
        # Try Ed25519 key
        if private_key is None:
            try:
                private_key = paramiko.Ed25519Key.from_private_key_file(self.ssh_pkey)
            except Exception as e:
                key_errors.append(f"Ed25519: {str(e)}")
        
        # Try ECDSA key
        if private_key is None:
            try:
                private_key = paramiko.ECDSAKey.from_private_key_file(self.ssh_pkey)
            except Exception as e:
                key_errors.append(f"ECDSA: {str(e)}")
        
        # Try with password=None for encrypted keys (RSA)
        if private_key is None:
            try:
                private_key = paramiko.RSAKey.from_private_key_file(self.ssh_pkey, password=None)
            except Exception as e:
                key_errors.append(f"RSA (no password): {str(e)}")
        
        if private_key is None:
            raise Exception(f"Could not load private key. Tried: {', '.join(key_errors)}")
        
        # Connect
        self.ssh_client.connect(
            hostname=self.ssh_host,
            port=self.ssh_port,
            username=self.ssh_username,
            pkey=private_key,
            timeout=10
        )
        
        # Create transport and start forwarding
        self.transport = self.ssh_client.get_transport()
        self.transport.set_keepalive(30)
        
        # Start local server
        self.local_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.local_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.local_socket.bind(('127.0.0.1', self.local_port))
        self.local_socket.listen(5)
        
        self.running = True
        self.server_thread = threading.Thread(target=self._forward_connections, daemon=True)
        self.server_thread.start()
    
    def _forward_connections(self):
        """Forward connections from local port to remote port"""
        while self.running:
            try:
                local_conn, addr = self.local_socket.accept()
                if not self.running:
                    break
                
                # Create channel to remote host
                channel = self.transport.open_channel(
                    'direct-tcpip',
                    (self.remote_host, self.remote_port),
                    addr
                )
                
                # Forward data in both directions
                def forward(local, remote):
                    try:
                        while True:
                            data = local.recv(4096)
                            if not data:
                                break
                            remote.send(data)
                    except:
                        pass
                    finally:
                        local.close()
                        remote.close()
                
                threading.Thread(target=forward, args=(local_conn, channel), daemon=True).start()
                threading.Thread(target=forward, args=(channel, local_conn), daemon=True).start()
            except:
                if self.running:
                    break
    
    def stop(self):
        """Stop the SSH tunnel"""
        self.running = False
        if self.local_socket:
            try:
                self.local_socket.close()
            except:
                pass
        if self.ssh_client:
            try:
                self.ssh_client.close()
            except:
                pass


def connect_to_mongodb(test_connection=True):
    """
    Connect to MongoDB on EC2 via SSH tunnel
    
    Args:
        test_connection: If True, test the connection and print stats
    
    Returns:
        tuple: (tunnel, client, db, collection) or (None, None, None, None) on error
    """
    print("="*70)
    print("MONGODB EC2 CONNECTION")
    print("="*70)
    
    # Read EC2 address
    ec2_ip = read_ec2_address()
    if not ec2_ip:
        print("❌ Could not read EC2 address")
        return None, None, None, None
    
    print(f"\n📡 EC2 Public IP: {ec2_ip}")
    
    # Check PEM file
    if not PEM_FILE.exists():
        print(f"❌ Error: PEM file not found at {PEM_FILE}")
        return None, None, None, None
    
    print(f"🔑 Using PEM file: {PEM_FILE}")
    
    # Read MongoDB credentials
    username, password = read_mongo_credentials()
    if username:
        print(f"👤 MongoDB Username: {username}")
    
    # Create SSH tunnel
    print(f"\n🔌 Creating SSH tunnel...")
    print(f"   EC2: {ec2_ip}:22")
    print(f"   Local port: {LOCAL_BIND_PORT} -> EC2: {MONGO_HOST}:{MONGO_PORT}")
    
    try:
        tunnel = SSHTunnel(
            ssh_host=ec2_ip,
            ssh_port=22,
            ssh_username=SSH_USERNAME,
            ssh_pkey=str(PEM_FILE),
            remote_host=MONGO_HOST,
            remote_port=MONGO_PORT,
            local_port=LOCAL_BIND_PORT
        )
        tunnel.start()
        # Small delay to ensure tunnel is ready
        time.sleep(0.5)
        print(f"✅ SSH tunnel established on localhost:{LOCAL_BIND_PORT}")
        
    except Exception as e:
        print(f"❌ Failed to create SSH tunnel: {e}")
        import traceback
        traceback.print_exc()
        return None, None, None, None
    
    # Connect to MongoDB
    print(f"\n📦 Connecting to MongoDB replica set...")
    print(f"   Replica Set: {REPLICA_SET_NAME}")
    print(f"   Members (private IPs): {', '.join(REPLICA_SET_MEMBERS)}")
    print(f"   Connecting through tunnel to: localhost:{LOCAL_BIND_PORT}")
    print(f"\n   Direct URI (for reference, when connecting from EC2):")
    direct_uri = create_direct_replica_set_uri(username, password)
    print(f"   {direct_uri}")
    print(f"\n   ⚠️  When tunneling, we connect to a single endpoint.")
    print(f"   MongoDB on EC2 will handle replica set communication internally.")
    
    # When connecting through SSH tunnel, connect to single endpoint (localhost:27018)
    # Use directConnection=True to bypass replica set discovery (since private IPs aren't reachable)
    # The MongoDB server will still handle replica set operations internally
    mongo_uri = create_mongo_uri(username, password, LOCAL_BIND_PORT, use_replica_set=False)
    
    try:
        # Connect directly to the tunneled endpoint
        # MongoDB server on EC2 will handle replica set operations with other members
        client = MongoClient(
            mongo_uri,
            serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000,
            socketTimeoutMS=10000,
            directConnection=True  # Direct connection - bypass replica set discovery
        )
        
        # Test connection
        client.admin.command('ping')
        print("✅ MongoDB connection successful!")
        print("   Connected through SSH tunnel to one replica set member")
        print("   MongoDB server will handle replica set operations internally")
        
        # Try to get replica set status (may work if we're connected to primary)
        try:
            rs_status = client.admin.command('replSetGetStatus')
            primary = None
            members_info = []
            for member in rs_status.get('members', []):
                state = member.get('stateStr', 'Unknown')
                name = member.get('name', 'Unknown')
                if state == 'PRIMARY':
                    primary = name
                members_info.append(f"{name} ({state})")
            
            if primary:
                print(f"\n   Replica Set Status:")
                print(f"   Primary: {primary}")
                for info in members_info:
                    if info != f"{primary} (PRIMARY)":
                        print(f"   {info}")
        except Exception as e:
            # Not connected to primary or replica set commands not available
            pass
        
        # Get database and collection
        db = client[MONGO_DB]
        collection = db[MONGO_COLLECTION]
        
        if test_connection:
            # Print stats
            doc_count = collection.count_documents({})
            print(f"\n📊 Database: {MONGO_DB}")
            print(f"📊 Collection: {MONGO_COLLECTION}")
            print(f"📊 Total documents: {doc_count:,}")
            
            # Check for indexes
            indexes = list(collection.list_indexes())
            print(f"📊 Indexes: {len(indexes)}")
            for idx in indexes[:5]:  # Show first 5
                print(f"   - {idx['name']}")
            if len(indexes) > 5:
                print(f"   ... and {len(indexes) - 5} more")
        
        return tunnel, client, db, collection
        
    except Exception as e:
        print(f"❌ Failed to connect to MongoDB: {e}")
        print(f"\n💡 Note: The replica set members use private IPs:")
        print(f"   {', '.join(REPLICA_SET_MEMBERS)}")
        print(f"   MongoDB on EC2 will handle replica set communication internally.")
        tunnel.stop()
        return None, None, None, None


def main():
    """Main function to test connection"""
    tunnel, client, db, collection = connect_to_mongodb(test_connection=True)
    
    if tunnel and client:
        print("\n" + "="*70)
        print("✅ Connection successful! You can now use the MongoDB client.")
        print("="*70)
        print("\nExample usage:")
        print("  tunnel, client, db, collection = connect_to_mongodb()")
        print("  # Use collection to query data")
        print("  # ...")
        print("  tunnel.stop()  # Don't forget to close the tunnel!")
        print("\n⚠️  Note: Keep this script running or the tunnel will close.")
        print("   Press Ctrl+C to exit and close the tunnel.")
        
        try:
            # Keep tunnel open
            input("\nPress Enter to close the connection...")
        except KeyboardInterrupt:
            print("\n\nClosing connection...")
        finally:
            if client:
                client.close()
            if tunnel:
                tunnel.stop()
            print("✅ Connection closed")
    else:
        print("\n❌ Failed to establish connection")
        sys.exit(1)


if __name__ == "__main__":
    main()

