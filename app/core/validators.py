from datetime import datetime


def validate_timezone_aware(
    timestamp: datetime | None,
    field_name: str,
) -> None:

    if timestamp is None:
        return

    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError(
            f"{field_name} timestamp must include timezone information."
        )