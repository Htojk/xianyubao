from unittest import TestCase
from xianyubao.domain.materials import select


class Materials(TestCase):
    def setUp(self):
        self.members=[dict(spec=str(i)) for i in range(10)]
        self.specs={str(i):f"https://img.example/{i}.jpg_sum.jpg" for i in range(10)}
        self.promos=[f"https://img.example/extra{i}.jpg" for i in range(8)]
        self.gallery=[url.replace("_sum.jpg","_.webp") for url in self.specs.values()]
        self.snap=dict(gallery=self.gallery+self.promos,spec_images=self.specs)

    def test_group(self):
        for count in (2,8,10):
            assets,note=select(self.snap,self.members[:count])
            self.assertEqual(note,[])
            self.assertEqual([a["url"] for a in assets],self.gallery[:count]+self.promos[:1])
            self.assertEqual(assets[-1]["role"],"宣传图")

    def test_single(self):
        for count in (0,2,3,4,5,7):
            self.snap.update(gallery=self.gallery+self.promos[:count]*2)
            assets,note=select(self.snap,self.members[4:5])
            self.assertEqual(bool(note),count<3)
            self.assertEqual([a["url"] for a in assets],self.gallery[4:5]+self.promos[:min(count,5)])

    def test_no_cross_group_cover(self):
        assets,note=select(self.snap,[dict(spec="未采集")])
        self.assertFalse(assets[0]["url"])
        self.assertIn("缺少规格图",note[0])
        snap=dict(spec_images=self.specs,photos=["不明来源"])
        assets,note=select(snap,self.members[:1])
        self.assertEqual(len(assets),1)
        self.assertTrue(note)
