from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator


def ensure_utc(value: datetime | None) -> datetime | None:
    """SQLite drops timezone info. Stored values are always UTC, so mark them as such
    before they are serialised; otherwise browsers read them as local time."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


UTCDateTime = Annotated[datetime, AfterValidator(ensure_utc)]
