from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    String,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

from app.core.constants import GENESIS_HASH


class ChainState(Base):

    __tablename__ = "chain_state"

    __table_args__ = (
        CheckConstraint(
            "id = 1",
            name="ck_chain_state_singleton",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        default=1,
    )

    last_sequence_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    last_record_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=GENESIS_HASH,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )