"""Links typed by the user."""

from urllib.parse import urlsplit


def complete_link(link: str) -> str:
    """Turn "www.example.com" into a full address."""
    link = link.strip()
    return f"https://{link}" if link and not urlsplit(link).scheme else link


def is_web_link(link: str) -> bool:
    """Only these may be opened. Others, such as "javascript:", could run code."""
    return link.lower().startswith(("https://", "http://"))
