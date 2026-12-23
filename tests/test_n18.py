from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from xianyubao.adapters.jobs import Jobs


class Mapping(TestCase):
    def test_conflict(self):
        with TemporaryDirectory() as tmp:
            jobs=Jobs(Path(tmp))
            for key in ["a","b"]:
                jobs.add(dict(id=key,step=18,item="1"))
            jobs.db.commit()
            a,b=jobs.all()
            jobs.save(dict(a,step=19))
            with self.assertRaises(ValueError):
                jobs.save(dict(b,step=19))
            self.assertEqual(len([j for j in jobs.all() if j["step"]==19]),1)
            jobs.db.close()
