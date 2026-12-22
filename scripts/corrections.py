"""Validate append-only correction events without promoting evidence."""
import re
from datetime import date

def validate_correction(event, records):
    fields = {"id", "target", "reason", "source", "locator", "date", "status"}
    if not isinstance(event, dict) or set(event) != fields:
        raise ValueError("invalid correction fields")
    if any(not isinstance(v, str) or not v.strip() for v in event.values()):
        raise ValueError("empty correction field")
    if not re.fullmatch(r"COR-[0-9]{4,}", event["id"]):
        raise ValueError("invalid correction ID")
    if event["target"] not in records:
        raise ValueError("unknown target")
    from urllib.parse import urlsplit
    u = urlsplit(event["source"])
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("invalid source")
    date.fromisoformat(event["date"])
    if event["status"] != "provisional":
        raise ValueError("review required")
