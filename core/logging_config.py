import logging
from logging.handlers import RotatingFileHandler
import sys
import threading

from core.paths import APP_DATA


LOG_FILE = APP_DATA / "logs" / "hover.log"
MAX_LOG_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 3


def _log_uncaught_exception(exception_type, exception, traceback):
    if issubclass(exception_type, KeyboardInterrupt):
        sys.__excepthook__(exception_type, exception, traceback)
        return

    logging.getLogger("Hover").critical(
        "Uncaught exception",
        exc_info=(exception_type, exception, traceback),
    )


def _log_uncaught_thread_exception(args):
    logging.getLogger("Hover").critical(
        "Uncaught exception in thread %s",
        args.thread.name if args.thread else "unknown",
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )


def configure_logging():
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    if not any(
        getattr(handler, "_hover_file_handler", False)
        for handler in root_logger.handlers
    ):
        handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=MAX_LOG_BYTES,
            backupCount=BACKUP_COUNT,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s: %(message)s"
            )
        )
        handler._hover_file_handler = True
        root_logger.addHandler(handler)

    logging.captureWarnings(True)
    sys.excepthook = _log_uncaught_exception
    threading.excepthook = _log_uncaught_thread_exception

    return LOG_FILE
