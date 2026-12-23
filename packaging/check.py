"""Check both frozen IPC entry points using a disposable Windows data directory."""
import json
import os
from pathlib import Path
import subprocess
import sqlite3
import sys
import tempfile


def run(exe, role, payload, home):
    result = subprocess.run([exe, role], input=payload.encode(), capture_output=True,
                            timeout=25, cwd=home, env=dict(os.environ, LOCALAPPDATA=home))
    assert result.returncode == 0, (result.returncode, result.stderr[-1000:])
    return json.loads(result.stdout)


if __name__ == "__main__":
    exe = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as home:
        url = "https://detail.1688.com/offer/123.html"
        assert run(exe, "--ingest", url, home)["rows"][0]["status"] == "created"
        assert run(exe, "--ingest", url, home)["rows"][0]["status"] == "duplicate"
        job, = run(exe, "--tasks", "{}\n", home)["jobs"]
        assert job["step"] == 2 and job["source"] == "123"
        # Use a local HTML page in the disposable job, never navigate to a platform.
        db = sqlite3.connect(Path(home)/"XianhuoTai/work.sqlite")
        job["url"] = "data:text/html,<title>Offline</title>OK"
        db.execute("UPDATE jobs SET data=?", (json.dumps(job),))
        db.commit()
        db.close()
        request = dict(id=job["id"], rev=job["rev"], confirm=False)
        reply = run(exe, "--tasks", json.dumps(request)+"\n", home)
        assert not reply["message"], reply["message"]
        assert (Path(home)/"XianhuoTai/profile/Default").is_dir()
        print("Bundled Chromium OK")
        print("Frozen import, deduplication and task queue OK")
