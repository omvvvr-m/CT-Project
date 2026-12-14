import datetime
import os
import platform
import socket

from config import SERVER_FILES_DIR
from protocol import error


def get_time():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_hostname():
    return socket.gethostname()


def get_server_info():
    return f"OS: {platform.system()} {platform.release()} | Python: {platform.python_version()}"


def list_server_files(files_dir=SERVER_FILES_DIR):
    if not os.path.exists(files_dir):
        return "No server_files directory found."
    files = [
        name
        for name in sorted(os.listdir(files_dir))
        if name != ".gitkeep"
        and not name.endswith(".part")
        and os.path.isfile(os.path.join(files_dir, name))
    ]
    return ", ".join(files) if files else "No files available on server."


ALLOWED_COMMANDS = {
    "TIME": get_time,
    "HOSTNAME": get_hostname,
    "SERVER_INFO": get_server_info,
    "LIST_FILES": list_server_files,
}


def execute_command(command_name: str):
    if not command_name or not isinstance(command_name, str):
        return False, error("Empty or invalid command.")

    cmd = command_name.strip().upper()
    if cmd not in ALLOWED_COMMANDS:
        return False, error(f"Unsupported command: {command_name.strip()}")

    try:
        output = str(ALLOWED_COMMANDS[cmd]()).replace("\r", " ").replace("\n", " ")
        return True, f"OK|{output}"
    except Exception as e:
        return False, error(f"Command execution failed: {e}")