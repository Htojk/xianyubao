"""Exercise a target=_blank detail link after the task worker has replied."""
import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Event, Thread

loaded = Event()


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b""
        if self.path == "/":
            body = b"""<a onclick="const tab=window.open('about:blank');setTimeout(()=>tab.location='/detail',100)">item</a>
                <script>setTimeout(()=>{
                    for (let n=0;n<100;n++) {
                        let frame=document.createElement('iframe');
                        frame.srcdoc='content'+n;
                        document.body.appendChild(frame);
                    }
                    setTimeout(()=>document.querySelector('a').click(),1200);
                },500)</script>"""
        elif self.path == "/detail":
            body = b"<script>fetch('/rendered')</script>"
        elif self.path == "/rendered":
            loaded.set()
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.end_headers()
        self.wfile.write(body)


def check():
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp, ThreadingHTTPServer(("127.0.0.1",0), Fixture) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        url = "http://127.0.0.1:%d/" % server.server_port
        env = dict(os.environ, LOCALAPPDATA=temp, XIANYUBAO_EMBED="0")
        with subprocess.Popen([sys.executable,"-m","tools.tab_check",url],
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env) as proc:
            try:
                proc.stdin.write(b'{"action":"login1688"}\n')
                proc.stdin.flush()
                assert "已打开" in json.loads(proc.stdout.readline())["message"]
                assert loaded.wait(5), "detail JS did not run while worker idle"
                print("OK: detail rendered without another task request")
            finally:
                proc.stdin.close()
                proc.wait(timeout=12)
                server.shutdown()
        assert proc.returncode == 0


if __name__=="__main__":
    if len(sys.argv)>1:
        from xianyubao.worker.tasks import main, Browser
        Browser.login=lambda self:self.open(sys.argv[1])
        main()
    else:
        check()
