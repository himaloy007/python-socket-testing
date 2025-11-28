import socket
import threading
import json
import os

def receive_messages(sock):
    """Listen for messages and files from server."""
    while True:
        try:
            # Receive message type
            msg_type = sock.recv(4).decode().strip()
            
            if not msg_type:
                break
            
            if msg_type == "TXT":
                # Text message
                msg_len = int.from_bytes(sock.recv(4), 'big')
                message = sock.recv(msg_len).decode()
                print(message)
                
            elif msg_type == "FILE":
                # File transfer
                meta_len = int.from_bytes(sock.recv(4), 'big')
                metadata = json.loads(sock.recv(meta_len).decode())
                
                filename = metadata['filename']
                filesize = metadata['filesize']
                sender = metadata['sender']
                
                print(f"\n[RECEIVING FILE] {filename} from {sender} ({filesize} bytes)")
                
                # Receive file data
                file_data = b""
                remaining = filesize
                while remaining > 0:
                    chunk = sock.recv(min(4096, remaining))
                    if not chunk:
                        break
                    file_data += chunk
                    remaining -= len(chunk)
                
                # Save file with prefix to avoid overwriting
                save_path = f"received_{filename}"
                with open(save_path, 'wb') as f:
                    f.write(file_data)
                
                print(f"[FILE SAVED] {save_path}\n")
                
        except Exception as e:
            print(f"Disconnected from server. {e}")
            sock.close()
            break

def send_file(client, username, filepath):
    """Send a file to the server."""
    if not os.path.exists(filepath):
        print(f"Error: File '{filepath}' not found.")
        return
    
    filename = os.path.basename(filepath)
    filesize = os.path.getsize(filepath)
    
    # Prepare metadata
    metadata = {
        'filename': filename,
        'filesize': filesize,
        'sender': username
    }
    metadata_json = json.dumps(metadata).encode()
    
    # Send file header: type + metadata length + metadata
    client.send(b"FILE")
    client.send(len(metadata_json).to_bytes(4, 'big'))
    client.send(metadata_json)
    
    # Send file data
    with open(filepath, 'rb') as f:
        while True:
            chunk = f.read(4096)
            if not chunk:
                break
            client.send(chunk)
    
    print(f"[FILE SENT] {filename}")

def start_client():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(("127.0.0.1", 5000))

    username = input("Enter your name: ").strip()

    # Start listening thread
    threading.Thread(target=receive_messages, args=(client,), daemon=True).start()

    print("=== You can start chatting! ===")
    print("Type your message or use /file <path> to send a file")

    while True:
        msg = input("")
        
        if msg.startswith("/file "):
            # File transfer command
            filepath = msg[6:].strip()
            send_file(client, username, filepath)
        else:
            # Regular text message
            full_msg = f"{username}: {msg}"
            msg_bytes = full_msg.encode()
            
            # Send message with type indicator
            client.send(b"TXT ")
            client.send(len(msg_bytes).to_bytes(4, 'big'))
            client.send(msg_bytes)

start_client()
