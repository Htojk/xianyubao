import unittest
from xianyubao.domain.copy import compose, review


class Copy(unittest.TestCase):
    def test_existing_draft(self):
        j = dict(title="印章",variant="红",prices={"1":1690})
        text = compose(j)
        self.assertIn("16.9元", text)
        j["draft"] = text.replace("16.9元", "16.90元")
        self.assertEqual(review(j,j["draft"]),text)

    def test_price(self):
        j = dict(title="印章",variant="红",prices={"1":1650})
        text = compose(j)
        self.assertEqual(review(j,text),text)
        with self.assertRaises(ValueError):
            review(j,text.replace("16.50","1.00"))
