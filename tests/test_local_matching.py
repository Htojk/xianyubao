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

    def test_single_offer_keeps_distinct_gallery_views_in_order(self):
        self.snap.update(specs=["红"],spec_images={"红":"r"})
        self.picture("duplicate","red")
        for color in ("green","yellow","orange","black","purple","pink"):
            self.picture(color,color)
        self.snap["gallery"].remove("r")
        self.snap["gallery"].append("r")
        self.assertEqual(self.selected(),["r","b","green","yellow","orange","black"])

    def test_single_offer_without_spec_uses_carousel(self):
        self.snap.update(specs=["红"],spec_images={})
        self.picture("copy","blue",size=400)
        self.picture("detail","green")
        result=draft_materials(self.job,self.root)
        photos=[a for a in result["materials"] if a.get("path")]
        self.assertEqual([a["url"] for a in photos],["r","b","detail"])
        self.assertEqual(photos[0]["role"],"商品主图")

    def test_single_group_from_multi_offer_keeps_guard_even_without_other_image(self):
        self.snap.update(specs=["红","蓝"],spec_images={"红":"r"})
        self.assertEqual(self.selected(),["r"])

    def test_single_offer_with_one_distinct_image(self):
        self.snap.update(specs=["红"],spec_images={"红":"r"},gallery=["r"])
        self.picture("copy","red")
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

    def test_manual_local_cover_and_sku_preserved(self):
        from xianyubao.adapters.photo_edit import edited
        job=dict(self.job,**draft_materials(self.job,self.root))
        local=self.root/"new.png"
        Image.new("RGB",(400,200),"red").save(local)
        selection=[dict(path=str(local),local=True)]
        result=edited(job,self.root,selection)
        cover,=result["photo_order"]
        with Image.open(cover) as im:
            self.assertEqual(im.size,(388,194))
        self.assertEqual(result["materials"][0],job["materials"][0])
        self.assertEqual(result["images"],[cover])
        with self.assertRaises(ValueError):
            edited(job,self.root,selection*2)
        with self.assertRaises(ValueError):
            edited(job,self.root,[])

    def test_manual_changes_rejected_on_stale_or_filled_drafts(self):
        from unittest.mock import Mock
        from xianyubao.workflow.agent import Agent
        jobs=Mock()
        jobs.all.return_value=[dict(self.job,id="x",rev=3,step=10,seller={"status":"已填写"})]
        agent=Agent(jobs,None,None)
        for rev in (2,3):
            with self.assertRaises(ValueError):
                agent.run("x",dict(action="match_photos",rev=rev))
        jobs.save.assert_not_called()
