"""Small Windows text input adapter. No clipboard or persistent hooks."""
import ctypes as C
from ctypes import wintypes as W

class GUI(C.Structure):
    _fields_ = [('size', W.DWORD),('flags', W.DWORD)] + [(name,W.HWND) for name in
        ('active','focus','capture','menu','move','caret')] + [('pos',W.RECT)]
class Last(C.Structure):
    _fields_ = [('size',W.UINT), ('tick',W.DWORD)]
class Key(C.Structure):
    _fields_ = [('vk',W.WORD), ('scan',W.WORD), ('flags',W.DWORD),
                ('time',W.DWORD), ('extra',C.c_size_t)]
class Mouse(C.Structure):
    _fields_ = [('dx',W.LONG), ('dy',W.LONG), ('data',W.DWORD),
                ('flags',W.DWORD), ('time',W.DWORD), ('extra',C.c_size_t)]
class Payload(C.Union):
    _fields_ = [('key',Key), ('mouse',Mouse)]
class Input(C.Structure):
    _fields_ = [('kind',W.DWORD), ('payload',Payload)]

user = C.WinDLL('user32', use_last_error=True)
user.GetForegroundWindow.restype = W.HWND
user.GetWindowLongW.argtypes = (W.HWND,C.c_int)
user.GetClassNameW.argtypes = (W.HWND,W.LPWSTR,C.c_int)
user.GetAsyncKeyState.argtypes = (C.c_int,)
user.GetAsyncKeyState.restype = C.c_short
user.GetGUIThreadInfo.argtypes = (W.DWORD,C.POINTER(GUI))
user.GetLastInputInfo.argtypes = (C.POINTER(Last),)
user.SendInput.argtypes = (W.UINT,C.POINTER(Input),C.c_int)
user.SendInput.restype = W.UINT

def snapshot():
    """No window titles, text or key history collected."""
    hwnd = user.GetForegroundWindow()
    gi, li = GUI(C.sizeof(GUI)), Last(C.sizeof(Last))
    if not hwnd or not user.GetGUIThreadInfo(0,C.byref(gi)) or not gi.focus:
        return None
    if gi.flags & (2|4|8|16) or not user.GetLastInputInfo(C.byref(li)):
        return None
    cls=C.create_unicode_buffer(96)
    user.GetClassNameW(gi.focus,cls,len(cls))
    if 'edit' in cls.value.lower() and (user.GetWindowLongW(gi.focus,-16)&0x20):
        return None
    return (hwnd,gi.focus,gi.caret,gi.pos.left,gi.pos.top,li.tick)

def pressed(vk):
    return bool(user.GetAsyncKeyState(vk)&0x8000)

def _event(vk=0,unit=0,flags=0):
    return Input(1,Payload(key=Key(vk,unit,flags,0,0)))

def _send(items):
    arr=(Input*len(items))(*items)
    return user.SendInput(len(items),arr,C.sizeof(Input))==len(items)

def _modifiers():
    return any(pressed(v) for v in (16,17,18,91,92))

def type_here(at,text):
    # A single Unicode transaction, no Return or Tab. Avoid overwriting the clipboard.
    text=' '.join(''.join(' ' if ord(c)<32 or ord(c)==127 else c for c in text).split())
    if not text or not at or len(text)>4000:
        return False
    u=text.encode('utf-16le')
    items=[]
    for pos in range(0,len(u),2):
        unit=int.from_bytes(u[pos:pos+2],'little')
        items.extend((_event(unit=unit,flags=4),_event(unit=unit,flags=6)))
    if _modifiers() or snapshot()!=at:
        return False
    return _send(items)

def call_skydive():
    # Optional shortcut fallback, after an explicit B triple-click only.
    if _modifiers() or pressed(0x20):
        return False
    return _send([_event(vk=v) for v in (17,16,32)]+
                 [_event(vk=v,flags=2) for v in (32,16,17)])

def enter_here(at):
    if not at or _modifiers() or pressed(13) or snapshot()!=at:
        return False
    return _send([_event(vk=13),_event(vk=13,flags=2)])

def open_skydive():
    from skydive_win import activate
    return activate(call_skydive)

def stop_skydive():
    from skydive_win import stop
    def pair():
        return _send([_event(vk=27,flags=flag) for flag in (0,2,0,2)])
    return stop(lambda:_modifiers() or pressed(27),pair)

def reserve_f8():
    if not user.RegisterHotKey(None,60,0x4000,0x77):
        raise RuntimeError("F8 已被占用，请先退出其他占用 F8 的程序。")

def f8_event():
    msg=W.MSG()
    return bool(user.PeekMessageW(C.byref(msg),None,0x312,0x312,1) and msg.wParam==60)

def free_f8():
    user.UnregisterHotKey(None,60)
