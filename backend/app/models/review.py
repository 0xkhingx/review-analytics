import uuid
from datetime import datetime
from sqlalchemy import String, Text, Float, Integer, DateTime, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("content_hash", name="uq_reviews_content_hash"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source: Mapped[str] = mapped_column(String(64), default="upload", index=True)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    author: Mapped[str | None] = mapped_column(String(128), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    review_metadata: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    sentiment: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    sentiment_conf: Mapped[float | None] = mapped_column(Float, nullable=True)
    # fixed taxonomy multi-label stored as list; open discovery cluster id
    topics: Mapped[list] = mapped_column(JSON, default=list)
    topics_str: Mapped[str | None] = mapped_column(String(256), nullable=True, index=True)  # denormalized for portable filtering
    open_cluster: Mapped[int | None] = mapped_column(Integer, nullable=True)
    corrected_sentiment: Mapped[str | None] = mapped_column(String(16), nullable=True)
    corrected_topics: Mapped[list | None] = mapped_column(JSON, nullable=True)


class ImportJob(Base):
    __tablename__ = "imports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    filename: Mapped[str] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(16), default="queued", index=True)
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    ok_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    deduped_count: Mapped[int] = mapped_column(Integer, default=0)
    row_errors: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AggregateCache(Base):
    __tablename__ = "aggregates_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
