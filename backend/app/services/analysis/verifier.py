"""Check that every number in an AI explanation comes from the computed result.

The LLM is told to use only the figures it was given. This module enforces it:
numbers in the explanation that can't be traced to the result (allowing for
rounding, percentages and k/M abbreviations) are reported as unverified, and
the pipeline then falls back to the deterministic explanation.
"""

import re

_DATE_LIKE = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b|\b\d{4}-?Q[1-4]\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", re.IGNORECASE)
_NUMBER = re.compile(
    r"(?<![\w.])([-−]?)\s?[$€£₦¥]?\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(%|percent|k\b|K\b|thousand|m\b|M\b|million|bn\b|billion)?",
)
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}


def _collect(value, out: list[float]) -> None:
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        out.append(float(value))
    elif isinstance(value, str):
        for m in _NUMBER.finditer(_DATE_LIKE.sub(" ", value)):
            try:
                out.append(float((m.group(2) or "").replace(",", "") + (m.group(3) or "")))
            except ValueError:
                pass
    elif isinstance(value, dict):
        for v in value.values():
            _collect(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _collect(v, out)


def reference_numbers(result: dict, question: str = "", operation: dict | None = None) -> list[float]:
    nums: list[float] = []
    _collect(result.get("summary"), nums)
    table = result.get("table") or {}
    _collect(table.get("rows"), nums)
    _collect(table.get("columns"), nums)
    if table.get("total_rows") is not None:
        nums.append(float(table["total_rows"]))
        nums.append(float(len(table.get("rows") or [])))
    _collect(result.get("calculation"), nums)
    _collect(result.get("notes"), nums)
    _collect(question, nums)
    if operation:
        _collect(operation.get("filters"), nums)
        _collect(operation.get("periods"), nums)
        if operation.get("limit"):
            nums.append(float(operation["limit"]))
    if result.get("rows_used") is not None:
        nums.append(float(result["rows_used"]))
    return nums


def extract_numbers(text: str) -> list[tuple[str, float, int]]:
    """Return (raw text, value, decimals shown) for each number in the text."""
    cleaned = _DATE_LIKE.sub(" ", text)
    found = []
    for m in _NUMBER.finditer(cleaned):
        sign, intpart, frac, suffix = m.group(1), m.group(2), m.group(3) or "", (m.group(4) or "").lower()
        try:
            value = float(intpart.replace(",", "") + frac)
        except ValueError:
            continue
        if suffix in _SCALE:
            value *= _SCALE[suffix]
        if sign:
            value = -value
        decimals = len(frac) - 1 if frac else 0
        found.append((m.group(0).strip(), value, decimals if suffix not in _SCALE else -1))
    return found


def _matches(value: float, decimals: int, refs: list[float]) -> bool:
    for r in refs:
        for candidate in (r, r * 100, r / 100, -r, abs(r)):
            if decimals < 0:  # abbreviated (e.g. 1.2M): allow 5% slack
                if abs(candidate) > 0 and abs(value - candidate) <= 0.05 * abs(candidate):
                    return True
                continue
            tol = max(0.5 * 10 ** (-decimals), 1e-9)
            if abs(value - candidate) <= tol + 1e-6 * abs(candidate):
                return True
            # allow small relative rounding of large numbers, e.g. "about 12,350" for 12,347.8
            if abs(candidate) >= 1000 and abs(value - candidate) <= 0.005 * abs(candidate):
                return True
    return False


def verify_explanation(texts: list[str], result: dict, question: str = "", operation: dict | None = None) -> list[str]:
    """Return the list of numbers in `texts` that can't be traced to the result."""
    refs = reference_numbers(result, question, operation)
    unverified = []
    for text in texts:
        for raw, value, decimals in extract_numbers(text or ""):
            if decimals == 0 and float(value).is_integer() and (0 <= value <= 2 or 1900 <= value <= 2100):
                continue  # small counting words and calendar years
            if not _matches(value, decimals, refs):
                unverified.append(raw)
    return unverified
