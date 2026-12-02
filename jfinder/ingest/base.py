from __future__ import annotations

import html
import re

_TAG = re.compile(r"<[^>]+>")


def strip_html(s: str) -> str:
    # Greenhouse double-encodes its HTML, so unescape before stripping tags.
    return re.sub(r"\s+", " ", _TAG.sub(" ", html.unescape(s or ""))).strip()
