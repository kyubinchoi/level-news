from datetime import date, datetime

from flask_login import UserMixin
from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base, UserMixin):
    __tablename__ = "levelnews_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def get_id(self) -> str:
        return str(self.id)


class Article(Base):
    __tablename__ = "levelnews_articles"
    __table_args__ = (UniqueConstraint("url", name="uq_levelnews_article_url"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    source: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))
    original_summary: Mapped[str] = mapped_column(Text, default="")

    digest_date: Mapped[date] = mapped_column(Date, index=True)
    trivia_kr: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ArticleContent(Base):
    __tablename__ = "levelnews_article_contents"
    __table_args__ = (
        UniqueConstraint("article_id", "level", name="uq_levelnews_article_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("levelnews_articles.id"), index=True)
    level: Mapped[int] = mapped_column(Integer)

    headline_kr: Mapped[str] = mapped_column(String(300), default="")
    content_en: Mapped[str] = mapped_column(Text, default="")
    translation_kr: Mapped[str] = mapped_column(Text, default="")
    vocab_json: Mapped[str] = mapped_column(Text, default="[]")
