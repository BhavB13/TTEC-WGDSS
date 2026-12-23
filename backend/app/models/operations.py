from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SavedPlan(Base):
    """One version of the shared generation plan. Rows are only ever added."""

    __tablename__ = "saved_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Unique, so two people cannot both replace the same version.
    replaces: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # naive UTC
    author: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    actions: Mapped[str] = mapped_column(Text, nullable=False)
