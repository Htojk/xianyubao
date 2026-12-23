from unittest import TestCase
from unittest.mock import Mock

from xianyubao.adapters.browser import Browser


class LoginTests(TestCase):
    def test_open_and_focus_login_without_task(self):
        b = Browser(None)
        b.open = Mock()
        b.login()
        b.open.assert_called_once_with("https://login.1688.com/member/signin.htm")
        page = b.open.return_value
        page.url = "https://login.taobao.com/"
        page.is_closed.return_value = False
        b.login()
        self.assertEqual(b.open.call_count, 1)
        self.assertEqual(page.bring_to_front.call_count, 2)

    def test_validation_keeps_page(self):
        b = Browser(None)
        b.blocked = True
        b.open = Mock()
        with self.assertRaises(ValueError):
            b.login()
        b.open.assert_not_called()

    def test_reopen_after_home_redirect(self):
        b = Browser(None)
        b.open = Mock()
        b.login()
        b.open.return_value.url = "https://www.1688.com/"
        b.open.return_value.is_closed.return_value = False
        b.login()
        self.assertEqual(b.open.call_count, 2)
