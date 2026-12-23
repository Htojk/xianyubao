import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from xianyubao.adapters.photos import prepare


class Photos(unittest.TestCase):
    def test_prepare(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                prepare("", None, root)
            names = []
            for i in range(12):
                p = root / f"{i}.png"
                Image.new("RGB",(200,200),(i*20,0,0)).save(p)
                names.append(str(p))
            images = prepare("\n".join([names[0]]+names), None, root/"out")
            self.assertEqual(len(images), 9)
            self.assertEqual(prepare(names[0], None,root/"out"),images[:1])
