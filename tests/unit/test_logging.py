"""Pruebas del logging no bloqueante."""

from __future__ import annotations

import logging
import tempfile
import threading
import time
import unittest
from pathlib import Path

from app.core.logging import AsyncLogHandler, _build_target


class BlockingHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        self.started.set()
        self.release.wait(timeout=3.0)
        self.count += 1


class AsyncLoggingTests(unittest.TestCase):
    def test_emit_never_blocks_on_stuck_destination(self) -> None:
        target = BlockingHandler()
        handler = AsyncLogHandler(target, max_queue=50)
        logger = logging.getLogger("test.async.blocking")
        logger.handlers = [handler]
        logger.setLevel(logging.INFO)
        logger.propagate = False

        try:
            logger.info("primero")
            self.assertTrue(target.started.wait(timeout=1.0))

            started = time.perf_counter()
            for index in range(2000):
                logger.info("evento %s", index)
            elapsed = time.perf_counter() - started
            self.assertLess(elapsed, 1.5)
        finally:
            target.release.set()
            handler.close()
            logger.handlers = []

    def test_file_target_receives_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "logs" / "docket.log"
            target = _build_target(path)
            handler = AsyncLogHandler(target)
            logger = logging.getLogger("test.async.file")
            logger.handlers = [handler]
            logger.setLevel(logging.INFO)
            logger.propagate = False
            try:
                logger.info("hola %s", "mundo")
                deadline = time.monotonic() + 2.0
                content = ""
                while time.monotonic() < deadline:
                    if path.exists():
                        content = path.read_text(encoding="utf-8")
                        if "hola mundo" in content:
                            break
                    time.sleep(0.02)
                self.assertIn("hola mundo", content)
            finally:
                handler.close()
                logger.handlers = []


if __name__ == "__main__":
    unittest.main()
