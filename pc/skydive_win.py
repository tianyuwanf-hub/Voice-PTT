"""Windows user-side controls for the Skydive entry in the Start menu.
No inspection of chat contents, no screen capture and no process termination.
Nothing runs on import. Only called upon an explicit physical B triple-click
in the enabled receiver mode.
"""
import ctypes as C
from ctypes import wintypes as W
import os,time

FAMILY='OpenAI.Codex_2p2nqsd0c76g0'
APPID=FAMILY+'!Skydive'
STANDALONE=r'\app\resources\skydive\skydive.exe'

def activate(shortcut):
    try:
        os.startfile('shell:AppsFolder\\'+APPID)
        return '已向 Windows 请求打开 Skydive。首次语音仍需在应用里授权并接通。'
    except OSError:
        if shortcut():
            return '开始菜单入口不可用，已尝试 Ctrl+Shift+Space 唤起 Skydive。'
        return 'Skydive 未唤起。请检查安装和快捷键，松开组合键后重试。'

def dedicated(family,path):
    # The shared ChatGPT.exe hosts the chat app too. Never close that process
    # or any of its windows based on a caption or display name.
    return family==FAMILY and path.replace('/','\\').lower().endswith(STANDALONE)

def escape_pair(hwnd,foreground,blocked,dispatch):
    if not hwnd or blocked() or foreground()!=hwnd:return False
    return dispatch()

def _close_dedicated_windows(u):
    """Only a distinct, package-verified Skydive.exe may receive WM_CLOSE."""
    k=C.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.argtypes=(W.DWORD,W.BOOL,W.DWORD);k.OpenProcess.restype=W.HANDLE
    k.CloseHandle.argtypes=(W.HANDLE,)
    k.QueryFullProcessImageNameW.argtypes=(W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
    k.GetPackageFamilyName.argtypes=(W.HANDLE,C.POINTER(W.UINT),W.LPWSTR)
    u.GetWindowThreadProcessId.argtypes=(W.HWND,C.POINTER(W.DWORD))
    u.IsWindowVisible.argtypes=(W.HWND,)
    u.PostMessageW.argtypes=(W.HWND,W.UINT,W.WPARAM,W.LPARAM)
    callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    u.EnumWindows.argtypes=(callback,W.LPARAM)
    matches=[]
    @callback
    def check(hwnd,_):
        if not u.IsWindowVisible(hwnd):return True
        pid=W.DWORD();u.GetWindowThreadProcessId(hwnd,C.byref(pid))
        if not pid.value:return True
        handle=k.OpenProcess(0x1000,False,pid.value)
        if not handle:return True
        try:
            n=W.UINT(160);family=C.create_unicode_buffer(n.value)
            if k.GetPackageFamilyName(handle,C.byref(n),family)!=0 or family.value!=FAMILY:return True
            length=W.DWORD(2048);path=C.create_unicode_buffer(length.value)
            if not k.QueryFullProcessImageNameW(handle,0,path,C.byref(length)):return True
            if dedicated(family.value,path.value):matches.append((hwnd,pid.value))
        finally:k.CloseHandle(handle)
        return True
    u.EnumWindows(check,0)
    if len(matches)!=1:return False
    hwnd,pid=matches[0]
    current=W.DWORD();u.GetWindowThreadProcessId(hwnd,C.byref(current))
    return bool(current.value==pid and u.IsWindowVisible(hwnd) and u.PostMessageW(hwnd,0x10,0,0))

def stop(blocked,dispatch):
    """Keep Esc out of the user's draft. Use a non-editable window we own.
       Foreground activation is intentionally not forced. If Windows declines,
       no global keystrokes are sent. Local receiver muting has already happened.
    """
    u=C.WinDLL('user32',use_last_error=True)
    u.GetForegroundWindow.restype=W.HWND
    u.CreateWindowExW.restype=W.HWND
    u.CreateWindowExW.argtypes=(W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,
                               W.HWND,W.HMENU,W.HINSTANCE,W.LPVOID)
    for method in (u.DestroyWindow,u.SetForegroundWindow,u.UpdateWindow):
        method.argtypes=(W.HWND,)
    u.ShowWindow.argtypes=(W.HWND,C.c_int)
    fail='接收器 B 已静音。未能安全发送停止快捷键，请在 Skydive 里点停止。'
    if blocked():return fail
    width,height=318,54
    x=max(0,(u.GetSystemMetrics(0)-width)//2);y=max(0,u.GetSystemMetrics(1)-height-100)
    # A private non-text control is the only permitted Esc destination.
    h=u.CreateWindowExW(0x88,'STATIC','PTT60   ·   正在请求停止 Skydive',
                        0x80800201,x,y,width,height,None,None,None,None)
    if not h:return fail
    try:
        u.ShowWindow(h,5);u.SetForegroundWindow(h);u.UpdateWindow(h)
        if not escape_pair(h,u.GetForegroundWindow,blocked,dispatch):return fail
        # Let the keyboard events reach this non-editable control before destruction.
        msg=W.MSG()
        until=time.monotonic()+.15
        u.PeekMessageW.argtypes=(C.POINTER(W.MSG),W.HWND,W.UINT,W.UINT,W.UINT)
        while time.monotonic()<until:
            while u.PeekMessageW(C.byref(msg),h,0,0,1):
                if not 0x100<=msg.message<=0x109:
                    u.DispatchMessageW(C.byref(msg))
            time.sleep(.005)
    finally:
        u.DestroyWindow(h)
    closed=_close_dedicated_windows(u)
    return ('B 已静音，已请求停止任务和关闭独立窗口。' if closed else
            'B 已静音，已请求停止任务。共享主窗口保持打开。')+'请以 Skydive 实际状态为准。'
