"""Structured JSON logs and a redaction helper so secrets never reach the logs."""
import json
import logging
import re


def redact(text: str) -> str:
    """Mask API keys, bearer tokens and e-mail addresses in a piece of text."""
    text = re.sub(r"sk-[A-Za-z0-9]{10,}", "[KEY]", text)  # OpenAI-style keys
    text = re.sub(r"demo-key-\d+", "[KEY]", text)  # the demo keys of this project
    text = re.sub(r"Bearer\s+[A-Za-z0-9._-]+", "Bearer [TOKEN]", text)  # authorization headers
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[EMAIL]", text)  # e-mail addresses
    return text


class JsonFormatter(logging.Formatter):
    """Write each log record as one JSON line (easy for cloud log tools to search)."""

    def format(self, record: logging.LogRecord) -> str:
        data = {"level": record.levelname, "logger": record.name, "msg": redact(record.getMessage())}  # core fields
        rid = getattr(record, "request_id", None)  # optional correlation id
        if rid:
            data["request_id"] = rid
        return json.dumps(data)


def setup_logging() -> None:
    """Install the JSON handler once on the 'api' logger."""
    log = logging.getLogger("api")  # our application logger
    if log.handlers:  # already configured (tests call create_app many times)
        return
    handler = logging.StreamHandler()  # print to the console (containers collect stdout)
    handler.setFormatter(JsonFormatter())  # use the JSON format
    log.addHandler(handler)  # attach it
    log.setLevel(logging.INFO)  # info and above
    log.propagate = False  # do not print twice
