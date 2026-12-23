from pathlib import Path
from unittest import TestCase
from tempfile import TemporaryDirectory
from xianyubao.adapters.jobs import Jobs


class Attempt(TestCase):
    def test_once(self):
        with TemporaryDirectory() as tmp:
            jobs=Jobs(Path(tmp))
            jobs.add(dict(id="a",step=14,source="1",sku="2"))
            jobs.db.commit()
            data=dict(jobs.all()[0],step=15,attempt="x")
            jobs.save(data)
            with self.assertRaises(ValueError):
                jobs.save(data)
            self.assertEqual(len(jobs.all()),1)
            jobs.db.close()
