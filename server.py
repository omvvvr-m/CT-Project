import socket
import threading

HOST = "0.0.0.0"
PORT = 5000
MAX_MESSAGE_SIZE = 4096

clients = {}
clients_lock = threading.Lock()
client_buffers = {}
client_buffers_lock = threading.Lock()
active_clients = set()
active_clients_lock = threading.Lock()
active_threads = set()
active_threads_lock = threading.Lock()

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen()
print(f"Server is listening on {HOST}:{PORT}")

def login_client(client, username):
    with clients_lock:
        if username in clients:
            return False
        else:
            clients[username] = client
            return True

def receive_message(client):
    with client_buffers_lock:
        if client not in client_buffers:
            client_buffers[client] = b""
    while True:
        with client_buffers_lock:
            buffer = client_buffers[client]
            if b"\n" in buffer:
                message, remaining = buffer.split(b"\n", 1)
                if len(message) > MAX_MESSAGE_SIZE:
                    raise ValueError("Message too large")
                client_buffers[client] = remaining
                return message.decode("utf-8")
            if len(buffer) > MAX_MESSAGE_SIZE:
                raise ValueError("Message too large")
        data = client.recv(1024)
        if not data:
            return None
        with client_buffers_lock:
            client_buffers[client] += data

def send_message(client, message):
    client.sendall((message + "\n").encode())
    

def handle_client(client, address):
    print(f"Handling client: {address}")
    username = None
    client.settimeout(240)

    try:
        while True:
            message = receive_message(client)
            if message is None:
                print(f"Client {address} disconnected.")
                break
            if not message.strip():
                send_message(client, "ERROR|Empty command")
                continue
            if message == "LOGIN":
                send_message(client, "ERROR|Username is required")
                continue
            if message.startswith("LOGIN "):
                if username is not None:
                    send_message(client, "Already logged in.")
                    continue
                username_from_request = message.split(" ", 1)[1].strip()
                if not username_from_request:
                    send_message(client, "ERROR|Username cannot be empty")
                    continue
                if login_client(client, username_from_request):
                    username = username_from_request
                    send_message(client, "LOGIN_OK")
                    print(f"User {username_from_request} logged in from {address}.")
                    continue
                else:
                    send_message(client, "Username already taken.")
                    print(f"Username {username_from_request} already taken for client {address}.")
                    break
            elif username is None:
                send_message(client, "ERROR|You must log in first.")
                continue
            elif message == "USERS":
                with clients_lock:
                    online_users = list(clients.keys())
                send_message(client, "Users|" + ",".join(online_users))
                
            elif message == "LOGOUT":
                with clients_lock:
                    if clients.get(username) is client:
                        del clients[username]
                send_message(client, "LOGOUT_OK")
                print(f"User {username} logged out from {address}.")
                username = None
                break
            else:
                send_message(client, "ERROR|Unknown command")
    except socket.timeout:
       print(f"Client {address} timed out.")
    except UnicodeDecodeError as error:
        print(f"Invalid text encoding from client {address}: {error}")
    except ValueError as error:
        print(f"Invalid message from client {address}: {error}")
    except(ConnectionResetError, BrokenPipeError, OSError) as error:
        print(f"Connection error with client {address}: {error}")
    finally:
        if username is not None:
            with clients_lock:
                if clients.get(username) is client:
                    del clients[username]
        with client_buffers_lock:
            client_buffers.pop(client, None)
        with active_clients_lock:
            active_clients.discard(client)
        client.close()
        with active_threads_lock:
            active_threads.discard(threading.current_thread())
        print(f"Connection with client {address} closed.")
     
try:
    while True:
        client, address = server.accept()
        print(f"New connection from {address}")
        with active_clients_lock:
            active_clients.add(client)
        client_thread = threading.Thread(target=handle_client, args=(client, address))
        with active_threads_lock:
            active_threads.add(client_thread)
        client_thread.start()
except KeyboardInterrupt:
    print("\nServer shutting down.")
finally:
    server.close()
    with active_threads_lock:
        threads_to_join = list(active_threads)
    with active_clients_lock:
        connected_clients= list(  active_clients)
    for client in connected_clients:
        client.close()
    for thread in threads_to_join:
        thread.join()
    
    print("Server closed.")


