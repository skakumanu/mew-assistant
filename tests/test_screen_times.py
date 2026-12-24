"""
The screens must read a stored time as UTC.

The server sends ``start_utc`` without a zone, and a browser reads a
zoneless time as its own local time. West of UTC that opened a 3pm session
for editing as 11pm. ``mew.js`` reads every stored time through ``utcDate``.
"""

import re
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "app" / "static" / "mew" / "mew.js"


def test_stored_times_are_never_read_as_local_time():
    source = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"new Date\([^)]*start_utc", source)
    assert "utcDate(session.start_utc)" in source


def test_utc_date_marks_only_zoneless_times():
    source = SCRIPT.read_text(encoding="utf-8")
    pattern = re.search(r"test\(text\) \? text : text \+ 'Z'", source)
    assert pattern is not None
