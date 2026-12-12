"""Reusable helpers for the project's newline-delimited TCP protocol."""

from config import ENCODING, MAX_MESSAGE_SIZE, RECV_SIZE


def send_message(sock, message):
    """Send one UTF-8 control message followed by exactly one newline."""
    if not isinstance(message, str):
        raise TypeError("message must be a string")
    if "\n" in message or "\r" in message:
        raise ValueError("message must not contain newline characters")

    sock.sendall((message + "\n").encode(ENCODING))


def receive_message(sock, buffer):
    """Return one complete newline-delimited message, or None on disconnect.

    ``buffer`` must be a persistent bytearray owned by the caller. Bytes after
    the newline are kept in the buffer for the next call, which is important
    when multiple messages arrive in one TCP packet or a binary payload follows
    a control message.
    """
    if not isinstance(buffer, bytearray):
        raise TypeError("buffer must be a bytearray")

    while True:
        newline_index = buffer.find(b"\n")

        if newline_index != -1:
            if newline_index > MAX_MESSAGE_SIZE:
                raise ValueError("message exceeds MAX_MESSAGE_SIZE")
            message = bytes(buffer[:newline_index])
            del buffer[:newline_index + 1]
            return message.decode(ENCODING)

        if len(buffer) > MAX_MESSAGE_SIZE:
            raise ValueError("message exceeds MAX_MESSAGE_SIZE")

        data = sock.recv(RECV_SIZE)
        if not data:
            return None
        buffer.extend(data)


def receive_exact(sock, buffer, size):
    """Read exactly ``size`` raw bytes, using and preserving ``buffer``."""
    if not isinstance(buffer, bytearray):
        raise TypeError("buffer must be a bytearray")
    if size < 0:
        raise ValueError("size must not be negative")
    if size == 0:
        return b""

    while len(buffer) < size:
        data = sock.recv(RECV_SIZE)
        if not data:
            raise ConnectionError(
                "connection closed before all requested bytes were received"
            )
        buffer.extend(data)

    data = bytes(buffer[:size])
    del buffer[:size]
    return data


def build_message(command, argument=""):
    """Build a space-separated request such as ``LOGIN alice``."""
    if not isinstance(command, str):
        raise TypeError("command must be a string")
    if not isinstance(argument, str):
        raise TypeError("argument must be a string")

    command = command.strip()
    if not command or any(character.isspace() for character in command):
        raise ValueError("command must be a single non-empty word")

    if argument == "":
        return command
    return command + " " + argument


def parse_message(message):
    """Split a request into ``(command, argument)`` at the first space."""
    if not isinstance(message, str):
        raise TypeError("message must be a string")

    message = message.strip()
    if not message:
        raise ValueError("command must not be empty")

    command, separator, argument = message.partition(" ")
    if not command:
        raise ValueError("command must not be empty")

    return command.upper(), argument.strip()


def parse_response(response):
    """Split a response into ``(type, data)`` at the first pipe."""
    if not isinstance(response, str):
        raise TypeError("response must be a string")

    response_type, separator, response_data = response.partition("|")
    if not separator:
        return response_type, ""
    return response_type, response_data


def error(message):
    """Return an error response in the project's existing format."""
    return "ERROR|" + str(message)


def validate_username(username):
    """Return True when ``username`` is safe for the text protocol."""
    if not isinstance(username, str):
        return False

    if not username.strip():
        return False
    if len(username) > 32:
        return False
    if "|" in username or "," in username:
        return False

    # Reject ASCII control characters, including newlines and tabs.
    for character in username:
        if ord(character) < 32 or ord(character) == 127:
            return False

    return True
