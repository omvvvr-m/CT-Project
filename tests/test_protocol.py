import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config import MAX_MESSAGE_SIZE
from protocol import (
    build_message,
    error,
    parse_message,
    parse_response,
    receive_exact,
    receive_message,
    send_message,
    validate_username,
)


class FakeSocket:
    """Small fake socket that returns predefined chunks."""

    def __init__(self, chunks=None):
        self.chunks = list(chunks or [])
        self.sent = []

    def recv(self, size):
        if not self.chunks:
            return b""
        return self.chunks.pop(0)

    def sendall(self, data):
        self.sent.append(data)


class ProtocolTests(unittest.TestCase):
    def test_build_login(self):
        self.assertEqual(build_message("LOGIN", "alice"), "LOGIN alice")

    def test_build_without_argument(self):
        self.assertEqual(build_message("USERS"), "USERS")

    def test_parse_login(self):
        self.assertEqual(parse_message("LOGIN alice"), ("LOGIN", "alice"))

    def test_parse_run(self):
        self.assertEqual(parse_message("RUN TIME"), ("RUN", "TIME"))

    def test_parse_response_login_ok(self):
        self.assertEqual(parse_response("LOGIN_OK"), ("LOGIN_OK", ""))

    def test_parse_error_response(self):
        self.assertEqual(
            parse_response("ERROR|Unknown command"),
            ("ERROR", "Unknown command"),
        )

    def test_error(self):
        self.assertEqual(error("Invalid request"), "ERROR|Invalid request")

    def test_validate_username_accepts_ordinary_names(self):
        for username in ["alice", "Ahmed", "user123"]:
            self.assertTrue(validate_username(username))

    def test_validate_username_rejects_invalid_names(self):
        invalid_names = [
            "",
            "   ",
            "a|b",
            "a,b",
            "line\nbreak",
            "tab\tname",
            "a" * 33,
        ]
        for username in invalid_names:
            self.assertFalse(validate_username(username))

    def test_send_message_adds_one_newline(self):
        sock = FakeSocket()
        send_message(sock, "LOGIN alice")
        self.assertEqual(sock.sent, [b"LOGIN alice\n"])

    def test_send_message_rejects_embedded_newline(self):
        with self.assertRaises(ValueError):
            send_message(FakeSocket(), "LOGIN alice\nUSERS")

    def test_receive_complete_message(self):
        buffer = bytearray(b"LOGIN alice\n")
        self.assertEqual(receive_message(FakeSocket(), buffer), "LOGIN alice")
        self.assertEqual(buffer, b"")

    def test_receive_partial_message(self):
        buffer = bytearray()
        sock = FakeSocket([b"LOG", b"IN alice\n"])
        self.assertEqual(receive_message(sock, buffer), "LOGIN alice")
        self.assertEqual(buffer, b"")

    def test_receive_two_messages_in_one_buffer(self):
        buffer = bytearray(b"LOGIN alice\nUSERS\n")
        sock = FakeSocket()

        self.assertEqual(receive_message(sock, buffer), "LOGIN alice")
        self.assertEqual(receive_message(sock, buffer), "USERS")
        self.assertEqual(buffer, b"")

    def test_receive_preserves_bytes_after_newline(self):
        buffer = bytearray(b"LOGIN alice\nUSERS\n")
        receive_message(FakeSocket(), buffer)
        self.assertEqual(buffer, b"USERS\n")

    def test_receive_rejects_oversized_message(self):
        buffer = bytearray(b"A" * (MAX_MESSAGE_SIZE + 1))
        with self.assertRaises(ValueError):
            receive_message(FakeSocket(), buffer)

    def test_receive_returns_none_on_disconnect(self):
        buffer = bytearray(b"LOG")
        self.assertIsNone(receive_message(FakeSocket(), buffer))

    def test_receive_exact_uses_existing_buffer(self):
        buffer = bytearray(b"ABCDEF")
        self.assertEqual(receive_exact(FakeSocket(), buffer, 4), b"ABCD")
        self.assertEqual(buffer, b"EF")

    def test_receive_exact_reads_additional_bytes(self):
        buffer = bytearray(b"AB")
        sock = FakeSocket([b"CDE", b"FGH"])
        self.assertEqual(receive_exact(sock, buffer, 5), b"ABCDE")
        self.assertEqual(buffer, b"")

    def test_receive_exact_preserves_extra_bytes(self):
        buffer = bytearray(b"ABCDEF")
        receive_exact(FakeSocket(), buffer, 2)
        self.assertEqual(buffer, b"CDEF")

    def test_receive_exact_zero_size(self):
        buffer = bytearray(b"ABC")
        self.assertEqual(receive_exact(FakeSocket(), buffer, 0), b"")
        self.assertEqual(buffer, b"ABC")

    def test_receive_exact_rejects_negative_size(self):
        with self.assertRaises(ValueError):
            receive_exact(FakeSocket(), bytearray(), -1)

    def test_receive_exact_premature_disconnect(self):
        buffer = bytearray(b"AB")
        sock = FakeSocket([b"CD"])
        with self.assertRaises(ConnectionError):
            receive_exact(sock, buffer, 5)


if __name__ == "__main__":
    unittest.main()
