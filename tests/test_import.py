import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from xianyubao.domain.links import normalize

URL = "https://detail.1688.com/offer/123.html"


class ImportTests(unittest.TestCase):
    def test_links(self):
        self.assertEqual(normalize("http://m.1688.com/offer/123.html?a=1#x"), ("123", URL))
        for bad in ["ftp://m.1688.com/offer/1.html", URL + "/fake",
                    "https://evil@detail.1688.com/offer/123.html",
                    URL.replace(".com", ".com.evil"), URL.replace("123", "0"),
                    "https://[", URL + " " + URL]:
            self.assertIsNone(normalize(bad))

    def test_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.sqlite"
            def run():
                result = subprocess.run(
                    [sys.executable, "-m", "xianyubao.worker.ingest", str(path)],
                    input=f"{URL}?spm=x\n\n无效\nhttp://m.1688.com/offer/123.html\n{URL.replace('123','456')}".encode(),
                    capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)
            a, b = run(), run()
            self.assertEqual([r["line"] for r in a["rows"]], [1, 3, 4, 5])
            self.assertEqual([r["status"] for r in a["rows"]],
                             ["created", "invalid_url", "duplicate", "created"])
            self.assertNotEqual(a["batch"], b["batch"])
            self.assertEqual(a["rows"][0]["task"], b["rows"][2]["task"])
            db = sqlite3.connect(path)
            self.assertEqual(db.execute("select count(*) from tasks").fetchone()[0], 2)
            self.assertEqual(db.execute("select count(*) from import_rows").fetchone()[0], 8)
            db.close()
