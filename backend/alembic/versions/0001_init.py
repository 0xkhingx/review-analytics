"""0001 initial schema — never hand-edit prod schema, always add a migration."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source", sa.String(64), default="upload"),
        sa.Column("external_id", sa.String(128), nullable=True),
        sa.Column("author", sa.String(128), nullable=True),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("rating", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=True),
        sa.Column("metadata", sa.JSON, default=dict),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("sentiment", sa.String(16), nullable=True),
        sa.Column("sentiment_conf", sa.Float, nullable=True),
        sa.Column("topics", sa.JSON, default=list),
        sa.Column("open_cluster", sa.Integer, nullable=True),
        sa.Column("corrected_sentiment", sa.String(16), nullable=True),
        sa.Column("corrected_topics", sa.JSON, nullable=True),
        sa.UniqueConstraint("content_hash", name="uq_reviews_content_hash"),
    )
    op.create_index("ix_reviews_source", "reviews", ["source"])
    op.create_index("ix_reviews_sentiment", "reviews", ["sentiment"])
    op.create_table(
        "imports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("filename", sa.String(256)),
        sa.Column("status", sa.String(16), default="queued"),
        sa.Column("total_rows", sa.Integer, default=0),
        sa.Column("ok_count", sa.Integer, default=0),
        sa.Column("error_count", sa.Integer, default=0),
        sa.Column("deduped_count", sa.Integer, default=0),
        sa.Column("row_errors", sa.JSON, default=list),
        sa.Column("created_at", sa.DateTime, nullable=True),
    )
    op.create_table(
        "aggregates_cache",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("payload", sa.JSON),
        sa.Column("computed_at", sa.DateTime, nullable=True),
    )


def downgrade():
    op.drop_table("aggregates_cache")
    op.drop_table("imports")
    op.drop_table("reviews")
