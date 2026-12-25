from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image

from xianyubao.adapters.photos import draft_materials, prepare, upload_image
from xianyubao.adapters.thumbnails import cache


class UploadImages(TestCase):
    def test_cache_once_and_reuse_for_upload(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            url = "https://img.example.org/test.png"
            raw = BytesIO()
            Image.new("RGBA",(1000,600),(0,0,0,0)).save(raw,"PNG")
            image = Mock(headers={})
            image.body.return_value = raw.getvalue()
            page = Mock(offer_images={url:image})
            saved = cache(page,[url],root,gallery=True)
            self.assertEqual(cache(page,[url],root,gallery=True),saved)
            path, = (root/"gallery").iterdir()
            self.assertEqual(path.name,saved[url]+".jpg")
            snap = dict(gallery=[url],gallery_cache=saved,spec_images={"红":url})
            job = dict(snapshot=snap,members=[dict(spec="红")])
            self.assertEqual(draft_materials(job,root)["images"],[str(path)])
            self.assertEqual(prepare(str(path),None,root/"images"),[str(path)])
            for _ in range(2):
                content = upload_image(path)["buffer"]
                self.assertEqual(content,path.read_bytes())
                with Image.open(BytesIO(content)) as result:
                    self.assertEqual(result.size,(970,582))
                    self.assertEqual(result.getpixel((0,0)),(255,255,255))

    def test_existing_png_stays_usable_without_an_extra_file(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/("a"*64+".png")
            Image.new("RGB",(200,200)).save(path)
            original = path.read_bytes()
            for _ in range(2):
                with Image.open(BytesIO(upload_image(path)["buffer"])) as result:
                    self.assertEqual(result.size,(194,194))
            self.assertEqual(path.read_bytes(),original)
            self.assertEqual(list(path.parent.iterdir()),[path])
