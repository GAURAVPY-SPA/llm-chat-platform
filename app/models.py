"""Database tables (SQLAlchemy ORM models).

conversations 1 ──── * messages
  A conversation (chat) has many messages (question + answer turns).
"""
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, TypeDecorator
from sqlalchemy.dialects.mysql import DATETIME, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# MySQL's TEXT holds only 64 KB, so long answers need LONGTEXT.
LongText = Text().with_variant(LONGTEXT(), "mysql")

# InnoDB is needed for foreign keys and transactions (WAMP's default engine is MyISAM).
MYSQL_TABLE = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_0900_ai_ci"}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UtcDateTime(TypeDecorator):
    """MySQL DATETIME has no time zone: save times as UTC and mark them as UTC when reading."""

    impl = DateTime().with_variant(DATETIME(fsp=6), "mysql")  # fsp=6: keep microseconds
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value else None

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=timezone.utc) if value else None


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = MYSQL_TABLE

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, index=True)

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        order_by="Message.id",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Conversation {self.id} {self.title!r}>"


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = MYSQL_TABLE

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    prompt: Mapped[str] = mapped_column(LongText)
    answer: Mapped[str] = mapped_column(LongText)
    model: Mapped[str] = mapped_column(String(100))
    attachments: Mapped[list[str]] = mapped_column(JSON, default=list)  # file names only
    interaction_id: Mapped[str | None] = mapped_column(String(255))  # Gemini id for follow-ups
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")

    def __repr__(self) -> str:
        return f"<Message {self.id} in conversation {self.conversation_id}>"
