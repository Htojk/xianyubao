from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from PIL import Image,ImageDraw
from xianyubao.adapters.photos import draft_materials


class LocalMatching(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        (self.root/"gallery").mkdir()
        self.snap=dict(spec_images={"红":"r","蓝":"b"},gallery=[],gallery_cache={})
        self.job=dict(snapshot=self.snap,members=[dict(spec="红")])
        self.picture("r","red")
        self.picture("b","blue",size=400)

    def picture(self,url,color,size=200):
        self.snap["gallery"].append(url)
        key=f"{len(self.snap['gallery']):064x}"
        self.snap["gallery_cache"][url]=key
        im=Image.new("RGB",(size,size),"white")
        ImageDraw.Draw(im).rectangle((size//4,size//4,3*size//4,3*size//4),fill=color)
        im.save(self.root/"gallery"/(key+".png"))

    def selected(self):
        result=draft_materials(self.job,self.root)
        self.assertEqual(result["photo_order"],result["images"])
        return [a["url"] for a in result["materials"] if a.get("path")]

    def test_wrong_color_and_duplicate_leave_one(self):
        self.picture("other","#1010ff")
        self.picture("same","red")
        self.assertEqual(self.selected(),["r"])

    def test_competition(self):
        self.picture("extra","#ea0000")
        self.picture("copy","#ea0000")
        self.assertEqual(self.selected(),["r","extra"])
        self.picture("b2","#e90000")
        self.snap["spec_images"]["蓝"]="b2"
        self.assertEqual(self.selected(),["r"])

    def test_best_group_spec_first(self):
        self.job["members"].append(dict(spec="蓝"))
        self.assertEqual(self.selected(),["b","r"])

    def test_no_reference_multiple_specs(self):
        self.snap["spec_images"]["红"]=""
        self.assertEqual(self.selected(),[])
