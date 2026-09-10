"""0002 topics_str denormalized column for portable topic filtering (LIKE, sqlite + postgres)."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("reviews", sa.Column("topics_str", sa.String(256), nullable=True))
    op.create_index("ix_reviews_topics_str", "reviews", ["topics_str"])
    # backfill for existing rows: topics JSON list -> comma-joined string
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        conn.execute(sa.text(
            "UPDATE reviews SET topics_str = (SELECT string_agg(value, ',') FROM jsonb_array_elements_text(topics::jsonb)) WHERE topics_str IS NULL"
        ))
    else:
        rows = conn.execute(sa.text("SELECT id, topics FROM reviews")).fetchall()
        import json
        for rid, topics in rows:
            try:
                ts = json.loads(topics) if isinstance(topics, str) else (topics or [])
                conn.execute(sa.text("UPDATE reviews SET topics_str = :ts WHERE id = :id"),
                             {"ts": ",".join(ts), "id": rid})
            except Exception:
                pass


def downgrade():
    op.drop_index("ix_reviews_topics_str", table_name="reviews")
    op.drop_column("reviews", "topics_str")
