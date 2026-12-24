"""Public recording -> firmware DSP -> actual TinyUSB software -> host -> local ASR.
Both ends are simulated. No microphone access, serial I/O or key injection.
"""
import argparse, json, sys, subprocess, random, tempfile, wave
from pathlib import Path
from unittest.mock import Mock
from concurrent.futures import Future
import numpy as np
from scipy.signal import resample_poly
project=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(project/'pc'))
from stream import Capture,Parser,PCM,START,END,READY,DICTATE
from voice import Recognizer,show_result
def run(source,converter,sim):
    with wave.open(str(source),'rb') as f:
        assert (f.getframerate(),f.getsampwidth(),f.getnchannels())==(16000,2,1)
        samples=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)/32768
    high=resample_poly(samples,3,1)
    stereo=np.zeros(((len(high)+239)//240*240,2),dtype='<i4')
    stereo[:len(high),0]=np.rint(np.clip(high/4,-1,.999)*2**23).astype(np.int32)*256
    audio=subprocess.run([str(converter.resolve())],input=stereo.tobytes(),capture_output=True,check=True).stdout
    with tempfile.TemporaryDirectory() as tmp:
        pcm,cdc=Path(tmp)/'in.pcm',Path(tmp)/'out.bin'
        pcm.write_bytes(audio)
        subprocess.run([str(sim.resolve()),'--stream',str(pcm),str(cdc)],check=True)
        stream=cdc.read_bytes()
    parser=Parser();cap=Capture();rng=random.Random(61);pos=n=0;done=[]
    while pos<len(stream):
        num=rng.randint(1,150)
        for event in parser.feed(stream[pos:pos+num]):
            if event.kind!=READY: assert event.route==DICTATE
            if event.kind==PCM:n+=1
            p=cap.on(event,n*.005)
            if p:done.append(p)
        pos+=num
    assert n*160==len(audio) and len(done)==1
    token,received=done[0]
    assert not parser.errors and not parser.buf and received==audio
    model=Recognizer()
    text=model.decode(received)
    assert text
    job=Future();job.set_result(text)
    api=Mock();api.type_here.return_value=True
    show_result(job,token,'fake-target',cap,api,True)
    api.type_here.assert_called_once_with('fake-target',text)
    if source.name=='zh.wav':
        assert '开饭时间' in text and ('9' in text or '九' in text)
    return dict(file=source.name,frames=n,pcm_bytes=len(audio),cdc_bytes=len(stream),
                parser_errors=parser.errors,identical_pcm=True,transcript=text,mock_insertions=1,real_insertions=0)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('wav','pcm_program','usb_program','report'):parser.add_argument(key,type=Path)
    a=parser.parse_args();r=run(a.wav,a.pcm_program,a.usb_program)
    print(r)
    a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
