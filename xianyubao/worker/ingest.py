import json
import os
import sys
from functools import partial
from pathlib import Path
from uuid import uuid4


def main():
    for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
        os.environ[key] = "false"
    from ..adapters.imports import persist
    from ..workflow.ingest import build_import

    path = (Path(sys.argv[1]) if len(sys.argv) > 1 else
            Path(os.environ["LOCALAPPDATA"]) / "XianhuoTai" / "data.sqlite")
    graph = build_import(partial(persist, path))
    state = graph.invoke({"lines": sys.stdin.buffer.read().decode(), "batch": uuid4().hex})
    print(json.dumps({"batch": state["batch"], "rows": state["rows"]}))


if __name__ == "__main__":
    main()
