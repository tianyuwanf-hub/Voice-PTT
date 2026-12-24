"""Decode only PTT60 packets. No global microphone access or keystrokes here."""
import struct
import zlib
from dataclasses import dataclass

START, PCM, END, ABORT, READY = range(1, 6)
DICTATE, CHAT, SKY, SKY_WAIT = range(3, 7)
A_TAP, B_TRIPLE, A_TOUCH, B_TOUCH = range(6,10)
CONTROLS=(A_TAP,B_TRIPLE,A_TOUCH,B_TOUCH)
MAGIC = b"PT60"
HEADER = struct.Struct("<4sIHBB")
CRC = struct.Struct("<I")
SAMPLES = 80
NBYTES = SAMPLES * 2
SEGMENT_BYTES=22*32000  # seek a quiet boundary after 18s

@dataclass(frozen=True)
class Event:
    sid: int
    seq: int
    kind: int
    route: int
    pcm: bytes = b""

    def pack(self):
        p = HEADER.pack(MAGIC, self.sid, self.seq, self.kind, self.route) + self.pcm
        return p + CRC.pack(zlib.crc32(p))

class Parser:
    def __init__(self):
        self.buf = bytearray()
        self.errors = 0

    def feed(self, data):
        b = self.buf
        b.extend(data)
        while len(b) >= HEADER.size:
            where = b.find(MAGIC)
            if where == -1:
                del b[:-3]
                return
            if where:
                del b[:where]
                if len(b) < HEADER.size:
                    return
            _, sid, seq, kind, route = HEADER.unpack_from(b)
            if kind == READY:
                valid = sid==0 and seq==0 and route<24
            elif kind in CONTROLS:
                valid = (sid!=0 and seq==0 and
                         ((kind in (A_TAP,A_TOUCH) and route==DICTATE) or
                          (kind in (B_TRIPLE,B_TOUCH) and route in (SKY,SKY_WAIT))))
            else:
                valid = (sid!=0 and kind in (START,PCM,END,ABORT)
                         and route in (DICTATE,CHAT,SKY,SKY_WAIT)
                         and (kind!=PCM or route==DICTATE) and (kind!=START or seq==0))
            if not valid:
                del b[0]
                self.errors += 1
                continue
            n = HEADER.size + (NBYTES if kind == PCM else 0)
            if len(b) < n + CRC.size:
                return
            if zlib.crc32(b[:n]) != CRC.unpack_from(b, n)[0]:
                del b[0]
                self.errors += 1
                continue
            yield Event(sid, seq, kind, route, bytes(b[HEADER.size:n]))
            del b[:n+CRC.size]

class Capture:
    """Only a matched normal END yields text work. Timeouts are cancellations."""
    def __init__(self):
        self.generation = 0
        self.sid = None
        self.payload = bytearray()
        self.last = 0
        self.last_seq = 0
        self.missing = 0
        self.frames = 0

    def cancel(self):
        self.generation += 1
        self.sid = None
        self.payload.clear()
        self.last_seq = self.missing = self.frames = 0

    def expire(self, now):
        if self.sid is not None and now - self.last > 0.45:
            self.cancel()
            return True
        return False

    def on(self, event, now):
        self.expire(now)
        if event.kind in (B_TOUCH,B_TRIPLE):
            self.cancel()
            return None
        if event.kind in (READY,A_TAP,A_TOUCH):
            return None
        if event.kind == START:
            self.cancel()
            if event.route == DICTATE:
                self.sid, self.last = event.sid, now
            return None
        if event.sid != self.sid:
            return None
        if event.kind == ABORT or event.route != DICTATE:
            self.cancel()
            return None
        step=(event.seq-self.last_seq)&65535
        if not step or step>=32768:
            return None
        gap=step-1
        self.missing+=gap
        self.frames+=step
        if gap>8 or self.missing>max(6,self.frames//20):
            self.cancel()
            return None
        self.payload.extend(bytes(gap*NBYTES))
        self.last_seq, self.last = event.seq, now
        if event.kind == PCM:
            self.payload.extend(event.pcm)
        if event.kind == END:
            self.sid = None
            audio = bytes(self.payload)
            self.payload.clear()
            if self.frames >= 41:
                return self.generation, audio
        return None

    def partial(self):
        """Give the recognizer a bounded chunk. Nothing is inserted until END."""
        if self.sid is None or len(self.payload)<SEGMENT_BYTES:
            return None
        import numpy as np
        window=np.frombuffer(self.payload[18*32000:SEGMENT_BYTES],dtype='<i2').astype('float32')
        power=(window.reshape(-1,320)**2).mean(axis=1)
        cut=18*32000+int(power.argmin())*640+320
        head=bytes(self.payload[:cut])
        del self.payload[:cut]
        return head
