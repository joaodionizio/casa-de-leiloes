"""Suppress exception payloads in server logs while retaining error categories."""

import logging


class SafeLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if record.name.startswith("uvicorn") and '"WebSocket %s"' in str(record.msg):
            record.msg = "websocket transport event"
            record.args = ()
        if record.exc_info:
            category = (
                record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
            )
            record.msg = "server error category=%s"
            record.args = (category,)
            record.exc_info = None
            record.exc_text = None
        record.stack_info = None
        return True
