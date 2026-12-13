import hashlib
import logging
import os
import shutil
import socket
import tempfile
import threading
import unittest

import file_transfer
from config import CHUNK_SIZE
from integrity import build_status
from protocol import receive_exact, receive_message, send_message


class FileTransferTests(unittest.TestCase):

    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.tmp = tempfile.mkdtemp()
        self.original_dir = file_transfer.SERVER_FILES_DIR
        file_transfer.SERVER_FILES_DIR = self.tmp
        self.log = logging.getLogger("test")

    def tearDown(self):
        file_transfer.SERVER_FILES_DIR = self.original_dir
        logging.disable(logging.NOTSET)
        shutil.rmtree(self.tmp)

    def run_upload(self, name, data, digest=None):
        digest = digest or hashlib.sha256(data).hexdigest()
        server_end, client_end = socket.socketpair()
        server_buf = bytearray()
        result = {}

        def server():
            try:
                file_transfer.handle_upload(
                    server_end, server_buf,
                    f"{name}|{len(data)}|{digest}", "tester", self.log,
                )
            except Exception as exc:
                result["error"] = exc
            finally:
                server_end.close()

        t = threading.Thread(target=server)
        t.start()

        client_buf = bytearray()
        reply = receive_message(client_end, client_buf)
        if reply == "READY":
            client_end.sendall(data)
            reply = receive_message(client_end, client_buf)

        t.join()
        client_end.close()
        self.assertNotIn("error", result, result.get("error"))
        return reply

    def run_download(self, name):
        server_end, client_end = socket.socketpair()
        server_buf = bytearray()
        result = {}

        def server():
            try:
                file_transfer.handle_download(
                    server_end, server_buf, name, "tester", self.log
                )
            except Exception as exc:
                result["error"] = exc
            finally:
                server_end.close()

        t = threading.Thread(target=server)
        t.start()

        client_buf = bytearray()
        meta = receive_message(client_end, client_buf)
        data = None
        if meta and meta.startswith("FILE_META|"):
            _, fname, size, digest = meta.split("|")
            data = receive_exact(client_end, client_buf, int(size))
            ok = hashlib.sha256(data).hexdigest() == digest
            send_message(client_end, build_status(fname, ok))

        t.join()
        client_end.close()
        self.assertNotIn("error", result, result.get("error"))
        return meta, data

    # ---------- الرفع

    def test_upload_small_file(self):
        reply = self.run_upload("hello.txt", b"hello world")
        self.assertEqual(reply, "FILE_OK|hello.txt")
        with open(os.path.join(self.tmp, "hello.txt"), "rb") as f:
            self.assertEqual(f.read(), b"hello world")

    def test_upload_big_file(self):
        data = os.urandom(CHUNK_SIZE * 3 + 10)
        reply = self.run_upload("big.bin", data)
        self.assertEqual(reply, "FILE_OK|big.bin")
        with open(os.path.join(self.tmp, "big.bin"), "rb") as f:
            self.assertEqual(f.read(), data)

    def test_upload_hash_mismatch(self):
        reply = self.run_upload("bad.txt", b"hello", digest="0" * 64)
        self.assertEqual(reply, "FILE_ERROR|bad.txt")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "bad.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "bad.txt.part")))

    def test_upload_existing_file_rejected(self):
        with open(os.path.join(self.tmp, "same.txt"), "wb") as f:
            f.write(b"old")
        reply = self.run_upload("same.txt", b"new")
        self.assertEqual(reply, "ERROR|FILE_EXISTS")
        with open(os.path.join(self.tmp, "same.txt"), "rb") as f:
            self.assertEqual(f.read(), b"old")

    def test_upload_unsafe_name(self):
        reply = self.run_upload("../evil.txt", b"x")
        self.assertEqual(reply, "ERROR|INVALID_NAME")

    # ---------- التنزيل

    def test_download_small_file(self):
        with open(os.path.join(self.tmp, "hello.txt"), "wb") as f:
            f.write(b"hello world")
        meta, data = self.run_download("hello.txt")
        parts = meta.split("|")
        self.assertEqual(parts[:2], ["FILE_META", "hello.txt"])
        self.assertEqual(parts[3], hashlib.sha256(b"hello world").hexdigest())
        self.assertEqual(data, b"hello world")

    def test_download_missing_file(self):
        meta, data = self.run_download("nope.txt")
        self.assertEqual(meta, "ERROR|FILE_NOT_FOUND")
        self.assertIsNone(data)

    def test_download_unsafe_name(self):
        meta, _ = self.run_download("../secret.txt")
        self.assertEqual(meta, "ERROR|INVALID_NAME")

    # ---------- عرض الملفات

    def test_list_files(self):
        with open(os.path.join(self.tmp, "a.txt"), "wb") as f:
            f.write(b"abc")
        with open(os.path.join(self.tmp, "b.bin"), "wb") as f:
            f.write(b"12345")
        self.assertEqual(file_transfer.build_file_list(), "FILES|a.txt|3|b.bin|5")


if __name__ == "__main__":
    unittest.main()