"""Local push-to-talk. Execution is inert on import."""
from pathlib import Path
import sys, time, argparse, re, concurrent.futures as cf
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'lib'))
from stream import (Capture,Parser,START,PCM,END,ABORT,READY,DICTATE,CHAT,SKY,SKY_WAIT,
                    CONTROLS,B_TOUCH,B_TRIPLE)
from controls import Controls,Sections

class Recognizer:
    def __init__(self, directory=ROOT/'model'):
        import sherpa_onnx
        self.r=sherpa_onnx.OfflineRecognizer.from_sense_voice(
            str(directory/'model.int8.onnx'),str(directory/'tokens.txt'),
            num_threads=3,language='zh',use_itn=True)

    def decode(self, pcm):
        import numpy as np
        x=np.frombuffer(pcm,'<i2').astype('float32')/32768.0
        if len(x)<3200 or np.max(np.abs(x))<.002 or np.mean(x*x)<1.e-8:
            return ''
        # Split long presses near a quiet 20 ms window to keep memory bounded.
        parts=[]
        while len(x):
            n=len(x)
            if n>25*16000:
                rms=(x[18*16000:24*16000].reshape(-1,320)**2).mean(axis=1)
                n=18*16000 + 320*int(rms.argmin()) + 160
            s=self.r.create_stream()
            s.accept_waveform(16000,x[:n])
            self.r.decode_stream(s)
            text=re.sub(r'<\|[^|]*\|>', '', s.result.text)
            parts.append(' '.join(text.split()))
            x=x[n:]
        return ''.join(parts).strip()

def show_result(job, token, at, state, os_api, insert,send=None):
    if token!=state.generation:
        return "已取消"
    text=job.result()
    if not text:
        return "没有识别到语音"
    if insert and os_api.type_here(at,text):
        if send is not None:
            # Allow the app to process our Unicode events and move its caret.
            time.sleep(.045)
            after=os_api.snapshot()
            if at and after and after[:2]==at[:2]:
                send.remember(after)
                return "已出字。保持光标位置，单击 A 可按一次回车。"
        return "已插入，未发送"
    # An explicit preview or a changed target leaves the result here only.
    return ('目标已变或无法输入，保留在本窗口　' if insert else '预览　')+text

class Receiver:
    """A single connection. Drop all unfinished audio and send rights on disconnect."""
    def __init__(self,args,model,api,pool,report=print):
        self.args,self.model,self.api,self.pool,self.report=args,model,api,pool,report
        self.controls=Controls(api,args.insert,args.wake)
        self.state=Capture()
        self.ready=None
        self.pending=self.anchor=None
        self.parts=Sections()

    def cancel(self):
        self.parts.cancel()
        if self.pending:self.pending[0].cancel()
        self.pending=self.anchor=None
        self.state.cancel()
        self.controls.send.clear()

    def on(self,event,now):
        if event.kind==READY:
            ready=event.route
            if self.ready!=ready:
                if not ready&4:
                    self.cancel()
                    self.report('接收板未配置配对信息。')
                else:
                    if ready&1:self.controls.send.clear()
                    self.report('A '+'语音流已打开' if ready&1 else 'A 听写')
                    self.report('B 已关闭' if (ready>>3)==2 else
                                ('B 语音流已打开' if ready&2 else 'B 待接通'))
            self.ready=ready
            return
        if self.ready is None or not self.ready&4:return
        if event.kind in CONTROLS:
            if event.kind in (B_TOUCH,B_TRIPLE):
                self.cancel()
            message=self.controls.command(event,now)
            if message:self.report(message)
            return
        if event.kind==START:
            self.cancel()
            if event.route==DICTATE:
                self.anchor=self.api.snapshot() if self.args.insert else None
                self.report('A 听写中')
            elif event.route==SKY_WAIT:
                self.report('B 尚未接通。先三击 B 打开 Skydive，再确认应用已开启 B 录音。')
            else:
                self.report('A 语音' if event.route==CHAT else 'B 语音')
        previous=self.state.sid
        sample=self.state.on(event,now)
        if event.kind==PCM:
            part=self.state.partial()
            if part and not self.parts.submit(self.pool,self.model,part):
                self.cancel()
                self.report('电脑识别速度不足，本次长句已取消。')
                return
        if sample:
            token,pcm=sample
            if not self.parts.submit(self.pool,self.model,pcm):
                self.cancel()
                self.report('本次听写未完成。')
                return
            self.pending=(self.parts,token,self.anchor)
            self.parts=Sections()
        elif previous and self.state.sid is None:
            self.cancel()
            self.report('本次听写已取消或时间过短。')

    def poll(self,now,safe_to_commit=True):
        if self.state.expire(now):
            self.cancel()
            self.report('音频超时，本句已取消。')
        if self.pending and self.pending[0].done() and safe_to_commit:
            job=self.pending;self.pending=None
            try:
                self.report(show_result(*job,self.state,self.api,self.args.insert,self.controls.send))
            except (OSError,RuntimeError,ValueError) as err:
                self.cancel()
                self.report('听写未能写入。'+str(err)[:100])

def use_receiver(args,model,api):
    import serial
    from serial.tools import list_ports
    with cf.ThreadPoolExecutor(max_workers=1) as pool:
        waiting=False
        while True:
            ports=[p for p in list_ports.comports() if (p.vid,p.pid)==(0xCAFE,0x4063)]
            if args.port:
                ports=[p for p in ports if p.device.lower()==args.port.lower()]
            if len(ports)!=1:
                if not waiting:print('等候 PTT60 接收器。多块接收器请用 --port COMx 指定。')
                waiting=True;time.sleep(.8)
                continue
            waiting=False
            session=Receiver(args,model,api,pool)
            try:
                with serial.Serial(ports[0].device,115200,timeout=.025) as usb:
                    usb.reset_input_buffer()
                    parser=Parser()
                    last_beat=time.monotonic()
                    print('已连接',usb.port,'，等候设备状态。')
                    while True:
                        data=usb.read(max(1,min(4096,usb.in_waiting)))
                        now=time.monotonic()
                        for event in parser.feed(data):
                            if event.kind==READY:last_beat=now
                            session.on(event,now)
                        if now-last_beat>2:
                            raise serial.SerialException("没有设备状态，等待重新连接")
                        session.poll(now,not usb.in_waiting and not parser.buf)
            except (OSError,serial.SerialException) as err:
                session.cancel()
                print('接收端暂不可用，已取消当前听写。',str(err)[:120])
                time.sleep(1)

def to_16k(pcm,rate):
    if not pcm or rate==16000:
        return pcm
    # Some Windows audio endpoints expose only their native 44.1/48 kHz rate.
    # Low-pass before downsampling. Keep the dependency set small.
    import numpy as np
    x=np.frombuffer(pcm,dtype='<i2').astype('float32')
    n=int(round(len(x)*16000/rate))
    if not n:return b''
    if rate>16000:
        k=np.arange(-48,49)
        coeff=np.sinc((13800.0/rate)*k)*np.kaiser(97,6)
        x=np.convolve(np.pad(x,(48,48)),(coeff/coeff.sum()).astype('float32'),mode='valid')
    if rate%16000==0:
        y=x[::rate//16000][:n]
    else:
        # Work in short chunks even on a two-minute press.
        y=np.empty(n,dtype='float32')
        for i in range(0,n,16000):
            pos=np.arange(i,min(n,i+16000))*rate/16000
            left=pos.astype('int64')
            right=np.minimum(len(x)-1,left+1)
            y[i:i+len(pos)]=x[left]+(x[right]-x[left])*(pos-left)
    return np.clip(np.rint(y),-32768,32767).astype('<i2').tobytes()

def capture_rate(sd):
    try:
        sd.check_input_settings(samplerate=16000,channels=1,dtype='int16')
        return 16000
    except sd.PortAudioError:
        rate=int(round(sd.query_devices(kind='input')['default_samplerate']))
        sd.check_input_settings(samplerate=rate,channels=1,dtype='int16')
        return rate

def use_f8(args,model,api):
    # Trial only. Do not open any microphone stream until F8 is held.
    import sounddevice as sd
    api.reserve_f8()
    print('体验模式已就绪。点好输入框，按住 F8 说话，松开后别动鼠标，等文字出现。')
    print('只使用 Windows 默认麦克风。关闭这个窗口即可退出。')
    try:
        while True:
            time.sleep(.012)
            if not api.f8_event() or not api.pressed(0x77): continue
            initial=api.snapshot()
            audio=bytearray()
            overflow=False
            # Blocking reads also place a 20 ms upper bound on this polling interval,
            # aside from device/OS scheduling and startup.
            try:
                rate=capture_rate(sd)
                chunk=max(1,rate//50)
                with sd.RawInputStream(samplerate=rate,channels=1,dtype='int16',blocksize=chunk) as mic:
                    print('正在听写…')
                    while api.pressed(0x77) and len(audio)<120*rate*2:
                        block,lost=mic.read(chunk)
                        if api.pressed(0x77): audio.extend(block)
                        overflow|=lost
            except sd.PortAudioError as err:
                print('无法打开默认麦克风，请检查 Windows 的输入设备和麦克风权限。',err)
                continue
            if overflow or len(audio)>=120*rate*2:
                print('录音不完整或过长，本句已取消。')
                continue
            final=api.snapshot()
            at=final if initial and final and initial[:-1]==final[:-1] else None
            text=model.decode(to_16k(audio,rate))
            if not text: print('没有识别到语音。')
            elif args.insert and api.type_here(at,text): print('已插入，未发送。')
            else: print('仅在本窗口预览　'+text)
    finally:
        api.free_f8()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--insert',action='store_true',help='将听写写入当前输入框，默认只预览')
    p.add_argument('--f8',action='store_true',help='手动体验，按住 F8 时打开电脑默认麦克风')
    p.add_argument('--port')
    p.add_argument('--wake',action='store_true',help='三击 B 时允许打开或请求停止 Skydive')
    p.add_argument('--check',action='store_true',help='只加载依赖和模型，测试静音，不开麦')
    args=p.parse_args()
    print('正在加载本地中文识别模型。')
    m=Recognizer()
    import win_input as api
    if args.check:
        import serial, sounddevice
        assert not m.decode(bytes(16000))
        print('模型、音频库和串口库加载正常。未打开录音流，未发送按键。')
    elif args.f8: use_f8(args,m,api)
    else: use_receiver(args,m,api)

if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: print('已退出。')
