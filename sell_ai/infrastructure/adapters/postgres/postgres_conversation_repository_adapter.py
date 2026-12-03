import asyncio
import json
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool

from sell_ai.domain.models.chat_model import ChatMessage, ConversationSession
from sell_ai.domain.ports.conversation_repository_port import ConversationRepositoryPort


class Base(DeclarativeBase):
    pass


class ConversationRecord(Base):
    __tablename__ = "sell_conversations"

    chat_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="COMPLETED")
    customer_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    customer_dni: Mapped[str | None] = mapped_column(String(40), nullable=True)
    sales_lead_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    net_salary_ars: Mapped[float | None] = mapped_column(Float, nullable=True)
    document_s3_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_vision_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    messages_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class PostgresConversationRepositoryAdapter(ConversationRepositoryPort):
    """Persistencia duradera de conversaciones finalizadas en PostgreSQL (o SQLite en tests)."""

    def __init__(self, database_url: str) -> None:
        if database_url.startswith("sqlite:///:memory:"):
            self._engine = create_engine(
                database_url,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
        else:
            self._engine = create_engine(database_url, pool_pre_ping=True)
        Base.metadata.create_all(self._engine)

    async def save(self, session: ConversationSession) -> None:
        def _upsert() -> None:
            payload = json.dumps(
                [m.model_dump(mode="json") for m in session.messages],
                ensure_ascii=False,
            )
            with Session(self._engine) as db:
                record = db.get(ConversationRecord, session.chat_id)
                if record is None:
                    record = ConversationRecord(
                        chat_id=session.chat_id,
                        created_at=session.created_at,
                    )
                    db.add(record)

                record.status = session.status
                record.customer_name = session.customer_name
                record.customer_dni = session.customer_dni
                record.sales_lead_code = session.sales_lead_code
                record.net_salary_ars = session.net_salary_ars
                record.document_s3_url = session.document_s3_url
                record.last_vision_summary = session.last_vision_summary
                record.messages_json = payload
                record.updated_at = session.updated_at or datetime.now(timezone.utc)
                db.commit()

        await asyncio.to_thread(_upsert)

    async def get_by_chat_id(self, chat_id: str) -> ConversationSession | None:
        def _get() -> ConversationSession | None:
            with Session(self._engine) as db:
                record = db.get(ConversationRecord, chat_id)
                return self._to_domain(record) if record else None

        return await asyncio.to_thread(_get)

    async def list_recent(self, limit: int = 50) -> list[ConversationSession]:
        def _list() -> list[ConversationSession]:
            with Session(self._engine) as db:
                stmt = (
                    select(ConversationRecord)
                    .order_by(ConversationRecord.updated_at.desc())
                    .limit(limit)
                )
                return [self._to_domain(r) for r in db.scalars(stmt).all()]

        return await asyncio.to_thread(_list)

    @staticmethod
    def _to_domain(record: ConversationRecord) -> ConversationSession:
        raw_msgs = json.loads(record.messages_json or "[]")
        messages = [ChatMessage.model_validate(m) for m in raw_msgs]
        return ConversationSession(
            chat_id=record.chat_id,
            messages=messages,
            customer_name=record.customer_name,
            customer_dni=record.customer_dni,
            net_salary_ars=record.net_salary_ars,
            document_s3_url=record.document_s3_url,
            last_vision_summary=record.last_vision_summary,
            sales_lead_code=record.sales_lead_code,
            status=record.status,  # type: ignore[arg-type]
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
