import unittest
from unittest.mock import Mock
from xianyubao.adapters.browser import Browser


class SessionTest(unittest.TestCase):
    def test_limit(self):
        waits = []
        b = Browser(None, lambda: 10, waits.append)
        b.action(lambda: 1)
        b.action(lambda: 2)
        self.assertEqual(waits, [3, 3])
        page = Mock(url="https://detail.1688.com/offer/123.html")
        b.pages[page.url] = page
        page.title.return_value = "商品"
        page.is_closed.return_value = False
        body = page.locator.return_value.inner_text
        body.return_value = "访问过于频繁"
        with self.assertRaises(ValueError):
            b.session(page.url, True)
        with self.assertRaises(ValueError):
            b.action(lambda: 1)
        body.return_value = "登录\n商品详情"
        with self.assertRaises(ValueError):
            b.session(page.url, True)
        body.return_value = "商品详情"
        self.assertTrue(b.session(page.url, True))
        page.is_closed.return_value = True
        with self.assertRaises(ValueError):
            b.session(page.url, True)
