"""Optional reproducibility aid. Downloads public test audio only on explicit use."""
from pathlib import Path
import argparse,hashlib,json
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

BASE='https://huggingface.co/datasets/FluidInference/THCHS-30-tests/resolve/main/'
KEYS='https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/5-215005-A-32.wav'
manifest=json.loads((Path(__file__).resolve().parents[1]/'validation/audio_sources.json').read_text(encoding='utf8'))

def obtain(dest,local):
    dest.mkdir(parents=True,exist_ok=True)
    clips=dest/'test_wavs';clips.mkdir(exist_ok=True)
    def get(url,path,digest):
        if path.is_file():
            data=path.read_bytes()
        elif local:
            raise FileNotFoundError(path)
        else:
            with urlopen(url,timeout=60) as r:data=r.read()
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Unexpected source version '+path.name)
        if not path.exists():
            with path.open('xb') as f:f.write(data)
        return data
    metadata=get(BASE+'metadata.jsonl',dest/'thchs.jsonl',manifest['metadata.jsonl'])
    entries=[json.loads(row) for row in metadata.decode('utf-8-sig').splitlines() if row.strip()]
    by_name={x['file_name']:x for x in entries}
    get(KEYS,dest/'keyboard.wav',manifest['keyboard.wav'])
    def one(name):
        get(BASE+name,clips/Path(name).name,manifest['samples'][name])
        return {k:by_name[name][k] for k in ('file_name','text')}
    with ThreadPoolExecutor(4) as pool:
        selected=list(pool.map(one,manifest['samples']))
    out=clips/'corpus.json'
    if out.is_file():
        if selected!=json.loads(out.read_text(encoding='utf8')):raise ValueError('Reference transcript mismatch')
    else:
        with out.open('x',encoding='utf-8') as f:json.dump(selected,f,ensure_ascii=False,indent=2)
    print('Validated',len(selected),'speech files, metadata and one keyboard clip')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path);p.add_argument('--local-only',action='store_true')
    a=p.parse_args()
    obtain(a.dest,a.local_only)
