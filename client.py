"""TCP client CLI for the Communication Technology final project.

Connects to the server, logs in with a unique username, and supports listing
online users, listing server files, chunked file upload/download with SHA-256
integrity verification, executing approved server commands, and clean logout.
"""

import argparse
import os
import socket

from config import CHUNK_SIZE, CLIENT_HOST, DOWNLOADS_DIR, PORT, SOCKET_TIMEOUT
from integrity import build_status, get_file_metadata, verify_file
from protocol import (
    build_message,
    parse_response,
    receive_exact,
    receive_message,
    send_message,
)


def request_users(sock, buffer):
    """Fetch and display the list of currently online users."""
    send_message(sock, build_message("USERS"))
    response = receive_message(sock, buffer)
    if response is None:
        print("Server disconnected.")
        return False

    resp_type, resp_data = parse_response(response)
    if resp_type.upper() == "USERS":
        print("\nOnline Users:")
        if resp_data:
            for user in resp_data.split(","):
                print(f" - {user}")
        else:
            print("No users online.")
    else:
        print(response)
    return True


def request_list_files(sock, buffer):
    """Fetch and display the files available on the server."""
    send_message(sock, build_message("LIST_FILES"))
    response = receive_message(sock, buffer)
    if response is None:
        print("Server disconnected.")
        return False

    resp_type, resp_data = parse_response(response)
    if resp_type == "FILES":
        print("\nServer Files:")
        if not resp_data:
            print("No files available on server.")
            return True

        parts = resp_data.split("|")
        for idx in range(0, len(parts) - 1, 2):
            name = parts[idx]
            size = parts[idx + 1]
            print(f" - {name} ({size} bytes)")
    elif resp_type == "OK":
        print(f"\nServer Files: {resp_data}")
    else:
        print(response)
    return True


def upload_file(sock, buffer, filepath):
    """Upload a local file in chunks with SHA-256 verification."""
    cleaned_path = filepath.strip().strip('"').strip("'")
    if not cleaned_path:
        print("No file path provided.")
        return True

    if not os.path.isfile(cleaned_path):
        print(f"Local file not found: {cleaned_path}")
        return True

    filename, size, digest = get_file_metadata(cleaned_path)
    print(f"Uploading '{filename}' ({size} bytes)...")
    print(f"Sender SHA-256: {digest}")

    try:
        send_message(sock, build_message("UPLOAD", f"{filename}|{size}|{digest}"))
    except ValueError as exc:
        print(f"Invalid upload request: {exc}")
        return True

    response = receive_message(sock, buffer)
    if response is None:
        print("Server disconnected.")
        return False

    if response != "READY":
        print(f"Upload rejected: {response}")
        return True

    with open(cleaned_path, "rb") as file_obj:
        while True:
            chunk = file_obj.read(CHUNK_SIZE)
            if not chunk:
                break
            sock.sendall(chunk)

    status = receive_message(sock, buffer)
    if status is None:
        print("Server disconnected before confirming upload.")
        return False

    resp_type, resp_data = parse_response(status)
    if resp_type == "FILE_OK":
        print(f"Upload complete and verified by server: {resp_data}")
    elif resp_type == "FILE_ERROR":
        print(f"Integrity error: server rejected '{resp_data}' due to SHA-256 mismatch.")
    else:
        print(f"Unexpected upload response: {status}")
    return True


def download_file(sock, buffer, filename, downloads_dir=DOWNLOADS_DIR):
    """Download a file from the server in chunks and verify its SHA-256 hash."""
    cleaned_name = filename.strip()
    if not cleaned_name:
        print("No filename provided.")
        return True

    os.makedirs(downloads_dir, exist_ok=True)

    try:
        send_message(sock, build_message("DOWNLOAD", cleaned_name))
    except ValueError as exc:
        print(f"Invalid download request: {exc}")
        return True

    response = receive_message(sock, buffer)
    if response is None:
        print("Server disconnected.")
        return False

    resp_type, resp_data = parse_response(response)
    if resp_type == "ERROR":
        print(f"Download failed: {response}")
        return True

    if resp_type != "FILE_META":
        print(f"Unexpected server response: {response}")
        return True

    parts = resp_data.split("|")
    if len(parts) != 3:
        print(f"Malformed FILE_META response: {response}")
        return True

    meta_name, size_text, expected_hash = parts
    if (
        not size_text.isdigit()
        or os.path.basename(meta_name) != meta_name
        or meta_name in ("", ".", "..")
    ):
        print(f"Unsafe or invalid file metadata received: {response}")
        return True

    size = int(size_text)
    final_path = os.path.join(downloads_dir, meta_name)
    part_path = final_path + ".part"

    print(f"Downloading '{meta_name}' ({size} bytes)...")
    try:
        with open(part_path, "wb") as file_obj:
            remaining = size
            while remaining > 0:
                chunk = receive_exact(sock, buffer, min(CHUNK_SIZE, remaining))
                file_obj.write(chunk)
                remaining -= len(chunk)

        if verify_file(part_path, expected_hash, chunk_size=CHUNK_SIZE):
            os.replace(part_path, final_path)
            send_message(sock, build_status(meta_name, True))
            print(f"Download complete and verified: {final_path}")
        else:
            os.remove(part_path)
            send_message(sock, build_status(meta_name, False))
            print("Integrity error: SHA-256 mismatch! Transfer failed and file was discarded.")
    finally:
        if os.path.exists(part_path):
            os.remove(part_path)

    return True


def run_server_command(sock, buffer, command_name):
    """Request execution of an approved server-side command."""
    cleaned = command_name.strip()
    if not cleaned:
        print("Command must not be empty.")
        return True

    try:
        send_message(sock, build_message("RUN", cleaned))
    except ValueError as exc:
        print(f"Invalid command: {exc}")
        return True

    response = receive_message(sock, buffer)
    if response is None:
        print("Server disconnected.")
        return False

    resp_type, resp_data = parse_response(response)
    if resp_type == "OK":
        print(f"Command output: {resp_data}")
    else:
        print(f"Server response: {response}")
    return True


def login_loop(sock, buffer):
    """Prompt until login succeeds or the user chooses to quit."""
    while True:
        username = input("Enter your username (or 'quit' to exit): ").strip()
        if username.lower() == "quit":
            return None
        if not username:
            print("Username cannot be empty.")
            continue

        try:
            send_message(sock, build_message("LOGIN", username))
        except ValueError as exc:
            print(f"Invalid input: {exc}")
            continue

        response = receive_message(sock, buffer)
        if response is None:
            print("Server disconnected during login.")
            return None

        if response == "LOGIN_OK":
            print(f"Login successful as '{username}'.")
            return username

        print(f"Login failed: {response}")


def interactive_session(sock):
    """Run login and the interactive command menu over an open socket."""
    buffer = bytearray()
    username = login_loop(sock, buffer)
    if username is None:
        return

    while True:
        print("\n=== MENU ===")
        print("1. USERS        (Show online users)")
        print("2. LIST_FILES   (Show files on server)")
        print("3. UPLOAD       (Upload a file with SHA-256)")
        print("4. DOWNLOAD     (Download a file with SHA-256)")
        print("5. RUN          (Execute approved server command)")
        print("6. LOGOUT       (Disconnect cleanly)")

        choice = input("Choose (1-6): ").strip()

        if choice == "1":
            if not request_users(sock, buffer):
                break
        elif choice == "2":
            if not request_list_files(sock, buffer):
                break
        elif choice == "3":
            path = input("Enter local file path to upload: ")
            if not upload_file(sock, buffer, path):
                break
        elif choice == "4":
            name = input("Enter filename on server to download: ")
            if not download_file(sock, buffer, name):
                break
        elif choice == "5":
            print("Approved commands: TIME, HOSTNAME, SERVER_INFO, LIST_FILES")
            cmd = input("Enter command to run on server: ")
            if not run_server_command(sock, buffer, cmd):
                break
        elif choice == "6":
            send_message(sock, build_message("LOGOUT"))
            response = receive_message(sock, buffer)
            print(response if response is not None else "Disconnected.")
            break
        else:
            print("Invalid choice. Please select 1-6.")


def resolve_endpoint(args):
    """Resolve server host and port from CLI args or user prompt."""
    host = args.host
    port = args.port
    if host:
        return host, (port if port is not None else PORT)

    entered = input(f"Server IP [{CLIENT_HOST}]: ").strip()
    host = entered or CLIENT_HOST

    if port is None:
        entered_port = input(f"Server Port [{PORT}]: ").strip()
        if entered_port:
            try:
                port = int(entered_port)
            except ValueError:
                raise ValueError(f"Invalid port number: {entered_port}")
        else:
            port = PORT

    return host, port


def main():
    parser = argparse.ArgumentParser(description="TCP client for CT Project")
    parser.add_argument("host", nargs="?", help="Server IP address or hostname")
    parser.add_argument("port", nargs="?", type=int, help="Server TCP port")
    args = parser.parse_args()

    try:
        host, port = resolve_endpoint(args)
    except ValueError as exc:
        print(exc)
        return

    os.makedirs(DOWNLOADS_DIR, exist_ok=True)

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(SOCKET_TIMEOUT)

    try:
        print(f"Connecting to {host}:{port}...")
        sock.connect((host, port))
        print("Connected.")
        interactive_session(sock)
    except (OSError, ConnectionError, ValueError) as exc:
        print(f"Connection error: {exc}")
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
