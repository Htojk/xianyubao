from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xianyubao.adapters.jobs import Jobs


class Split(unittest.TestCase):
    def test_split(self):
        with TemporaryDirectory() as tmp:
            jobs = Jobs(Path(tmp))
            jobs.add(dict(id="p", step=5, variants={"red":"1","blue":"2"}))
            jobs.db.commit()
            j = dict(jobs.all()[0], step=0)
            jobs.save(j)
            with self.assertRaises(ValueError):
                jobs.save(j)
            self.assertEqual(len(jobs.all()), 3)
            jobs.db.close()
