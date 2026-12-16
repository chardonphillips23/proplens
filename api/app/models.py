"""Database tables.

Locations are PostGIS geometries in SRID 4326 (longitude/latitude, the
same system GPS and web maps use). Spatial columns get GIST indexes so
"which homes are inside this shape?" stays fast as data grows.
"""

from datetime import date, datetime

from geoalchemy2 import Geometry
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    saved_searches: Mapped[list["SavedSearch"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint("price > 0", name="ck_listings_price_positive"),
        CheckConstraint("sqft > 0", name="ck_listings_sqft_positive"),
        Index("ix_listings_location", "location", postgresql_using="gist"),
        Index("ix_listings_price", "price"),
        Index("ix_listings_listed_at", "listed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    address: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(100))
    neighborhood: Mapped[str] = mapped_column(String(100))
    location = mapped_column(Geometry("POINT", srid=4326, spatial_index=False), nullable=False)
    price: Mapped[int] = mapped_column(Integer)
    beds: Mapped[int] = mapped_column(Integer)
    baths: Mapped[float] = mapped_column(Numeric(3, 1))
    sqft: Mapped[int] = mapped_column(Integer)
    year_built: Mapped[int] = mapped_column(Integer)
    est_rent: Mapped[int] = mapped_column(Integer)
    listed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Sale(Base):
    """A past sale, used to judge whether a listing's price is fair (comps)."""

    __tablename__ = "sales"
    __table_args__ = (
        Index("ix_sales_location", "location", postgresql_using="gist"),
        Index("ix_sales_sold_on", "sold_on"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    address: Mapped[str] = mapped_column(String(200))
    location = mapped_column(Geometry("POINT", srid=4326, spatial_index=False), nullable=False)
    price: Mapped[int] = mapped_column(Integer)
    sqft: Mapped[int] = mapped_column(Integer)
    beds: Mapped[int] = mapped_column(Integer)
    sold_on: Mapped[date] = mapped_column(Date)


class SavedSearch(Base):
    __tablename__ = "saved_searches"
    __table_args__ = (Index("ix_saved_searches_area", "area", postgresql_using="gist"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    area = mapped_column(Geometry("POLYGON", srid=4326, spatial_index=False), nullable=False)
    filters: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="saved_searches")


class Alert(Base):
    """One row per listing emailed for a saved search, so nobody gets the same alert twice."""

    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("saved_search_id", "listing_id", name="uq_alert_search_listing"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    saved_search_id: Mapped[int] = mapped_column(ForeignKey("saved_searches.id", ondelete="CASCADE"), index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DealMemo(Base):
    """One Deal Scout run for a saved search: the agent's ranked picks, plus what the run cost."""

    __tablename__ = "deal_memos"
    __table_args__ = (
        CheckConstraint("status IN ('completed', 'failed')", name="ck_deal_memos_status"),
        CheckConstraint("trigger IN ('schedule', 'manual')", name="ck_deal_memos_trigger"),
        Index("ix_deal_memos_search_created", "saved_search_id", "created_at"),
        Index("ix_deal_memos_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    saved_search_id: Mapped[int] = mapped_column(ForeignKey("saved_searches.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    trigger: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(100))
    summary: Mapped[str] = mapped_column(Text)
    picks: Mapped[list] = mapped_column(JSONB, default=list)
    steps: Mapped[int] = mapped_column(Integer, default=0)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
