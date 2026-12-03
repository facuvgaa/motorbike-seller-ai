from datetime import datetime, timezone

from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)


async def finalize_sale_node(state: SalesWorkflowState) -> dict:
    """Marca la sesión como COMPLETED cuando se creó un anuncio HITL para archivarla en Postgres."""
    session = state["session"]
    updated = session.model_copy(
        update={
            "status": "COMPLETED",
            "sales_lead_code": state["sales_lead_code"],
            "customer_name": state["customer_name"],
            "customer_dni": state["customer_dni"],
            "updated_at": datetime.now(timezone.utc),
        }
    )
    return {"session": updated}
