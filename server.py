"""TCP server for the Communication Technology final project.

Flow: bind/listen -> accept -> one thread per client -> read one request line
-> dispatch to a handler -> send one response. Every important event is logged.
"""

import os
import socket
import threading

import file_transfer
from commands import execute_command
from config import PORT, SERVER_FILES_DIR, SERVER_HOST, SOCKET_TIMEOUT
from logging_config import setup_logging
from protocol import (
    error,
    parse_message,
    receive_message,
    send_message,
    validate_username,
)

log = setup_logging("server")

# username -> client socket. Every access goes through clients_lock because
# many client threads read and modify it at the same time.
clients = {}
clients_lock = threading.Lock()


# ---------------------------------------------------------------- helpers

def get_local_ip():
    """Return the LAN IP of this machine (what remote clients must type)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))  # UDP connect: sends no packets
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def login_client(sock, username):
    """Register username. Return False if it is already taken."""
    with clients_lock:
        if username in clients:
            return False
        clients[username] = sock
        return True


def logout_client(sock, username):
    if username is None:
        return
    with clients_lock:
        if clients.get(username) is sock:
            del clients[username]


def online_users():
    with clients_lock:
        return list(clients.keys())


# --------------------------------------------------------------- handlers

def handle_login(sock, address, username, argument):
    """Return the (possibly new) username of this connection."""
    if username is not None:
        send_message(sock, error("Already logged in"))
        return username
    if not argument:
        send_message(sock, error("Username is required"))
        return None
    if not validate_username(argument):
        send_message(sock, error("Invalid username"))
        log.warning("Invalid username %r from %s", argument, address)
        return None
    if not login_client(sock, argument):
        send_message(sock, error("Username already taken"))
        log.warning("Duplicate username %r rejected for %s", argument, address)
        return None

    send_message(sock, "LOGIN_OK")
    log.info("Login: %s from %s", argument, address)
    return argument


def handle_run(sock, username, argument):
    ok, output = execute_command(argument)
    send_message(sock, output)  # already "OK|..." or "ERROR|..."
    if ok:
        log.info("RUN %s by %s", argument.upper(), username)
    else:
        log.warning("RUN rejected/failed: %r by %s -> %s", argument, username, output)


def handle_request(sock, buffer, address, username, raw):
    """Process one request line.

    Returns (username, keep_connection_open).
    """
    try:
        command, argument = parse_message(raw)
    except ValueError:
        send_message(sock, error("Empty command"))
        return username, True

    if command == "LOGIN":
        return handle_login(sock, address, username, argument), True

    if username is None:
        send_message(sock, error("You must log in first"))
        return username, True

    if command == "USERS":
        send_message(sock, "Users|" + ",".join(online_users()))
    elif command == "LIST_FILES":
        file_transfer.handle_list_files(sock, username, log)
    elif command == "RUN":
        handle_run(sock, username, argument)
    elif command == "UPLOAD":
        file_transfer.handle_upload(sock, buffer, argument, username, log)
    elif command == "DOWNLOAD":
        file_transfer.handle_download(sock, buffer, argument, username, log)
    elif command == "LOGOUT":
        logout_client(sock, username)  # remove first, so USERS is accurate at once
        send_message(sock, "LOGOUT_OK")
        log.info("Logout: %s", username)
        return None, False
    else:
        send_message(sock, error("Unknown command: " + command))
        log.warning("Unknown command %r from %s", command, username)

    return username, True


# ------------------------------------------------------- per-client thread

def handle_client(sock, address):
    log.info("Connection from %s", address)
    buffer = bytearray()  # one persistent buffer per client (see protocol.py)
    username = None
    sock.settimeout(SOCKET_TIMEOUT)

    try:
        while True:
            raw = receive_message(sock, buffer)
            if raw is None:
                break  # client closed the connection

            try:
                username, keep_open = handle_request(
                    sock, buffer, address, username, raw
                )
            except OSError:
                raise  # network problem: handled by the outer handlers
            except Exception:
                # A bug while serving ONE request must not kill the client.
                log.exception("Error while handling %r from %s", raw, address)
                send_message(sock, error("Internal server error"))
                keep_open = True

            if not keep_open:
                break
    except socket.timeout:
        log.warning("Client %s timed out", address)
    except UnicodeDecodeError as exc:
        log.warning("Bad encoding from %s: %s", address, exc)
    except ValueError as exc:
        log.warning("Invalid message from %s: %s", address, exc)
    except OSError as exc:
        log.warning("Connection error with %s: %s", address, exc)
    finally:
        logout_client(sock, username)
        sock.close()
        log.info("Disconnected: %s (user=%s)", address, username)


# ------------------------------------------------------------------- main

def main():
    os.makedirs(SERVER_FILES_DIR, exist_ok=True)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((SERVER_HOST, PORT))
    server.listen()

    log.info("Server started. Clients connect to %s:%d", get_local_ip(), PORT)

    try:
        while True:
            sock, address = server.accept()
            threading.Thread(
                target=handle_client, args=(sock, address), daemon=True
            ).start()
    except KeyboardInterrupt:
        log.info("Server shutting down")
    finally:
        server.close()
        with clients_lock:
            for client_sock in list(clients.values()):
                client_sock.close()
        log.info("Server closed")


if __name__ == "__main__":
    main()
