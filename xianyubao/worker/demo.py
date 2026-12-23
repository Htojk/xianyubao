"""离线演示。只生成模拟轨迹，不连接平台，不创建业务记录。"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
    os.environ[key] = "false"

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command, interrupt

from ..workflow.graphs import IMPORT, LISTING, State, build


def simulate(name: str):
    def run(state: State):
        result = {"trace": [*state.get("trace", []), name], "outcome": "ok"}
        if name == "review_groups":
            result["group_ids"] = ["A", "B"]
        elif name == "approve_publish":
            result["outcome"] = interrupt({"group": state["group_id"]})
        elif name == "reserve_attempt":
            result["outcome"] = "fresh"
        elif name == "verify_publish":
            result["outcome"] = "success" if state["group_id"] == "A" else "unknown"
        elif name == "reconcile_link":
            result["outcome"] = interrupt({"reason": "unknown"})
        return result
    return run


def demo_graph(names, saver):
    return build(names, {name: simulate(name) for name in names}, saver)


def config(key):
    return {"configurable": {"thread_id": key}}


def main():
    with TemporaryDirectory() as folder:
        with SqliteSaver.from_conn_string(str(Path(folder) / "demo.sqlite")) as db:
            parent = demo_graph(IMPORT, db).invoke({"task_id": "root"}, config("root"))
            print("模拟导入", " -> ".join(parent["trace"]))
            graph = demo_graph(LISTING, db)
            for key in parent["group_ids"]:
                graph.invoke({"task_id": key, "group_id": key}, config(key))
            for key in parent["group_ids"]:
                state = graph.invoke(Command(resume="ok"), config(key))
                print("模拟组合", key, " -> ".join(state["trace"]))
                if state.get("__interrupt__"):
                    print("结果未知，等待人工核实")
