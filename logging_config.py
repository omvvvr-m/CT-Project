"""Shared logging setup for the TCP server application."""

import logging

from config import ENCODING, LOG_FILE, LOG_FORMAT, LOG_LEVEL


def setup_logging(name="server", log_file=None, level=None):
    """Return a logger that writes to both the console and a UTF-8 log file.

    Calling this function again with the same logger name returns the existing
    logger instead of adding duplicate handlers.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(LOG_LEVEL if level is None else level)

    formatter = logging.Formatter(LOG_FORMAT)

    file_handler = logging.FileHandler(
        LOG_FILE if log_file is None else log_file,
        mode="a",
        encoding=ENCODING,
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False

    return logger
