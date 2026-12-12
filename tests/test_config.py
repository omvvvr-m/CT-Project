import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import config


class ConfigTests(unittest.TestCase):
    def test_port(self):
        self.assertEqual(config.PORT, 5000)

    def test_encoding(self):
        self.assertEqual(config.ENCODING, "utf-8")

    def test_base_dir_is_project_root(self):
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertEqual(config.BASE_DIR, project_root)

    def test_server_files_dir(self):
        expected = os.path.join(config.BASE_DIR, "server_files")
        self.assertEqual(config.SERVER_FILES_DIR, expected)
        self.assertTrue(os.path.isdir(config.SERVER_FILES_DIR))

    def test_downloads_dir(self):
        expected = os.path.join(config.BASE_DIR, "downloads")
        self.assertEqual(config.DOWNLOADS_DIR, expected)
        self.assertTrue(os.path.isdir(config.DOWNLOADS_DIR))

    def test_log_file(self):
        expected = os.path.join(config.BASE_DIR, "server.log")
        self.assertEqual(config.LOG_FILE, expected)


if __name__ == "__main__":
    unittest.main()
