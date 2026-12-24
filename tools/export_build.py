"""Collect three checked ESP-IDF builds and their checksums in a NEW directory."""
import argparse, hashlib, json, shutil
from pathlib import Path

def export(builds,out):
    src={}
    for tag in ['txs3','rxs2','rxs3']:
        role,chip=tag[:2],tag[2:]
        src_dir=builds/tag
        meta=json.loads((src_dir/'project_description.json').read_text(encoding='utf8'))
        if meta['target']!='esp32'+chip or meta['project_name']!='ptt_'+role:
            raise ValueError('Unexpected target '+tag)
        cfg=(src_dir/'flash_args').read_text(encoding='utf8').splitlines()
        args=cfg[0].split()
        for name,option in (('--flash_mode','dio'),('--flash_freq','80m'),('--flash_size','4MB')):
            if args[args.index(name)+1]!=option:raise ValueError(name+' does not match flash.py')
        pairs={int(row.split()[0],0):row.split()[1] for row in cfg[1:] if row.strip()}
        want={4096 if chip=='s2' else 0:'bootloader/bootloader.bin',
              32768:'partition_table/partition-table.bin',65536:'ptt_'+role+'.bin'}
        if pairs!=want: raise ValueError('Unexpected layout '+str(pairs))
        folder=(role+'_'+chip).upper()
        for a,name in want.items():
            key=folder+'/'+('app.bin' if a==65536 else Path(name).name)
            src[key]=src_dir/name
            if not src[key].is_file():raise ValueError('Missing '+key)
    if len({s.read_bytes() for k,s in src.items() if 'partition-table' in k})!=1:
        raise ValueError('Partition tables differ')
    out.mkdir(parents=True,exist_ok=False)
    digest={}
    for k,s in sorted(src.items()):
        dest=out/k
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(s,dest)
        digest[k]=hashlib.sha256(dest.read_bytes()).hexdigest()
    (out/'sha256.json').write_text(json.dumps(digest,indent=2)+'\n',encoding='utf-8')
    print('Collected',len(src),'images in',out)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('builds',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    export(args.builds,args.out)
