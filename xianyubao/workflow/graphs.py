from collections.abc import Callable, Mapping
from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict, total=False):
    task_id: str
    group_ids: list[str]
    group_id: str
    draft_version: int
    attempt_id: str
    outcome: str
    trace: list[str]


IMPORT = ("normalize_import", "ensure_session", "collect_source",
          "group_variants", "review_groups")
LISTING = ("prepare_images", "resolve_cost", "calculate_quotes",
           "compose_copy", "review_draft", "revalidate_source", "fill_form",
           "approve_publish", "reserve_attempt", "submit_once",
           "verify_publish", "reconcile_link", "save_mapping")

# 节点只能选择自身允许的出口。未知结果中止，不默认放行。
ROUTES = {
    "review_draft": {"images": "prepare_images", "cost": "resolve_cost",
                     "ok": "revalidate_source", "cancel": END},
    "revalidate_source": {"cost": "resolve_cost", "regroup": END, "ok": "fill_form"},
    "approve_publish": {"edit": "review_draft", "expired": "revalidate_source",
                        "cancel": END, "ok": "reserve_attempt"},
    "reserve_attempt": {"existing": "verify_publish", "fresh": "submit_once"},
    "verify_publish": {"success": "save_mapping", "unknown": "reconcile_link",
                       "pending": "reconcile_link", "failed": END},
    "reconcile_link": {"confirmed": "save_mapping", "failed": END},
}


def build(names: tuple[str, ...], handlers: Mapping[str, Callable], saver):
    graph = StateGraph(State)
    for name in names:
        graph.add_node(name, handlers[name])
    graph.add_edge(START, names[0])
    for name, following in zip(names, (*names[1:], END)):
        if name in ROUTES:
            graph.add_conditional_edges(name, lambda state: state["outcome"], ROUTES[name])
        else:
            graph.add_edge(name, following)
    return graph.compile(checkpointer=saver)
