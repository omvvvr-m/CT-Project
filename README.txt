======================================================================
Python TCP Socket Client-Server Network Application
Course: Communication Technology — Final Project
======================================================================

1. OVERVIEW
-----------
This project implements a multi-client TCP client-server application
using Python standard-library sockets and threads. It supports:
- Client login with duplicate/invalid username rejection
- At least 3 simultaneous clients without blocking (thread-per-client)
- Online users listing (USERS)
- Server file listing (LIST_FILES)
- Chunked file upload & download with SHA-256 integrity verification
- Safe allow-listed server command execution (RUN)
- Persistent server logging to server.log and error handling


2. PROJECT FILES & FOLDERS
--------------------------
- server.py          : TCP server, thread-per-client handler, request router
- client.py          : Interactive TCP client CLI
- protocol.py        : Newline-delimited text protocol & buffered socket I/O
- config.py          : Shared host, port, encoding, chunk size, and paths
- file_transfer.py   : Server-side UPLOAD, DOWNLOAD, and LIST_FILES handlers
- integrity.py       : Chunked SHA-256 calculation and hash verification
- commands.py        : Allow-listed server commands (TIME, HOSTNAME, SERVER_INFO, LIST_FILES)
- logging_config.py  : Console + UTF-8 file logging setup
- server_files/      : Folder on the server storing uploaded/shared files
- downloads/         : Folder on the client storing downloaded files
- server.log         : Log file recording connections, transfers, commands, and errors
- tests/             : Unit and integration test suite


3. REQUIREMENTS
---------------
- Python 3.10+ (uses only the Python standard library; no pip packages needed)


4. HOW TO RUN
-------------
Step 1: Start the Server (on the host machine)
    python server.py

    The server binds to 0.0.0.0:5000 and prints its LAN IP and port, e.g.:
    2026-12-14 05:10:00,000 | INFO | Server started. Clients connect to 192.168.1.10:5000

Step 2: Start 3 or More Clients (on the same machine or other devices on the LAN)
    Option A (interactive prompt - press Enter for default 127.0.0.1:5000):
        python client.py

    Option B (pass server IP directly, useful from another device on the LAN):
        python client.py <SERVER_IP> [PORT]
        Example: python client.py 192.168.1.10 5000

    Note: If connecting across separate devices on a LAN, ensure Windows
    Firewall (or host firewall) allows incoming TCP traffic on port 5000.


5. AVAILABLE CLIENT COMMANDS & PROTOCOL
---------------------------------------
Once connected, enter a username to log in (LOGIN <username>).
Duplicate usernames are rejected with ERROR|Username already taken.

Menu options:
1. USERS
   Protocol: USERS -> Users|<user1>,<user2>,...
   Lists all currently logged-in clients.

2. LIST_FILES
   Protocol: LIST_FILES -> FILES|<name1>|<size1>|<name2>|<size2>...
   Lists files available in server_files/ with their sizes in bytes.

3. UPLOAD
   Protocol: UPLOAD <filename>|<size>|<sha256>
             Server -> READY (or ERROR|<reason>)
             Client -> <size> raw bytes in CHUNK_SIZE (4096) chunks
             Server -> FILE_OK|<filename> or FILE_ERROR|<filename>
   Calculates SHA-256 before sending, uploads in chunks, and waits for
   server-side SHA-256 verification.

4. DOWNLOAD
   Protocol: DOWNLOAD <filename>
             Server -> FILE_META|<filename>|<size>|<sha256> (or ERROR|<reason>)
             Server -> <size> raw bytes in CHUNK_SIZE (4096) chunks
             Client -> FILE_OK|<filename> or FILE_ERROR|<filename>
   Saves received chunks to a temporary .part file, prints both sender and
   receiver SHA-256 hashes, and only moves the file into downloads/ if the
   hashes match.

5. RUN
   Protocol: RUN <command> -> OK|<output> or ERROR|<reason>
   Approved commands only:
   - TIME         : Current server date and time
   - HOSTNAME     : Server machine hostname
   - SERVER_INFO  : Server OS and Python version
   - LIST_FILES   : Comma-separated list of files in server_files/
   Any other command (e.g., WHOAMI, DIR) is safely rejected.

6. LOGOUT
   Protocol: LOGOUT -> LOGOUT_OK
   Cleanly disconnects the client and removes it from online users.


6. RUNNING AUTOMATED TESTS
--------------------------
Run all unit and integration tests from the project root:
    python -m unittest discover -s tests -v
    python tests/test_commands.py


7. DEMO CHECKLIST
-----------------
1. Start server.py and verify it prints its IP and port (5000).
2. Connect 3 clients (e.g. alice, bob, charlie) simultaneously.
3. Try logging in with an already-taken username (e.g. alice) to show duplicate rejection.
4. Run USERS from a client to see all 3 online users.
5. Upload a local file from one client; confirm matching SHA-256 hashes and FILE_OK.
6. Run LIST_FILES from another client to see the uploaded file.
7. Download that file from another client into downloads/; confirm matching sender/receiver SHA-256 hashes.
8. Run approved commands (RUN TIME, RUN HOSTNAME, RUN SERVER_INFO).
9. Test error handling: RUN WHOAMI (unsupported command) and DOWNLOAD missing.txt (missing file).
10. Logout cleanly and inspect server.log for all recorded events.
