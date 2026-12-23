from unittest import TestCase
from unittest.mock import Mock
from xianyubao.adapters.browser import Browser


class Platforms(TestCase):
    def test_opens_login_only_once(self):
        browser = Browser(None,sleep=lambda _:None)
        browser.open=Mock()
        page=browser.open.return_value
        page.is_closed.return_value=False
        page.url="https://www.goofish.com/"
        page.title.return_value="闲鱼"
        page.locator.return_value.inner_text.return_value="登录"
        page.frames=[]
        page.get_by_text.return_value.first.is_visible.return_value=True
        browser.login_goofish()
        page.get_by_text.return_value.first.click.assert_called_once()
        self.assertIsNone(browser.login_page)

    def test_stop(self):
        browser=Browser(None)
        page=Mock(url="https://www.goofish.com/")
        page.title.return_value="闲鱼"
        page.locator.return_value.inner_text.return_value="非法访问"
        with self.assertRaises(ValueError):
            browser.check(page,"goofish.com")
        self.assertTrue(browser.blocked)
