"""
app/core/logging.py
-------------------
Structured logger factory.  Reads LOG_LEVEL from settings; produces JSON-style
output so logs are machine-parseable for later analysis.
"""

import logging
import sys


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger configured for the application.

    Args:
        name: Typically ``__name__`` of the calling module.

    Returns:
        A ``logging.Logger`` instance with a stream handler attached.
    """
    # Avoid adding duplicate handlers when module is reloaded in tests.
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    # Import here to avoid circular initialisation if config imports logging.
    from app.core.config import get_settings

    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logger.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)

    fmt = logging.Formatter(
        fmt='{"time": "%(asctime)s", "level": "%(levelname)s", "module": "%(name)s", "msg": %(message)s}',
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    handler.setFormatter(fmt)
    logger.addHandler(handler)
    logger.propagate = False
    return logger
