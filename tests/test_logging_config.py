import logging
import os
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from logging_config import setup_logging


class LoggingConfigTests(unittest.TestCase):
    def _remove_handlers(self, logger):
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)

    def _logger_name(self):
        return "test_server_" + uuid.uuid4().hex

    def test_logger_is_returned(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = setup_logging(
                name=self._logger_name(),
                log_file=os.path.join(temp_dir, "test.log"),
            )
            try:
                self.assertIsInstance(logger, logging.Logger)
            finally:
                self._remove_handlers(logger)

    def test_file_logging(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = os.path.join(temp_dir, "test.log")
            logger = setup_logging(name=self._logger_name(), log_file=log_path)
            try:
                logger.info("file logging works")
                for handler in logger.handlers:
                    handler.flush()

                with open(log_path, "r", encoding="utf-8") as log_file:
                    contents = log_file.read()

                self.assertIn("INFO", contents)
                self.assertIn("file logging works", contents)
                self.assertIn(" | INFO | ", contents)
            finally:
                self._remove_handlers(logger)

    def test_console_handler_exists(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = setup_logging(
                name=self._logger_name(),
                log_file=os.path.join(temp_dir, "test.log"),
            )
            try:
                self.assertTrue(
                    any(type(handler) is logging.StreamHandler for handler in logger.handlers)
                )
                self.assertTrue(
                    any(isinstance(handler, logging.FileHandler) for handler in logger.handlers)
                )
            finally:
                self._remove_handlers(logger)

    def test_repeated_setup_does_not_duplicate_handlers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            name = self._logger_name()
            log_path = os.path.join(temp_dir, "test.log")

            first_logger = setup_logging(name=name, log_file=log_path)
            try:
                handler_count = len(first_logger.handlers)
                second_logger = setup_logging(name=name, log_file=log_path)

                self.assertIs(first_logger, second_logger)
                self.assertEqual(len(second_logger.handlers), handler_count)
                self.assertEqual(handler_count, 2)
            finally:
                self._remove_handlers(first_logger)


if __name__ == "__main__":
    unittest.main()
