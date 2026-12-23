from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xianyubao.adapters.imports import persist
from xianyubao.adapters.jobs import Jobs


class Remove(TestCase):
    def test_remove_and_reimport(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            def create(batch):
                return persist(root/"data.sqlite",batch,[dict(line=1,source="1",url="u")])["rows"][0]["task"]
            key=create("a")
            store=Jobs(root)
            store.save(dict(store.all()[0],step=0,variants={"red":"1","blue":"2"}))
            a,b,_=store.all()
            store.save(dict(a,step=19,item="12"))
            store.save(dict(b,step=17))
            def versions():
                return {j["id"]:j["rev"] for j in store.all()}
            old=versions()
            with self.assertRaises(ValueError):
                store.remove(key,old)
            store.save(dict(store.all()[1],step=6))
            with self.assertRaises(ValueError):
                store.remove(key,old)
            store.remove(key,versions())
            store.db.close()
            store=Jobs(root)
            self.assertEqual(store.all(),[])
            self.assertEqual(store.archived()[0]["item"],"12")
            self.assertNotEqual(create("b"),key)
            store.sync()
            self.assertEqual(len(store.all()),1)
            store.db.close()
