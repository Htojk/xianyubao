"""Exercise chat-completions against a loopback fixture only."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path=="/v1/chat/completions"
        assert self.headers["Authorization"]=="Bearer key-local-test"
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert data["model"]=="fixture"
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content='{"ok":true}'))])).encode())


with TemporaryDirectory() as home, HTTPServer(("127.0.0.1",0),Handler) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    cmd=[sys.argv[1],"--tasks"] if len(sys.argv)>1 else [sys.executable,"-m","xianyubao.worker.tasks"]
    config=dict(action="test",enabled=True,key="key-local-test",model="fixture",
                base=f"http://127.0.0.1:{server.server_port}/v1")
    env=dict(os.environ,LOCALAPPDATA=home,NO_PROXY="127.0.0.1")
    for key in ("key-local-test",""):
        config["key"]=key
        result=subprocess.run(cmd,input=(json.dumps(config)+"\n").encode(),
                              env=env,capture_output=True,timeout=50,check=True)
        data=json.loads(result.stdout)
        assert "测试通过" in data["message"],data["message"]
        assert b"key-local-test" not in result.stdout
        assert "key-local-test" not in (Path(home)/"XianhuoTai/model.json").read_text()
    print("OK: local endpoint, encrypted key persistence, no secret in UI response")
    server.shutdown()
