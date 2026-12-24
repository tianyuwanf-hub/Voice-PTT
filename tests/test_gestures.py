"""Offline V2 regression tests. Only simulated Windows actions."""
from pathlib import Path
import os,sys,unittest
from types import SimpleNamespace
from concurrent.futures import Future
from unittest.mock import patch,Mock
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'pc'))
from voice import Receiver
from stream import (Capture,Parser,Event,START,PCM,END,ABORT,READY,DICTATE,CHAT,SKY,SKY_WAIT,
                    A_TAP,B_TRIPLE,A_TOUCH,B_TOUCH)
from controls import SendOnce,Controls
import skydive_win as sky

class Inline:
    def submit(self,fn,*args):
        f=Future();f.set_result(fn(*args));return f

class Word:
    def __init__(self):self.bytecount=0
    def decode(self,pcm):
        self.bytecount+=len(pcm)
        return '例句'

class Rig(unittest.TestCase):
    def setUp(self):
        self.api=Mock()
        self.home=(1,2,3,0,40,200)
        self.api.snapshot.return_value=self.home
        self.api.type_here.return_value=True
        self.api.enter_here.return_value=True
        self.api.open_skydive.return_value='open'
        self.api.stop_skydive.return_value='stop'
        self.args=SimpleNamespace(insert=True,wake=True)
        self.m=Word();self.out=[];self.t=0
        self.r=Receiver(self.args,self.m,self.api,Inline(),self.out.append)
        self.r.on(Event(0,0,READY,4),0)
    def event(self,kind,sid=100,seq=0,route=DICTATE,wait=.005):
        self.t+=wait
        e=Event(sid,seq,kind,route,b'0'*160 if kind==PCM else b'')
        self.r.on(e,self.t)
    def phrase(self,n=60,end=END,commit=True):
        self.event(START)
        for i in range(1,n+1):self.event(PCM,seq=i&65535)
        self.event(end,seq=(n+1)&65535)
        if commit:self.r.poll(self.t)
    def send(self,sid=111):
        self.event(A_TOUCH,sid)
        self.event(A_TAP,sid,wait=.36)
    def test_release_and_one_send(self):
        self.phrase();self.api.type_here.assert_called_once_with(self.home,'例句')
        self.api.enter_here.assert_not_called()
        self.send();self.api.enter_here.assert_called_once_with(self.home)
        self.send(112);self.send(111)
        self.assertEqual(self.api.enter_here.call_count,1)
    def test_focus_lost(self):
        self.phrase()
        self.api.snapshot.return_value=self.home[:-1]+(500,)
        self.send()
        self.api.snapshot.return_value=self.home;self.send(112)
        self.api.enter_here.assert_not_called()
    def test_early_tap(self):
        self.phrase(commit=False);self.event(A_TOUCH,99)
        self.r.poll(self.t)
        self.event(A_TAP,99,wait=.33)
        self.api.enter_here.assert_not_called()
    def test_stale_or_missing_touch(self):
        self.phrase();self.event(A_TAP,80)
        self.api.enter_here.assert_not_called()
        self.phrase();self.event(A_TOUCH,1000);self.event(A_TAP,1000,wait=1.2)
        self.api.enter_here.assert_not_called()
        self.phrase();self.event(A_TOUCH,1001);self.event(A_TAP,999,wait=.32)
        self.api.enter_here.assert_not_called()
    def test_no_insert_no_send(self):
        self.api.type_here.return_value=False
        self.phrase();self.send()
        self.api.enter_here.assert_not_called()
    def test_b_cancels(self):
        self.phrase(commit=False);self.event(B_TOUCH,10,route=SKY_WAIT)
        self.r.poll(self.t);self.api.type_here.assert_not_called()
        self.phrase();self.event(B_TOUCH,11,route=SKY);self.send()
        self.api.enter_here.assert_not_called()
        self.api.open_skydive.assert_not_called()
    def test_voice_no_typing(self):
        self.event(START,200,route=CHAT);self.event(END,200,1,CHAT)
        self.event(START,201,route=SKY);self.event(END,201,1,SKY)
        self.event(START,202,route=SKY_WAIT);self.event(END,202,1,SKY_WAIT)
        self.send()
        self.api.type_here.assert_not_called();self.api.enter_here.assert_not_called()
        self.api.open_skydive.assert_not_called()
    def test_triple_is_absolute_and_only_once(self):
        for sid,mode in [(9,SKY),(10,SKY_WAIT)]:
            for _ in range(3):self.event(B_TRIPLE,sid,route=mode)
        self.api.open_skydive.assert_called_once()
        self.api.stop_skydive.assert_called_once()
    def test_12_minutes_2_wraps(self):
        self.phrase(144000)
        self.assertEqual(self.m.bytecount,144000*160)
        self.api.type_here.assert_called_once()
        self.assertGreater(len(self.api.type_here.call_args.args[1]),60)
        self.api.enter_here.assert_not_called();self.send();self.api.enter_here.assert_called_once()
    def test_cancel_long(self):
        self.phrase(15000,ABORT)
        self.assertGreater(self.m.bytecount,0)
        self.api.type_here.assert_not_called();self.api.enter_here.assert_not_called()
        self.assertFalse(self.r.parts.jobs)
    def test_disconnect_and_reconnect(self):
        self.phrase();self.r.cancel();self.send()
        self.api.enter_here.assert_not_called()
        self.phrase(commit=False);self.r.cancel();self.r.poll(self.t)
        self.assertEqual(self.api.type_here.call_count,1)
    def test_preview_no_actions(self):
        self.r.controls=Controls(self.api,False,False);self.r.args.insert=False
        self.phrase();self.send();self.event(B_TRIPLE,213,route=SKY)
        self.assertIn('预览',self.out[1] if len(self.out)==2 else ' '.join(self.out))
        self.assertFalse(self.api.method_calls)
    def test_controller_trace(self):
        raw=(root/'validation/usb_sim.bin').read_bytes();p=Parser();events=list(p.feed(raw))
        self.assertEqual(p.errors,0);self.assertFalse(p.buf)
        self.assertEqual([e for e in events if e.kind==A_TAP],[Event(20,0,A_TAP,DICTATE)])
        self.assertEqual([e.route for e in events if e.kind==B_TRIPLE],[SKY,SKY_WAIT])
        self.assertEqual(events[-1],Event(0,0,READY,20))
        for e in events:self.r.on(e,0.5)
        self.api.open_skydive.assert_called_once();self.api.stop_skydive.assert_called_once()
        self.api.enter_here.assert_not_called()
    def test_simulated_launch_and_stop_guard(self):
        with patch.object(sky.os,'startfile',create=True) as launch:
            shortcut=Mock(return_value=True)
            sky.activate(shortcut)
            launch.assert_called_once_with('shell:AppsFolder\\'+sky.APPID)
            shortcut.assert_not_called()
            launch.side_effect=OSError('unavailable');sky.activate(shortcut)
            shortcut.assert_called_once()
        self.assertFalse(sky.dedicated(sky.FAMILY,'C:/app/ChatGPT.exe'))
        self.assertFalse(sky.dedicated('different','C:/app/resources/skydive/Skydive.exe'))
        self.assertTrue(sky.dedicated(sky.FAMILY,'C:/app/resources/skydive/Skydive.exe'))
        dispatch=Mock(return_value=True)
        self.assertFalse(sky.escape_pair(12,lambda:13,lambda:False,dispatch))
        self.assertFalse(sky.escape_pair(12,lambda:12,lambda:True,dispatch))
        dispatch.assert_not_called()
        self.assertTrue(sky.escape_pair(12,lambda:12,lambda:False,dispatch))
        dispatch.assert_called_once()
    @unittest.skipUnless(os.name=='nt','Windows target')
    def test_vk_enter_guard(self):
        import win_input as w
        with patch.object(w,'_send',return_value=True) as submit,patch.object(w,'_modifiers',return_value=False),patch.object(w,'pressed',return_value=False),patch.object(w,'snapshot',return_value=self.home):
            self.assertFalse(w.enter_here(None))
            self.assertFalse(w.enter_here(self.home[:2]))
            submit.assert_not_called()
            self.assertTrue(w.enter_here(self.home));submit.assert_called_once()
            items=submit.call_args.args[0]
            self.assertEqual([(it.payload.key.vk,it.payload.key.flags) for it in items],[(13,0),(13,2)])

if __name__=='__main__':unittest.main(verbosity=2)
