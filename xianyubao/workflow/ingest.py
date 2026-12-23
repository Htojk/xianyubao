from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ..domain.links import normalize
from .graphs import IMPORT


class Batch(TypedDict, total=False):
    lines: str
    batch: str
    rows: list[dict]


def build_import(save):
    def normalize_import(state: Batch):
        rows = []
        for number, line in enumerate(state["lines"].splitlines(), 1):
            if line.strip():
                source, url = normalize(line) or (None, "")
                rows.append(dict(line=number, source=source, url=url, status="invalid_url"))
        if not rows:
            raise ValueError("请输入商品链接")
        return save(state["batch"], rows)

    graph = StateGraph(Batch)
    graph.add_node(IMPORT[0], normalize_import)
    graph.add_edge(START, IMPORT[0])
    graph.add_edge(IMPORT[0], END)
    return graph.compile()
