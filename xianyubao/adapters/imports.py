import sqlite3
from contextlib import closing
from uuid import uuid4

SCHEMA = """
CREATE TABLE IF NOT EXISTS import_batches(
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks(
    id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES import_batches(id),
    source_id TEXT NOT NULL, url TEXT NOT NULL, status TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS queued_source ON tasks(source_id) WHERE status='queued';
CREATE TABLE IF NOT EXISTS import_rows(
    batch_id TEXT REFERENCES import_batches(id), line INTEGER NOT NULL,
    status TEXT NOT NULL, task_id TEXT REFERENCES tasks(id), PRIMARY KEY(batch_id,line)
);
PRAGMA user_version=1;
"""


def persist(path, batch, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "COMMIT;")
        elif version != 1:
            raise RuntimeError("数据库版本不兼容")
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO import_batches(id) VALUES (?)", (batch,))
        for row in rows:
            task = None
            if row["source"]:
                old = db.execute(
                    "SELECT id FROM tasks WHERE source_id=? AND status='queued'",
                    (row["source"],)).fetchone()
                if old:
                    task = old[0]
                    row["status"] = "duplicate"
                else:
                    task = uuid4().hex
                    db.execute("INSERT INTO tasks(id,batch_id,source_id,url,status) VALUES (?,?,?,?,'queued')",
                               (task, batch, row["source"], row["url"]))
                    row["status"] = "created"
            row["task"] = task
            db.execute("INSERT INTO import_rows VALUES (?,?,?,?)",
                       (batch, row["line"], row["status"], task))
    return {"batch": batch, "rows": rows}
