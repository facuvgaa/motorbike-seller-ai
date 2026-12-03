from sell_ai.application.commands.command import HandleSalesTurnCommand
from sell_ai.domain.models.chat_model import ChatReply, ConversationSession
from sell_ai.domain.ports.chat_notifier_port import ChatNotifierPort
from sell_ai.domain.ports.conversation_repository_port import ConversationRepositoryPort
from sell_ai.domain.ports.sales_workflow_port import SalesWorkflowPort
from sell_ai.domain.ports.session_memory_port import SessionMemoryPort


class HandleSalesTurnUseCase:
    def __init__(
        self,
        session_memory: SessionMemoryPort,
        conversation_repo: ConversationRepositoryPort,
        workflow: SalesWorkflowPort,
        notifier: ChatNotifierPort,
    ) -> None:
        self._session_memory = session_memory
        self._conversation_repo = conversation_repo
        self._workflow = workflow
        self._notifier = notifier

    async def execute(self, command: HandleSalesTurnCommand) -> ChatReply:
        # 1. Recupera memoria caliente desde Redis (o rehidrata desde Postgres si expiró)
        session = await self._session_memory.get(command.chat_id)
        if session is None:
            session = await self._conversation_repo.get_by_chat_id(command.chat_id)
        if session is None:
            session = ConversationSession(chat_id=command.chat_id)

        # 2. Ejecuta el turno en el workflow (LangGraph + Bedrock + MCP moto-ai)
        updated_session, reply = await self._workflow.run_turn(
            session=session,
            user_message=command.user_message,
            vision_context=command.vision_context,
        )

        # 3. Si la venta se cerró hacia HITL (sales_lead creado), guarda la charla en Postgres
        #    y libera la sesión caliente de Redis; si sigue activa, actualiza Redis.
        if updated_session.status == "COMPLETED":
            await self._conversation_repo.save(updated_session)
            await self._session_memory.delete(command.chat_id)
        else:
            await self._session_memory.save(updated_session)

        # 4. Si llegó por Kafka (async), despacha la respuesta por el notificador (Kafka/SSE)
        if command.notify_async:
            await self._notifier.notify(reply)

        return reply
