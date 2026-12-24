"""Non-hardware sanity check. Requires THCHS-30 manifest, selected audio,
ESC-50 keyboard clip, SenseVoice and the host version of firmware audio.h.
Never accesses an input device.
"""
import csv,json,re,sys,subprocess
from pathlib import Path
from collections import defaultdict
from time import perf_counter
import numpy as np
from scipy.signal import resample_poly, butter, sosfilt
from rapidfuzz.distance.Levenshtein import distance
import soundfile as sf, sherpa_onnx
w,model,exe,out=map(Path,sys.argv[1:5])
samples=json.loads((w/'test_wavs'/'corpus.json').read_text(encoding="utf-8"))
asr=sherpa_onnx.OfflineRecognizer.from_sense_voice(
    str(model/'model.int8.onnx'),str(model/'tokens.txt'),num_threads=3,language='zh',use_itn=False)
def norm(t):
    return re.sub(r'[^一-鿿a-z0-9]','',t.lower())
def rms(x):return max(1e-9,np.sqrt(np.mean(x*x)))
def loudness(x,v=1):return x*(v/rms(x))
def recognize(x):
    s=asr.create_stream();s.accept_waveform(16000,x.astype(np.float32));begin=perf_counter()
    asr.decode_stream(s)
    return norm(s.result.text),round(1000*(perf_counter()-begin))
def convert(x):
    # Model a quiet I2S mic followed by the actual firmware 4x gain.
    up=resample_poly(x,3,1)
    pair=np.zeros(((len(up)+239)//240*240,2),dtype='<i4')
    pair[:len(up),0]=np.round(np.clip(up/4,-.999,.999)*2**23).astype(np.int32)*256
    data=subprocess.run([str(exe.resolve())],input=pair.tobytes(),stdout=subprocess.PIPE,check=True)
    return np.frombuffer(data.stdout,'<i2')[:len(x)].astype(float)/32768
k,sr=sf.read(str(w/'keyboard.wav'))
kb=resample_poly(k,16000,sr)
rng=np.random.default_rng(6012)
results=[];totals=defaultdict(lambda:[0,0,0,0])
for idx,row in enumerate(samples):
    p=w/'test_wavs'/Path(row['file_name']).name
    y,sr=sf.read(str(p)); assert sr==16000 and y.ndim==1
    y=loudness(y,.055)
    t=np.arange(len(y))/sr
    # Reproducible synthetic fan-like noise, not a recording of the user's PC.
    noise=sosfilt(butter(3,600,fs=sr,output='sos'),rng.normal(size=len(y)))
    fan=loudness(noise)+.6*np.sin(2*np.pi*130*t)+.3*np.sin(2*np.pi*260*t)
    keys=np.resize(np.roll(kb,idx*4713),len(y))
    ref=norm(row['text'])
    for condition,no in [('clean',None),('fan_10dB',fan),('keys_10dB',keys),('keys_0dB',keys)]:
        x=y.copy() if no is None else y+loudness(no,rms(y)*10**(-(0 if condition=='keys_0dB' else 10)/20))
        x=x/max(1,np.max(np.abs(x))/.82)
        for tag,signal in [('source',x),('firmware',convert(x))]:
            hyp,ms=recognize(signal)
            err=distance(ref,hyp); clips=np.count_nonzero(abs(signal)>=.99996)
            arr=totals[condition,tag];arr[0]+=err;arr[1]+=len(ref);arr[2]+=clips;arr[3]+=ms
            results.append([p.name,condition,tag,len(ref),err,clips,ms])
    print(idx+1,p.name,flush=True)
out.mkdir(exist_ok=True,parents=True)
with (out/'asr_rows.csv').open('w',encoding='utf-8-sig',newline='') as f:
    x=csv.writer(f);x.writerow(['clip','mix','chain','reference_characters','edits','saturated_samples','decode_ms']);x.writerows(results)
summary=[]
for (condition,tag),(err,n,clips,ms) in totals.items():
    summary.append(dict(mix=condition,chain=tag,files=len(samples),edits=err,characters=n,
                        cer_percent=round(100*err/n,2),saturated_samples=int(clips),mean_decode_ms=round(ms/len(samples))))
print(json.dumps(summary))
(out/'asr_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
