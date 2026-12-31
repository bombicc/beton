"""Links typed by the user."""

import re

ADDRESS = re.compile(r"(localhost|[\w-]+(\.[\w-]+)+)(:\d+)?([/?#]|$)")

# The same for a text field, which says so when something else is typed
LINK_PATTERN = (
    r"\s*([Hh]ttps?:\/\/\S+|"
    r"(localhost|[\p{L}\p{N}_\-]+(\.[\p{L}\p{N}_\-]+)+)(:\d+)?([\/?#].*)?)\s*"
)


def complete_link(link: str) -> str:
    """Turn "www.example.com" into a full address."""
    link = link.strip()
    return f"https://{link}" if ADDRESS.match(link) else link


def is_web_link(link: str) -> bool:
    """Only these may be opened. Others, such as "javascript:", could run code."""
    return link.lower().startswith(("https://", "http://"))
