from langgraph.graph import END, StateGraph

from nodes import (
    node_gatekeeper,
    node_persistence,
    node_recon_outreach,
    node_scrape,
    node_strategist,
)
from state import PipelineState


def _route_gatekeeper(state: PipelineState) -> str:
    return "node_strategist" if state.get("is_match") else END


workflow = StateGraph(PipelineState)

workflow.add_node("node_scrape", node_scrape)
workflow.add_node("node_gatekeeper", node_gatekeeper)
workflow.add_node("node_strategist", node_strategist)
workflow.add_node("node_recon_outreach", node_recon_outreach)
workflow.add_node("node_persistence", node_persistence)

workflow.set_entry_point("node_scrape")
workflow.add_edge("node_scrape", "node_gatekeeper")
workflow.add_conditional_edges(
    "node_gatekeeper",
    _route_gatekeeper,
    {"node_strategist": "node_strategist", END: END},
)
workflow.add_edge("node_strategist", "node_recon_outreach")
workflow.add_edge("node_recon_outreach", "node_persistence")
workflow.add_edge("node_persistence", END)

compiled_graph = workflow.compile()
