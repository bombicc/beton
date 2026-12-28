"""Links typed by the user."""

import re

ADDRESS = re.compile(r"[\w.-]+(:\d+)?([/?#]|$)")


def complete_link(link: str) -> str:
    """Turn "www.example.com" into a full address."""
    link = link.strip()
    return f"https://{link}" if ADDRESS.match(link) else link


def is_web_link(link: str) -> bool:
    """Only these may be opened. Others, such as "javascript:", could run code."""
    return link.lower().startswith(("https://", "http://"))
