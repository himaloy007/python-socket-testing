# Chat Application with File Transfer - Technical Documentation

## System Overview

This is a multi-client chat application built using Python's socket programming that supports both text messaging and file transfers. The system follows a client-server architecture where multiple clients can connect to a central server, exchange messages, and share files in real-time.

## Architecture

### Communication Model
- **Protocol**: TCP (Transmission Control Protocol) via `socket.SOCK_STREAM`
- **IP Address**: 127.0.0.1 (localhost) - for local network testing
- **Port**: 5000
- **Pattern**: Broadcasting - messages/files sent by one client are relayed to all other connected clients

### Key Components
1. **Server** (`server.py`) - Central hub managing all client connections
2. **Client** (`client.py`) - Individual user interface for chatting and file sharing

---

## Server Implementation (`server.py`)

### Data Structures

```python
clients = []  # Global list storing all active client socket objects
```
This list maintains references to all connected clients, enabling broadcast functionality.

### Core Functions

#### 1. `broadcast(message, sender_socket)`
**Purpose**: Distributes messages/files to all clients except the sender

**Parameters**:
- `message` (bytes): The complete message packet including type indicator, length, and payload
- `sender_socket` (socket): The socket object of the originating client

**Logic**:
```python
for client in clients: 
    if client != sender_socket:  # Skip sender to avoid echo
        try:
            client.send(message)
        except:
            pass  # Silently handle disconnected clients
```

**Error Handling**: Uses try-except to prevent crashes when sending to disconnected clients.

---

#### 2. `handle_client(client_socket, address)`
**Purpose**: Manages individual client connections in separate threads

**Message Protocol Structure**:

All communications follow a structured format:

**Text Messages:**
```
[4 bytes: "TXT "] + [4 bytes: message length] + [variable: message data]
```

**File Transfers:**
```
[4 bytes: "FILE"] + [4 bytes: metadata length] + [variable: JSON metadata] + [variable: file data]
```

**Detailed Flow**:

1. **Type Detection** (4 bytes):
   ```python
   msg_type = client_socket.recv(4).decode().strip()
   ```
   - Receives first 4 bytes to identify message type
   - "TXT " = text message
   - "FILE" = file transfer

2. **Text Message Handling**:
   ```python
   if msg_type == "TXT":
       msg_len = int.from_bytes(client_socket.recv(4), 'big')
       msg = client_socket.recv(msg_len)
       broadcast(b"TXT " + len(msg).to_bytes(4, 'big') + msg, client_socket)
   ```
   - Reads 4-byte length indicator (big-endian format)
   - Receives exact number of bytes for the message
   - Repackages and broadcasts to other clients

3. **File Transfer Handling**:
   ```python
   elif msg_type == "FILE":
       # Step 1: Receive metadata
       meta_len = int.from_bytes(client_socket.recv(4), 'big')
       metadata = json.loads(client_socket.recv(meta_len).decode())
       
       # Step 2: Extract file information
       filename = metadata['filename']
       filesize = metadata['filesize']
       sender = metadata['sender']
       
       # Step 3: Receive file in chunks
       file_data = b""
       remaining = filesize
       while remaining > 0:
           chunk = client_socket.recv(min(4096, remaining))
           if not chunk:
               break
           file_data += chunk
           remaining -= len(chunk)
       
       # Step 4: Broadcast to other clients
       file_header = b"FILE" + len(json.dumps(metadata).encode()).to_bytes(4, 'big') + json.dumps(metadata).encode()
       broadcast(file_header + file_data, client_socket)
   ```

   **Metadata Structure** (JSON):
   ```json
   {
       "filename": "example.txt",
       "filesize": 1024,
       "sender": "Alice"
   }
   ```

   **Chunked Reading**: Files are received in 4KB chunks to handle large files efficiently without overwhelming memory.

4. **Disconnection Handling**:
   ```python
   if client_socket in clients:
       clients.remove(client_socket)
   client_socket.close()
   ```
   - Removes client from broadcast list
   - Closes socket to free resources

---

#### 3. `start_server()`
**Purpose**: Initializes server and accepts client connections

**Flow**:
```python
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # Create TCP socket
server.bind(("127.0.0.1", 5000))  # Bind to address and port
server.listen()  # Enable listening mode

while True:  # Infinite loop for accepting connections
    client_socket, addr = server.accept()  # Blocking call - waits for client
    clients.append(client_socket)  # Add to client list
    
    # Create dedicated thread for this client
    thread = threading.Thread(target=handle_client, args=(client_socket, addr))
    thread.start()  # Non-blocking - allows server to accept more clients
```

**Threading Model**: Each client gets its own thread, enabling concurrent handling of multiple clients without blocking.

---

## Client Implementation (`client.py`)

### Core Functions

#### 1. `receive_messages(sock)`
**Purpose**: Continuously listens for incoming messages and files from server

**Thread Context**: Runs in a daemon thread, automatically terminates when main program exits

**Processing Logic**:

1. **Type Detection**:
   ```python
   msg_type = sock.recv(4).decode().strip()
   ```

2. **Text Message Reception**:
   ```python
   if msg_type == "TXT":
       msg_len = int.from_bytes(sock.recv(4), 'big')
       message = sock.recv(msg_len).decode()
       print(message)  # Display in console
   ```

3. **File Reception**:
   ```python
   elif msg_type == "FILE":
       # Receive and parse metadata
       meta_len = int.from_bytes(sock.recv(4), 'big')
       metadata = json.loads(sock.recv(meta_len).decode())
       
       # Extract file details
       filename = metadata['filename']
       filesize = metadata['filesize']
       sender = metadata['sender']
       
       # Receive file data in chunks
       file_data = b""
       remaining = filesize
       while remaining > 0:
           chunk = sock.recv(min(4096, remaining))
           if not chunk:
               break
           file_data += chunk
           remaining -= len(chunk)
       
       # Save to disk with prefix
       save_path = f"received_{filename}"
       with open(save_path, 'wb') as f:
           f.write(file_data)
       
       print(f"[FILE SAVED] {save_path}\n")
   ```

**File Naming**: Received files are prefixed with `received_` to prevent accidental overwrites of existing files.

---

#### 2. `send_file(client, username, filepath)`
**Purpose**: Handles file upload to server

**Parameters**:
- `client` (socket): Active connection to server
- `username` (str): Sender's display name
- `filepath` (str): Absolute or relative path to file

**Process**:

1. **Validation**:
   ```python
   if not os.path.exists(filepath):
       print(f"Error: File '{filepath}' not found.")
       return
   ```

2. **Metadata Preparation**:
   ```python
   filename = os.path.basename(filepath)  # Extract filename from path
   filesize = os.path.getsize(filepath)   # Get file size in bytes
   
   metadata = {
       'filename': filename,
       'filesize': filesize,
       'sender': username
   }
   metadata_json = json.dumps(metadata).encode()
   ```

3. **Transmission**:
   ```python
   # Send header
   client.send(b"FILE")  # 4-byte type indicator
   client.send(len(metadata_json).to_bytes(4, 'big'))  # Metadata length
   client.send(metadata_json)  # Metadata payload
   
   # Send file data in chunks
   with open(filepath, 'rb') as f:
       while True:
           chunk = f.read(4096)  # Read 4KB at a time
           if not chunk:
               break
           client.send(chunk)
   ```

**Binary Mode**: Files are opened in `'rb'` mode to handle any file type (text, images, executables, etc.).

---

#### 3. `start_client()`
**Purpose**: Main client function - handles connection and user input

**Initialization**:
```python
client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect(("127.0.0.1", 5000))  # Connect to server
username = input("Enter your name: ").strip()
```

**Receiver Thread Setup**:
```python
threading.Thread(target=receive_messages, args=(client,), daemon=True).start()
```
- `daemon=True`: Thread terminates when main program exits
- Enables simultaneous sending and receiving

**Input Loop**:
```python
while True:
    msg = input("")
    
    if msg.startswith("/file "):
        # File transfer command
        filepath = msg[6:].strip()  # Extract path after "/file "
        send_file(client, username, filepath)
    else:
        # Regular text message
        full_msg = f"{username}: {msg}"
        msg_bytes = full_msg.encode()
        
        # Send with protocol wrapper
        client.send(b"TXT ")  # Type indicator
        client.send(len(msg_bytes).to_bytes(4, 'big'))  # Length
        client.send(msg_bytes)  # Message content
```

**Command Syntax**:
- Regular message: `Hello everyone!`
- File transfer: `/file C:\path\to\document.pdf`

---

## Protocol Specification

### Message Format

#### Text Messages
```
Byte Structure:
[0-3]:   Type indicator ("TXT ")
[4-7]:   Message length (4 bytes, big-endian integer)
[8-...]: UTF-8 encoded message string
```

**Example**: Sending "Alice: Hello"
```
b'TXT ' + b'\x00\x00\x00\x0c' + b'Alice: Hello'
         (12 bytes)
```

#### File Messages
```
Byte Structure:
[0-3]:     Type indicator ("FILE")
[4-7]:     Metadata length (4 bytes, big-endian integer)
[8-...]:   JSON metadata string
[...-...]: Raw file bytes
```

**Example Metadata**:
```json
{
    "filename": "report.pdf",
    "filesize": 524288,
    "sender": "Bob"
}
```

### Why Big-Endian?
```python
len(msg_bytes).to_bytes(4, 'big')
```
Big-endian byte order is network standard (RFC 1700), ensuring cross-platform compatibility.

---

## Threading Model

### Server Threading
```
Main Thread (start_server)
    │
    ├─── Client Thread 1 (handle_client)
    ├─── Client Thread 2 (handle_client)
    ├─── Client Thread 3 (handle_client)
    └─── ...
```

Each client connection spawns an independent thread, allowing the server to handle multiple clients simultaneously without blocking.

### Client Threading
```
Main Thread (start_client)
    │
    ├─── Input Loop (sends messages/files)
    └─── Daemon Thread (receive_messages)
```

The receiver thread runs in the background, constantly listening for incoming data while the main thread handles user input.

---

## Error Handling

### Server-Side
1. **Broadcast Failures**: Wrapped in try-except to continue if a client disconnects during send
2. **Client Handler Exceptions**: Catches all exceptions to prevent thread crashes
3. **Client Removal**: Checks existence before removing from list

### Client-Side
1. **File Not Found**: Validates file existence before attempting transfer
2. **Connection Loss**: Catches socket errors and closes gracefully
3. **Decode Errors**: Try-except around message decoding

---

## Limitations and Considerations

### Current Limitations
1. **No Authentication**: Anyone can connect and use any username
2. **No Encryption**: All data transmitted in plaintext
3. **No Message History**: New clients don't see previous messages
4. **Memory Usage**: Large files are loaded entirely into memory
5. **No Acknowledgments**: No confirmation of successful delivery
6. **Single Server**: No load balancing or scalability

### Potential Improvements
1. **Authentication**: Add login system with password verification
2. **Encryption**: Implement SSL/TLS for secure communication
3. **Database**: Store message history in SQLite or PostgreSQL
4. **Streaming**: Use file streaming for large file transfers
5. **Protocol Enhancement**: Add ACK/NACK messages for reliability
6. **GUI**: Replace console with tkinter or PyQt interface
7. **Private Messages**: Add @username syntax for direct messages

---

## Usage Examples

### Starting the System

**Terminal 1 - Server**:
```bash
python server.py
```
Output:
```
[SERVER RUNNING] Waiting for clients...
```

**Terminal 2 - Client 1**:
```bash
python client.py
```
```
Enter your name: Alice
=== You can start chatting! ===
Type your message or use /file <path> to send a file
```

**Terminal 3 - Client 2**:
```bash
python client.py
```
```
Enter your name: Bob
=== You can start chatting! ===
Type your message or use /file <path> to send a file
```

### Text Chat Example

**Alice types**: `Hello Bob!`

**Server logs**:
```
[NEW CONNECTION] ('127.0.0.1', 54321) connected.
[NEW CONNECTION] ('127.0.0.1', 54322) connected.
```

**Bob sees**:
```
Alice: Hello Bob!
```

### File Transfer Example

**Alice types**: `/file C:\Documents\report.pdf`

**Alice sees**:
```
[FILE SENT] report.pdf
```

**Server logs**:
```
[FILE TRANSFER] Alice sending report.pdf (524288 bytes)
```

**Bob sees**:
```
[RECEIVING FILE] report.pdf from Alice (524288 bytes)
[FILE SAVED] received_report.pdf
```

---

## Network Concepts Applied

### 1. **Sockets**
- Abstraction for network endpoints
- `socket.AF_INET` = IPv4 addressing
- `socket.SOCK_STREAM` = TCP protocol (reliable, ordered, connection-based)

### 2. **TCP Three-Way Handshake**
When `client.connect()` is called:
1. Client sends SYN
2. Server responds with SYN-ACK
3. Client sends ACK
4. Connection established

### 3. **Port Binding**
```python
server.bind(("127.0.0.1", 5000))
```
- Reserves port 5000 on localhost
- Only one process can bind to a port at a time

### 4. **Blocking vs Non-Blocking**
- `server.accept()` - blocks until client connects
- `sock.recv()` - blocks until data arrives
- Threading allows "pseudo-non-blocking" behavior

### 5. **Data Serialization**
- **Text**: UTF-8 encoding/decoding
- **Metadata**: JSON serialization
- **Binary**: Direct byte transmission for files

---

## Security Considerations

### Current Vulnerabilities

1. **No Input Validation**: Malicious clients could send malformed data
2. **Buffer Overflow Risk**: No maximum file size limit
3. **Path Traversal**: Filename not sanitized (e.g., `../../etc/passwd`)
4. **Denial of Service**: Clients can flood server with large files
5. **Man-in-the-Middle**: Unencrypted communication

### Recommended Security Measures

```python
# 1. Sanitize filenames
import re
safe_filename = re.sub(r'[^a-zA-Z0-9._-]', '', filename)

# 2. Limit file size
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
if filesize > MAX_FILE_SIZE:
    raise ValueError("File too large")

# 3. Use SSL/TLS
import ssl
context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
secure_socket = context.wrap_socket(server_socket, server_side=True)

# 4. Add timeout
client_socket.settimeout(30.0)
```

---

## Conclusion

This chat application demonstrates fundamental network programming concepts including:
- Client-server architecture
- TCP socket communication
- Multi-threading for concurrency
- Binary protocol design
- File I/O operations

The implementation provides a solid foundation for understanding distributed systems and can be extended with additional features like encryption, authentication, and graphical interfaces.