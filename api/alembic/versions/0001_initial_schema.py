"""Initial schema: users, listings, sales, saved searches, alerts.

Revision ID: 0001
Revises:
Create Date: 2026-12-16
"""

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _point():
    return geoalchemy2.Geometry("POINT", srid=4326, spatial_index=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "listings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("address", sa.String(200), nullable=False),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("neighborhood", sa.String(100), nullable=False),
        sa.Column("location", _point(), nullable=False),
        sa.Column("price", sa.Integer, nullable=False),
        sa.Column("beds", sa.Integer, nullable=False),
        sa.Column("baths", sa.Numeric(3, 1), nullable=False),
        sa.Column("sqft", sa.Integer, nullable=False),
        sa.Column("year_built", sa.Integer, nullable=False),
        sa.Column("est_rent", sa.Integer, nullable=False),
        sa.Column("listed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("price > 0", name="ck_listings_price_positive"),
        sa.CheckConstraint("sqft > 0", name="ck_listings_sqft_positive"),
    )
    op.create_index("ix_listings_location", "listings", ["location"], postgresql_using="gist")
    op.create_index("ix_listings_price", "listings", ["price"])
    op.create_index("ix_listings_listed_at", "listings", ["listed_at"])

    op.create_table(
        "sales",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("address", sa.String(200), nullable=False),
        sa.Column("location", _point(), nullable=False),
        sa.Column("price", sa.Integer, nullable=False),
        sa.Column("sqft", sa.Integer, nullable=False),
        sa.Column("beds", sa.Integer, nullable=False),
        sa.Column("sold_on", sa.Date, nullable=False),
    )
    op.create_index("ix_sales_location", "sales", ["location"], postgresql_using="gist")
    op.create_index("ix_sales_sold_on", "sales", ["sold_on"])

    op.create_table(
        "saved_searches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("area", geoalchemy2.Geometry("POLYGON", srid=4326, spatial_index=False), nullable=False),
        sa.Column("filters", postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_saved_searches_user_id", "saved_searches", ["user_id"])
    op.create_index("ix_saved_searches_area", "saved_searches", ["area"], postgresql_using="gist")

    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "saved_search_id", sa.Integer, sa.ForeignKey("saved_searches.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("listing_id", sa.Integer, sa.ForeignKey("listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("saved_search_id", "listing_id", name="uq_alert_search_listing"),
    )
    op.create_index("ix_alerts_saved_search_id", "alerts", ["saved_search_id"])


def downgrade() -> None:
    op.drop_table("alerts")
    op.drop_table("saved_searches")
    op.drop_table("sales")
    op.drop_table("listings")
    op.drop_table("users")
