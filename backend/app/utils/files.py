import re


def download_name(base: str, suffix: str, ext: str) -> str:
    """A safe ASCII filename for Content-Disposition headers."""
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", base or "export").strip("-._")[:60] or "export"
    return f"{slug}-{suffix}.{ext}"
