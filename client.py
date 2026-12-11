
import socket

HOST = "127.0.0.1"
PORT = 5000

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((HOST, PORT))

def send_message(message):
    client.sendall((message + "\n").encode("utf-8"))

def receive_message():
    data = b""

    while b"\n" not in data:
        chunk = client.recv(1024)

        if not chunk:
            return None

        data += chunk

    message, remaining = data.split(b"\n", 1)

    return message.decode("utf-8")

try:
    username = input("Enter your username: ")

    send_message(f"LOGIN {username}")

    response = receive_message()

    if response == "LOGIN_OK":
        print("Login successful.")
    else:
        print(response)
        exit()

    while True:
        print("\n=== MENU ===")
        print("1. USERS")
        print("2. LOGOUT")

        choice = input("Choose: ")

        if choice == "1":
            send_message("USERS")
            response = receive_message()

            if response is None:
                print("Server disconnected.")
                break

            print("\nOnline Users:")

            if response.startswith("Users|"):
                users = response.split("|", 1)[1]

                if users:
                    for user in users.split(","):
                        print(user)
                else:
                    print("No users online.")

            else:
                print(response)

        elif choice == "2":
            send_message("LOGOUT")
            response = receive_message()

            print(response)
            break

        else:
            print("Invalid choice.")

finally:
    client.close()
