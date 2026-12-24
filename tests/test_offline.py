"""Host regression tests. Mock all generated keys and all flash operations."""
from pathlib import Path
import sys, tempfile, unittest, struct, zlib, random, os, io, contextlib
from unittest.mock import Mock,patch
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'tools'),str(root/'pc')]
from stream import (Capture,Parser,Event,START,END,READY,PCM,ABORT,
                    DICTATE,CHAT,SKY,SKY_WAIT,NBYTES)
from voice import show_result, to_16k, capture_rate
from pair import Board,create,check,mac_bytes,PAIR_ADDR
import flash

def parts(data):
    rng=random.Random(61)
    while data:
        n=rng.randint(1,117)
        yield data[:n]
        data=data[n:]

def decode(data):
    p=Parser()
    events=[e for b in parts(data) for e in p.feed(b)]
    assert not p.errors and not p.buf
    return events

class Codec(unittest.TestCase):
    def test_fragments(self):
        frames=[Event(0,0,READY,4),Event(17,0,START,DICTATE),
                Event(17,1,PCM,DICTATE,b'PT60'*40),Event(17,2,END,DICTATE)]
        raw=b''.join(e.pack() for e in frames)
        self.assertEqual(decode(raw),frames)
        for j in range(1,len(raw)):
            p=Parser()
            self.assertEqual(list(p.feed(raw[:j]))+list(p.feed(raw[j:])),frames)
    def test_resync(self):
        broken=bytearray(Event(3,1,PCM,DICTATE,bytes(NBYTES)).pack()); broken[30]=33
        bad=Event(3,2,PCM,SKY,bytes(NBYTES)).pack()
        ready=Event(0,0,READY,7)
        p=Parser()
        self.assertEqual(list(p.feed(b'junk'+broken+bad+ready.pack())),[ready])
        self.assertGreaterEqual(p.errors,2)
    def test_usb_capture(self):
        data=(root/'validation'/'usb_sim.bin').read_bytes()
        es=decode(data)
        self.assertEqual(es[0],Event(0,0,READY,4))
        self.assertEqual([e.pcm for e in es if e.kind==PCM],[b'M\0'*80]*4)
        self.assertIn(Event(2,3,ABORT,CHAT),es)
        self.assertIn(Event(3,0,START,SKY),es)
        self.assertIn(Event(6,0,START,SKY_WAIT),es)
        self.assertIn(Event(7,1,ABORT,DICTATE),es)
    def utterance(self,omit=(),final=END):
        s=Capture()
        s.on(Event(12,0,START,DICTATE),0)
        for i in range(1,81):
            if i not in omit:s.on(Event(12,i,PCM,DICTATE,bytes([i])*160),i*.005)
        self.assertIsNone(s.on(Event(12,80,PCM,DICTATE,bytes(160)),.402))
        return s,s.on(Event(12,81,final,DICTATE),.406)
    def test_short_gaps_and_replay(self):
        s,(token,pcm)=self.utterance([3,15])
        self.assertEqual(len(pcm),80*NBYTES)
        self.assertEqual(pcm[320:480],bytes(160))
        self.assertEqual(pcm[480:640],bytes([4])*160)
        self.assertEqual(token,s.generation)
        self.assertIsNone(s.on(Event(12,81,END,DICTATE),.5))
    def test_drop(self):
        self.assertIsNone(self.utterance(range(20,34))[1])
        self.assertIsNone(self.utterance(final=ABORT)[1])
        s=Capture(); s.on(Event(5,0,START,DICTATE),0)
        self.assertTrue(s.expire(.451)); self.assertFalse(s.expire(.6))
        self.assertIsNone(s.on(Event(5,41,END,DICTATE),.7))
    def test_interrupt(self):
        for mode in (SKY,SKY_WAIT,CHAT):
            s=Capture()
            s.on(Event(7,0,START,DICTATE),0)
            for i in range(1,45):s.on(Event(7,i,PCM,DICTATE,b'a'*160),.001*i)
            s.on(Event(8,0,START,mode),.13)
            self.assertIsNone(s.on(Event(7,45,END,DICTATE),.14))
            self.assertFalse(s.payload)
            s,(t,pcm)=self.utterance()
            s.on(Event(9,0,START,mode),.5)
            job,api=Mock(),Mock()
            self.assertEqual(show_result(job,t,'anchor',s,api,True),'已取消')
            job.result.assert_not_called();api.type_here.assert_not_called()
    def test_preview(self):
        s=Capture();job,api=Mock(),Mock()
        job.result.return_value='你好'
        self.assertIn('你好',show_result(job,s.generation,None,s,api,False))
        api.type_here.assert_not_called()
    def test_audio_fallback(self):
        import numpy as np
        for rate in (16000,44100,48000,96000):
            t=np.arange(rate)/rate
            raw=lambda f:(10000*np.sin(2*np.pi*f*t)).astype('<i2').tobytes()
            y=np.frombuffer(to_16k(raw(400),rate),'<i2')
            self.assertEqual(len(y),16000)
            self.assertLess(np.std(y.astype(float)-10000*np.sin(2*np.pi*400*np.arange(16000)/16000)),15)
            if rate>16000:
                self.assertLess(np.std(np.frombuffer(to_16k(raw(12000),rate),'<i2')[50:-50]),22)
        sd=Mock();sd.PortAudioError=RuntimeError;sd.check_input_settings.side_effect=[RuntimeError(),None]
        sd.query_devices.return_value={'default_samplerate':48000.0}
        self.assertEqual(capture_rate(sd),48000)
    @unittest.skipUnless(os.name=='nt','Windows target')
    def test_insert_mock(self):
        import win_input as w
        target=(20,22,0,0,0,100)
        with patch.object(w,'snapshot',return_value=target) as snapshot,\
             patch.object(w,'_modifiers',return_value=False) as mod,\
             patch.object(w,'pressed',return_value=False),\
             patch.object(w,'_send',return_value=True) as send:
            self.assertTrue(w.type_here(target,'你\n好\t🙂'))
            events=send.call_args[0][0]
            units=[e.payload.key.scan for e in events[::2]]
            self.assertTrue(all(e.payload.key.vk==0 for e in events))
            self.assertEqual(b''.join(struct.pack('<H',i) for i in units).decode('utf-16le'),'你 好 🙂')
            self.assertTrue(all(e.payload.key.flags==(4 if i%2==0 else 6) for i,e in enumerate(events)))
            send.reset_mock();snapshot.return_value=target[:-1]+(101,)
            self.assertFalse(w.type_here(target,'不要写入'))
            snapshot.return_value=target;mod.return_value=True
            self.assertFalse(w.type_here(target,'不要写入'));self.assertFalse(w.call_skydive())
            send.assert_not_called()
            mod.return_value=False;self.assertTrue(w.call_skydive())
            self.assertEqual([e.payload.key.vk for e in send.call_args[0][0]],[17,16,32,32,16,17])

class Flash(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tx=Board('s3',mac_bytes('02:44:22:11:00:01'))
        self.rx=Board('s2',mac_bytes('02:44:22:11:00:02'))
        self.path=create(self.tx,self.rx,parent=self.temp.name)
    def test_layout(self):
        self.assertEqual(check(self.path),{'tx':self.tx,'rx':self.rx})
        t,r=[(self.path/name).read_bytes() for name in ('tx.bin','rx.bin')]
        self.assertEqual(len(t),4096)
        self.assertEqual(t[:8],b'PTK1\x01\x01\x01\x00')
        self.assertEqual(r[:8],b'PTK1\x01\x02\x01\x00')
        self.assertEqual(t[8:20],self.tx.mac+self.rx.mac)
        self.assertEqual(r[8:20],self.rx.mac+self.tx.mac)
        self.assertEqual(t[20:52],r[20:52])
        self.assertEqual(zlib.crc32(t[:52]),int.from_bytes(t[52:56],'little'))
        self.assertEqual(t[56:],bytes([255])*(4096-56))
        other=create(self.tx,self.rx,parent=self.temp.name)
        self.assertNotEqual((other/'tx.bin').read_bytes()[20:52],t[20:52])
    def test_bad_pair(self):
        with self.assertRaises(ValueError):create(self.tx,self.tx,parent=self.temp.name)
        with self.assertRaises(ValueError):create(self.rx,self.tx,parent=self.temp.name)
        with self.assertRaises(ValueError):create(self.tx,self.rx,12,self.temp.name)
        for addr in ('00:00:00:00:00:00','ff'*6,'abc','aa:bb:cc'):
            with self.assertRaises(ValueError):mac_bytes(addr)
        raw=bytearray((self.path/'rx.bin').read_bytes())
        raw[26]^=1
        (self.path/'rx.bin').write_bytes(raw)
        with self.assertRaises(ValueError):check(self.path)
    def test_targets(self):
        for chip,offset in [('s2',4096),('s3',0)]:
            rx=Board(chip,self.rx.mac)
            path=create(self.tx,rx,parent=self.temp.name)
            for role,device,base in [('tx',self.tx,0),('rx',rx,offset)]:
                p=flash.plan(path,role,device,False)
                self.assertEqual([x for x,_ in p],[base,0x8000,0x10000,PAIR_ADDR])
                self.assertEqual(p[2][1].parent.name,(role+'_'+device.chip).upper())
                self.assertEqual(flash.plan(path,role,device,True),[p[2]])
            with self.assertRaises(ValueError):flash.plan(path,'tx',rx,False)
    def test_write_guard(self):
        dev=Mock(CHIP_NAME='ESP32-S2',secure_download_mode=False)
        dev.get_secure_boot_enabled.return_value=False
        dev.get_flash_encryption_enabled.return_value=False
        dev.read_mac.return_value=self.rx.mac
        with patch.object(flash.esptool,'main') as send,patch.object(flash.esptool,'detect_flash_size',return_value='4MB') as size,contextlib.redirect_stdout(io.StringIO()):
            def call(answer,upgrade=False):
                flash.write_board(self.path,'rx',dev,self.rx,upgrade,ask=lambda _:answer)
            with self.assertRaises(ValueError):call('')
            size.return_value='2MB'
            with self.assertRaises(ValueError):call('0002')
            send.assert_not_called()
            size.return_value='4MB'
            call('0002')
            self.assertEqual(send.call_args.kwargs['esp'],dev)
            self.assertEqual(send.call_args.args[0][-2],'0x310000')
            call('0002',True)
            self.assertEqual(send.call_args.args[0][-2],'0x10000')
            self.assertNotIn('0x310000',send.call_args.args[0])
            dev.get_secure_boot_enabled.return_value=True
            with self.assertRaises(ValueError):call('0002',True)
            self.assertEqual(send.call_count,2)

if __name__=='__main__':unittest.main(verbosity=2)
