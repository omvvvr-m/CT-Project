"""Shared configuration for the TCP client-server application."""

import os

# Directory containing this config file. Using the file location keeps paths
# correct no matter which directory the application is started from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Server binds on all interfaces; the client connects to the local machine.
SERVER_HOST = "0.0.0.0"
CLIENT_HOST = "127.0.0.1"
PORT = 5000

# All control messages are UTF-8 text terminated by a newline.
ENCODING = "utf-8"

# Socket receive size and the largest allowed control message.
RECV_SIZE = 1024
MAX_MESSAGE_SIZE = 4096

# Chunk size used when hashing or transferring files.
CHUNK_SIZE = 4096

# Idle client timeout on the server, in seconds.
SOCKET_TIMEOUT = 240

# Application directories.
SERVER_FILES_DIR = os.path.join(BASE_DIR, "server_files")
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
LOG_FILE = os.path.join(BASE_DIR, "server.log")

# Logging configuration.
LOG_FORMAT = "%(asctime)s | %(levelname)s | %(message)s"
LOG_LEVEL = "INFO"
