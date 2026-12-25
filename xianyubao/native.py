"""Windows-only bridge for the application's dedicated Chromium window."""
import ctypes as c
from ctypes import wintypes as w

u=c.WinDLL("user32",use_last_error=True)
callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)


def api(name,result,*args):
    fn=getattr(u,name)
    fn.restype=result
    fn.argtypes=args
    return fn


parent=api("SetParent",w.HWND,w.HWND,w.HWND)
style=api("GetWindowLongW",w.LONG,w.HWND,c.c_int)
set_style=api("SetWindowLongW",w.LONG,w.HWND,c.c_int,w.LONG)
position=api("SetWindowPos",w.BOOL,w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT)
rect=api("GetClientRect",w.BOOL,w.HWND,c.POINTER(w.RECT))
pid=api("GetWindowThreadProcessId",w.DWORD,w.HWND,c.POINTER(w.DWORD))
title=api("GetWindowTextW",c.c_int,w.HWND,w.LPWSTR,c.c_int)
enum=api("EnumWindows",w.BOOL,callback,w.LPARAM)
foreground=api("GetForegroundWindow",w.HWND)
root=api("GetAncestor",w.HWND,w.HWND,w.UINT)
get_focus=api("GetFocus",w.HWND)
set_focus=api("SetFocus",w.HWND,w.HWND)
is_child=api("IsChild",w.BOOL,w.HWND,w.HWND)


def child_pressed(message):
    msg=w.MSG.from_address(int(message))
    # WM_PARENTNOTIFY carries the child's mouse message in the low word.
    return msg.message==0x0210 and (msg.wParam & 0xffff) in (0x0201,0x0204,0x0207,0x0246)


def identify(page):
    from uuid import uuid4
    token="Xianyubao-"+uuid4().hex
    found=[]
    @callback
    def visit(hwnd,_):
        buf=c.create_unicode_buffer(256)
        if title(hwnd,buf,len(buf)) and buf.value.startswith(token):
            found.append(hwnd)
            return False
        return True

    page.evaluate("s=>{document.title=s}",token)
    try:
        for _ in range(15):
            page.wait_for_timeout(80)
            enum(visit,0)
            if found:
                return found[0]
        return 0
    finally:
        page.evaluate("document.title=''")


def owner(hwnd):
    value=w.DWORD()
    pid(hwnd,c.byref(value))
    return value.value


class Window:
    def caption(self):
        buf=c.create_unicode_buffer(2048)
        if self.valid():
            title(self.hwnd,buf,len(buf))
        return buf.value

    def __init__(self,hwnd):
        self.hwnd=hwnd
        self.pid=owner(hwnd)
        self.original=style(hwnd,-16)
        self.host=None

    def valid(self):
        return self.pid and owner(self.hwnd)==self.pid

    def focus(self):
        if not self.host or not self.valid() or foreground()!=root(self.host,2):
            return
        current=get_focus()
        if current!=self.hwnd and not is_child(self.hwnd,current):
            set_focus(self.hwnd)

    def embed(self,host):
        # Remove the top-level frame, retaining Chromium's own tabs and toolbar.
        set_style(self.hwnd,-16,(self.original & ~0x80CF0000) | 0x40000000)
        c.set_last_error(0)
        if not parent(self.hwnd,host) and c.get_last_error():
            return False
        self.host=host
        self.fit()
        return True

    def fit(self):
        bounds=w.RECT()
        if self.host and rect(self.host,c.byref(bounds)):
            position(self.hwnd,None,0,0,bounds.right,bounds.bottom,0x74)

    def release(self):
        if self.host:
            parent(self.hwnd,None)
        self.host=None
        set_style(self.hwnd,-16,self.original)
        position(self.hwnd,None,60,60,1100,760,0x64)
