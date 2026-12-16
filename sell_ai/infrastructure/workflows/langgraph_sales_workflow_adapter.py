from langgraph.graph import END, START, StateGraph

from sell_ai.domain.models.chat_model import (
    ChatReply,
    ConversationSession,
    VisionContext,
)
from sell_ai.domain.ports.moto_catalog_port import MotoCatalogPort
from sell_ai.domain.ports.sales_llm_port import SalesLlmPort
from sell_ai.domain.ports.sales_workflow_port import SalesWorkflowPort
from sell_ai.infrastructure.observability.langfuse_tracker import langfuse_tracker
from sell_ai.infrastructure.workflows.nodes.agent_reasoning_node import (
    make_agent_reasoning_node,
)
from sell_ai.infrastructure.workflows.nodes.ask_better_photo_node import (
    ask_better_photo_node,
)
from sell_ai.infrastructure.workflows.nodes.enrich_vision_node import (
    make_enrich_vision_node,
)
from sell_ai.infrastructure.workflows.nodes.finalize_sale_node import (
    finalize_sale_node,
)
from sell_ai.infrastructure.workflows.nodes.mcp_tools_node import (
    make_mcp_tools_node,
)
from sell_ai.infrastructure.workflows.nodes.request_missing_identity_node import (
    request_missing_identity_node,
)
from sell_ai.infrastructure.workflows.routers.sales_routers import (
    route_after_agent,
    route_after_vision,
)
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)


class LangGraphSalesWorkflowAdapter(SalesWorkflowPort):
    """
    Grafo LangGraph 100% async (6 nodos + ciclo ReAct + 2 guardrails deterministas):
      enrich_vision -> [ask_better_photo | agent_reasoning]
      agent_reasoning -> [request_missing_identity | mcp_tools (loop) | finalize_sale | END]
    """

    def __init__(
        self,
        llm: SalesLlmPort,
        catalog: MotoCatalogPort,
        s3_bucket: str = "motobike-vision",
        max_tool_rounds: int = 6,
    ) -> None:
        self._llm = llm
        self._catalog = catalog
        self._s3_bucket = s3_bucket
        self._max_tool_rounds = max_tool_rounds
        self._graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(SalesWorkflowState)
        graph.add_node("enrich_vision", make_enrich_vision_node(self._s3_bucket))
        graph.add_node("ask_better_photo", ask_better_photo_node)
        graph.add_node(
            "agent_reasoning", make_agent_reasoning_node(self._llm, self._catalog)
        )
        graph.add_node("request_missing_identity", request_missing_identity_node)
        graph.add_node("mcp_tools", make_mcp_tools_node(self._catalog))
        graph.add_node("finalize_sale", finalize_sale_node)

        graph.add_edge(START, "enrich_vision")
        graph.add_conditional_edges(
            "enrich_vision",
            route_after_vision,
            {
                "ask_better_photo": "ask_better_photo",
                "agent_reasoning": "agent_reasoning",
            },
        )
        graph.add_edge("ask_better_photo", END)

        graph.add_conditional_edges(
            "agent_reasoning",
            route_after_agent,
            {
                "request_missing_identity": "request_missing_identity",
                "mcp_tools": "mcp_tools",
                "finalize_sale": "finalize_sale",
                "end": END,
            },
        )
        graph.add_edge("request_missing_identity", END)
        graph.add_edge("mcp_tools", "agent_reasoning")
        graph.add_edge("finalize_sale", END)

        return graph.compile()

    async def run_turn(
        self,
        session: ConversationSession,
        user_message: str | None,
        vision_context: VisionContext | None = None,
    ) -> tuple[ConversationSession, ChatReply]:
        initial: SalesWorkflowState = {
            "session": session,
            "user_message": user_message or "",
            "vision_context": vision_context,
            "customer_name": session.customer_name,
            "customer_dni": session.customer_dni,
            "missing_identity_fields": [],
            "unreadable_image": False,
            "llm_messages": [],
            "pending_tool_calls": [],
            "tool_round": 0,
            "max_tool_rounds": self._max_tool_rounds,
            "reply_text": "",
            "sales_lead_code": session.sales_lead_code,
        }
        with langfuse_tracker.trace_sales_turn(
            chat_id=session.chat_id,
            user_message=user_message or "",
            has_vision=vision_context is not None,
        ) as span:
            final_state = await self._graph.ainvoke(initial)
            updated_session: ConversationSession = final_state["session"]
            reply = ChatReply(
                chat_id=updated_session.chat_id,
                reply=final_state["reply_text"],
                sales_lead_code=final_state["sales_lead_code"],
                conversation_completed=updated_session.status == "COMPLETED",
            )
            span.update(
                output={
                    "reply": reply.reply,
                    "sales_lead_code": reply.sales_lead_code,
                    "conversation_completed": reply.conversation_completed,
                }
            )
            return updated_session, reply
