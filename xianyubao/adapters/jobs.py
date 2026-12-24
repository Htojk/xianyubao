import json
import sqlite3


class Jobs:
    def __init__(self, root):
        root.mkdir(exist_ok=True, parents=True)
        self.root = root
        # Keep the N01 schema initialization under its existing owner.
        self.db = sqlite3.connect(root / "work.sqlite")
        self.db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, rev INTEGER, data TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS removed(id TEXT PRIMARY KEY, removed_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        self.db.execute("CREATE TABLE IF NOT EXISTS attempts(token TEXT PRIMARY KEY, job TEXT UNIQUE, combination TEXT UNIQUE)")
        with self.db:
            for job in self.all():
                if job["step"] == 15:
                    self.save(dict(job,step=16,outcome="unknown"))
        self.db.execute("CREATE TABLE IF NOT EXISTS mappings(item TEXT PRIMARY KEY, job TEXT UNIQUE, snapshot TEXT)")
        self.sync()

    def sync(self):
        source = self.root / "data.sqlite"
        if not source.exists():
            return
        db = sqlite3.connect(source)
        try:
            with self.db:
                for key, url, item in db.execute("SELECT id,url,source_id FROM tasks WHERE status='queued'"):
                    self.add(dict(id=key, url=url, source=item, step=2))
        finally:
            db.close()

    def add(self, data):
        self.db.execute("INSERT OR IGNORE INTO jobs VALUES (?,0,?)", (data["id"], json.dumps(data)))

    def all(self):
        return [dict(json.loads(data), rev=rev) for rev, data in
                self.db.execute("SELECT rev,data FROM jobs WHERE id NOT IN (SELECT id FROM removed) ORDER BY rowid DESC")]

    def archived(self):
        return [dict(json.loads(raw),archived=True) for raw, in self.db.execute(
            "SELECT snapshot FROM mappings WHERE job IN (SELECT id FROM removed)")]

    def remove(self,key,versions):
        self.db.execute("ATTACH DATABASE ? AS ingest",(str(self.root/"data.sqlite"),))
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                family=[j for j in self.all() if j.get("parent",j["id"])==key]
                if not family or versions!={j["id"]:j["rev"] for j in family}:
                    raise ValueError("任务进度已变化，请刷新后再移除")
                if any(14<=j["step"]<=18 for j in family):
                    raise ValueError("存在待核实的发布，请先核对结果并保存映射")
                self.db.execute("UPDATE ingest.tasks SET status='removed' WHERE id=?",(key,))
                self.db.executemany("INSERT INTO removed(id) VALUES(?)",[(j["id"],) for j in family])
        finally:
            self.db.execute("DETACH DATABASE ingest")

    def is_bound(self, item):
        return self.db.execute("SELECT 1 FROM mappings WHERE item=?", (item,)).fetchone() is not None

    def save(self, data):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM removed WHERE id=?",(data["id"],)).fetchone():
                raise ValueError("任务已被移除")
            if data["step"] == 19:
                from datetime import datetime
                data = dict(data, bound_at=datetime.now().astimezone().isoformat(timespec="seconds"))
                try:
                    self.db.execute("INSERT INTO mappings VALUES(?,?,?)",
                                    (data["item"],data["id"],json.dumps(data)))
                except sqlite3.IntegrityError:
                    raise ValueError("此商品已绑定，禁止覆盖")
            if data["step"] == 15:
                if any(j["step"] in (15,16,17) for j in self.all()):
                    raise ValueError("先核验已有未决发布任务")
                try:
                    self.db.execute("INSERT INTO attempts VALUES(?,?,?)",
                                    (data["attempt"],data["id"],json.dumps([data["source"],data["sku"] or data["variant"]])))
                except sqlite3.IntegrityError:
                    raise ValueError("已登记发布，请先核对原记录")
            if data["step"] == 0:
                if data.get("products"):
                    for i, product in enumerate(data["products"].values()):
                        child={k:v for k,v in data.items() if k not in ("products","proposal","rev")}
                        child.update(product)
                        child.update(id=f"{data['id']}-{i}",parent=data["id"],step=6)
                        self.add(child)
                for i, (name, sku) in enumerate(data.get("variants",{}).items()):
                    child = dict(data, id=f"{data['id']}-{i}", parent=data["id"],
                                 variant=name, sku=sku, step=6)
                    self.add(child)
            changed = self.db.execute("UPDATE jobs SET rev=rev+1,data=? WHERE id=? AND rev=?",
                                      (json.dumps(data), data["id"], data["rev"]))
            if not changed.rowcount:
                raise ValueError("任务已更新，请刷新")
