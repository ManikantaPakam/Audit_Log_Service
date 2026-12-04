from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RetentionArchiveResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
    )

    retention_days: int = Field(
        alias="retentionDays",
    )

    cutoff_timestamp: datetime = Field(
        alias="cutoffTimestamp",
    )

    archived_count: int = Field(
        alias="archivedCount",
    )

    archived_sequence_numbers: list[int] = Field(
        alias="archivedSequenceNumbers",
    )

    message: str