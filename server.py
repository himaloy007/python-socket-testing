import socket
import threading
import json
import os

clients = []   # list of all connected client sockets

def broadcast(message, sender_socket):
    """Send message to all clients except the sender."""
    for client in clients: 
        if client != sender_socket:
            try:
                client.send(message)
            except:
                pass

def handle_client(client_socket, address):
    """
    Handle income client's join request and file transfers
    """
    print(f"[NEW CONNECTION] {address} connected.")
    while True:
        try:
            # First, receive the message type indicator (4 bytes)
            msg_type = client_socket.recv(4).decode().strip()
            
            if not msg_type:
                break
            
            if msg_type == "TXT":
                # Text message
                msg_len = int.from_bytes(client_socket.recv(4), 'big')
                msg = client_socket.recv(msg_len)
                # Broadcast with type indicator
                broadcast(b"TXT " + len(msg).to_bytes(4, 'big') + msg, client_socket)
                
            elif msg_type == "FILE":
                # File transfer
                # Receive metadata length
                meta_len = int.from_bytes(client_socket.recv(4), 'big')
                metadata = json.loads(client_socket.recv(meta_len).decode())
                
                filename = metadata['filename']
                filesize = metadata['filesize']
                sender = metadata['sender']
                
                print(f"[FILE TRANSFER] {sender} sending {filename} ({filesize} bytes)")
                
                # Receive file data
                file_data = b""
                remaining = filesize
                while remaining > 0:
                    chunk = client_socket.recv(min(4096, remaining))
                    if not chunk:
                        break
                    file_data += chunk
                    remaining -= len(chunk)
                
                # Broadcast file to other clients
                file_header = b"FILE" + len(json.dumps(metadata).encode()).to_bytes(4, 'big') + json.dumps(metadata).encode()
                broadcast(file_header + file_data, client_socket)
                
        except Exception as e:
            print(f"[ERROR] {address}: {e}")
            break

    # Remove disconnected client
    if client_socket in clients:
        clients.remove(client_socket)
    client_socket.close()
    print(f"[DISCONNECTED] {address}")

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 5000))
    server.listen()

    print("[SERVER RUNNING] Waiting for clients...")

    while True:
        client_socket, addr = server.accept()
        clients.append(client_socket)

        thread = threading.Thread(target=handle_client, args=(client_socket, addr))
        thread.start()

start_server()
