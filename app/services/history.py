"""Chat history repository: all database queries live here (SQLAlchemy 2.0 style)."""
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from ..models import Conversation, Message, utc_now
from ..schemas import ConversationSummary


class HistoryRepository:
    def __init__(self, db: Session):
        self.db = db

    # ---------- write ----------

    def add_message(
        self,
        prompt: str,
        answer: str,
        model: str,
        attachments: list[str] | None = None,
        conversation: Conversation | None = None,
        interaction_id: str | None = None,
    ) -> Message:
        """Save one turn. Starts a new conversation when `conversation` is None."""
        if conversation is None:
            conversation = Conversation(title=prompt[:200])
            self.db.add(conversation)

        message = Message(
            conversation=conversation,
            prompt=prompt,
            answer=answer,
            model=model,
            attachments=attachments or [],
            interaction_id=interaction_id,
        )
        self.db.add(message)
        conversation.updated_at = utc_now()  # moves the chat to the top of the sidebar
        self.db.commit()
        self.db.refresh(message)
        return message

    def delete_conversation(self, conversation_id: int) -> bool:
        conversation = self.db.get(Conversation, conversation_id)
        if conversation is None:
            return False
        self.db.delete(conversation)  # messages are deleted too (cascade)
        self.db.commit()
        return True

    def clear(self) -> None:
        self.db.execute(delete(Message))
        self.db.execute(delete(Conversation))
        self.db.commit()

    # ---------- read ----------

    def get_conversation(self, conversation_id: int) -> Conversation | None:
        """One conversation with its messages (oldest first)."""
        stmt = (
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
        return self.db.scalars(stmt).first()

    def list_conversations(self, limit: int = 50) -> list[ConversationSummary]:
        """Sidebar list, most recently active first."""
        count = func.count(Message.id).label("message_count")
        stmt = (
            select(Conversation, count)
            .join(Message, Message.conversation_id == Conversation.id)
            .group_by(Conversation.id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            .limit(limit)
        )
        return [
            ConversationSummary(
                id=conv.id, title=conv.title, updated_at=conv.updated_at, message_count=n
            )
            for conv, n in self.db.execute(stmt)
        ]
