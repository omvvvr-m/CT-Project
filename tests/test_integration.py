import hashlib
import logging
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import client
import commands
import file_transfer
import server
from protocol import build_message, receive_message, send_message


class ServerClientIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp_server_files = tempfile.mkdtemp()
        self.tmp_client_src = tempfile.mkdtemp()
        self.tmp_downloads = tempfile.mkdtemp()

        # Keep .gitkeep present to verify it is excluded from file listings.
        with open(os.path.join(self.tmp_server_files, ".gitkeep"), "wb"):
            pass

        self.orig_ft_dir = file_transfer.SERVER_FILES_DIR
        self.orig_srv_dir = server.SERVER_FILES_DIR
        self.orig_cmd_default = commands.list_server_files.__defaults__
        self.orig_log_handlers = list(server.log.handlers)

        self.tmp_log_file = os.path.join(self.tmp_downloads, "test_server.log")
        for h in self.orig_log_handlers:
            server.log.removeHandler(h)
        self.test_log_handler = logging.FileHandler(self.tmp_log_file, encoding="utf-8")
        server.log.addHandler(self.test_log_handler)

        file_transfer.SERVER_FILES_DIR = self.tmp_server_files
        server.SERVER_FILES_DIR = self.tmp_server_files
        commands.list_server_files.__defaults__ = (self.tmp_server_files,)

        with server.clients_lock:
            server.clients.clear()

        self.srv_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv_sock.bind(("127.0.0.1", 0))
        self.srv_sock.listen()
        self.port = self.srv_sock.getsockname()[1]

        self.stop_event = threading.Event()
        self.client_threads = []

        def accept_loop():
            while not self.stop_event.is_set():
                try:
                    self.srv_sock.settimeout(0.1)
                    sock, addr = self.srv_sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                t = threading.Thread(
                    target=server.handle_client, args=(sock, addr), daemon=True
                )
                t.start()
                self.client_threads.append(t)

        self.accept_thread = threading.Thread(target=accept_loop, daemon=True)
        self.accept_thread.start()

    def tearDown(self):
        self.stop_event.set()
        self.srv_sock.close()
        with server.clients_lock:
            for csock in list(server.clients.values()):
                try:
                    csock.close()
                except OSError:
                    pass
            server.clients.clear()
        self.accept_thread.join(timeout=2)
        for t in self.client_threads:
            t.join(timeout=2)

        file_transfer.SERVER_FILES_DIR = self.orig_ft_dir
        server.SERVER_FILES_DIR = self.orig_srv_dir
        commands.list_server_files.__defaults__ = self.orig_cmd_default

        server.log.removeHandler(self.test_log_handler)
        self.test_log_handler.close()
        for h in self.orig_log_handlers:
            server.log.addHandler(h)

        shutil.rmtree(self.tmp_server_files)
        shutil.rmtree(self.tmp_client_src)
        shutil.rmtree(self.tmp_downloads)

    def connect_client(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect(("127.0.0.1", self.port))
        return sock, bytearray()

    def test_multi_client_flow_and_file_integrity(self):
        # Connect 3 clients simultaneously.
        s1, b1 = self.connect_client()
        s2, b2 = self.connect_client()
        s3, b3 = self.connect_client()
        try:
            # Reject command before login.
            send_message(s1, "USERS")
            self.assertEqual(receive_message(s1, b1), "ERROR|You must log in first")

            # Log in 3 users.
            for sock, buf, name in [(s1, b1, "alice"), (s2, b2, "bob"), (s3, b3, "charlie")]:
                send_message(sock, build_message("LOGIN", name))
                self.assertEqual(receive_message(sock, buf), "LOGIN_OK")

            # Duplicate username rejected on a 4th connection.
            s_dup, b_dup = self.connect_client()
            try:
                send_message(s_dup, build_message("LOGIN", "alice"))
                self.assertEqual(
                    receive_message(s_dup, b_dup), "ERROR|Username already taken"
                )
            finally:
                s_dup.close()

            # Check USERS reflects all 3 simultaneous clients.
            send_message(s1, "USERS")
            users_resp = receive_message(s1, b1)
            self.assertEqual(users_resp, "Users|alice,bob,charlie")

            # Empty LIST_FILES excludes .gitkeep.
            send_message(s2, "LIST_FILES")
            self.assertEqual(receive_message(s2, b2), "FILES|")

            # Client 1 uploads a multi-chunk file.
            payload = os.urandom(10000)
            src_path = os.path.join(self.tmp_client_src, "demo.bin")
            with open(src_path, "wb") as f:
                f.write(payload)

            self.assertTrue(client.upload_file(s1, b1, src_path))

            # Client 2 sees the uploaded file in LIST_FILES with exact size.
            send_message(s2, "LIST_FILES")
            self.assertEqual(receive_message(s2, b2), f"FILES|demo.bin|{len(payload)}")

            # Client 3 downloads the file and verifies SHA-256.
            self.assertTrue(
                client.download_file(s3, b3, "demo.bin", downloads_dir=self.tmp_downloads)
            )
            downloaded_path = os.path.join(self.tmp_downloads, "demo.bin")
            self.assertTrue(os.path.isfile(downloaded_path))
            with open(downloaded_path, "rb") as f:
                downloaded_bytes = f.read()
            self.assertEqual(downloaded_bytes, payload)
            self.assertEqual(
                hashlib.sha256(payload).hexdigest(),
                hashlib.sha256(downloaded_bytes).hexdigest(),
            )

            # Missing file download returns error cleanly.
            self.assertTrue(
                client.download_file(s3, b3, "missing.txt", downloads_dir=self.tmp_downloads)
            )
            self.assertFalse(os.path.exists(os.path.join(self.tmp_downloads, "missing.txt")))

            # Approved RUN commands succeed; unsafe command is rejected.
            for cmd in ("TIME", "HOSTNAME", "SERVER_INFO", "LIST_FILES"):
                send_message(s2, build_message("RUN", cmd))
                resp = receive_message(s2, b2)
                self.assertTrue(resp.startswith("OK|"), f"Unexpected RUN {cmd} resp: {resp}")

            send_message(s2, "RUN WHOAMI")
            self.assertEqual(
                receive_message(s2, b2), "ERROR|Unsupported command: WHOAMI"
            )

            # Clean LOGOUT removes bob from online users.
            send_message(s2, "LOGOUT")
            self.assertEqual(receive_message(s2, b2), "LOGOUT_OK")

            send_message(s1, "USERS")
            self.assertEqual(receive_message(s1, b1), "Users|alice,charlie")

            self.test_log_handler.flush()
            with open(self.tmp_log_file, "r", encoding="utf-8") as log_f:
                log_text = log_f.read()
            self.assertIn("Login: alice", log_text)
            self.assertIn("Duplicate username 'alice' rejected", log_text)
            self.assertIn("UPLOAD ok: demo.bin", log_text)
            self.assertIn("DOWNLOAD ok: demo.bin", log_text)
            self.assertIn("RUN TIME by bob", log_text)
            self.assertIn("Unsupported command: WHOAMI", log_text)
            self.assertIn("Logout: bob", log_text)
        finally:
            for sock in (s1, s2, s3):
                sock.close()


if __name__ == "__main__":
    unittest.main()
