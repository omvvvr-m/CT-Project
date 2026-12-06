import socket
HOST="127.0.0.1"
PORT=5000

client=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
client.connect((HOST,PORT))
username= input("Enter your username: ")
client.send(f"LOGIN {username}".encode())
response = client.recv(1024).decode()

if response == "LOGIN_OK":
    print("Login successful.")
else:
    print("Username already taken.")
    client.close()
    exit()
while True:
    print("\n=== MENU ===")
    print("1. USERS")
    print("2. LOGOUT")

    choice = input("Choose: ")

    if choice == "1":
        client.send("USERS".encode())
        response = client.recv(1024).decode()

        print("\nOnline Users:")
        for user in response.split(","):
            print(user)
    elif choice == "2":
        client.send("LOGOUT".encode())
        response = client.recv(1024).decode()

        print(response)
        break

    else:
        print("Invalid choice.")

client.close()
