"""Structured JSON logging with structlog.

Every log line is one JSON object on stdout. Context bound with
`structlog.contextvars.bind_contextvars(...)` (e.g. `request_id`) is added to every line
logged while handling that request.

Never log secrets, phone numbers, transcripts or request bodies (see CLAUDE.md).
"""

import logging

import structlog


def configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )
