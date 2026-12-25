"""Logging setup. Log metadata only: never passwords, tokens or spreadsheet contents."""

import logging
import sys


def configure_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger("sheetwise")
    root.handlers = [handler]
    root.setLevel(level)
    root.propagate = False
