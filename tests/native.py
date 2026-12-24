"""Run from a dev Python with ziglang 0.13, not required by the desktop app.
No writes under project/ except for explicit output under the chosen build folder.
"""
import sys, argparse, subprocess, os
from pathlib import Path

project=Path(__file__).resolve().parents[1]
common=project/'firmware'/'common'
rx=project/'firmware'/'rx'/'main'
usb=rx/'tinyusb'
def run(dest):
    dest.mkdir(parents=True,exist_ok=True)
    os.environ['ZIG_LOCAL_CACHE_DIR']=str(dest/'zigcache')
    os.environ['ZIG_GLOBAL_CACHE_DIR']=str(dest/'zigglobal')
    suffix='.exe' if os.name=='nt' else ''
    cc=[sys.executable,'-m','ziglang','cc','-I',str(common)]
    logs=[]
    for name in ('core','pcm','tx_sim','usb_sim'):
        out=dest/(name+suffix)
        args=cc+[str(project/'tests'/(name+'.c'))]
        if name!='usb_sim':
            args+=['-std=c11','-Wall','-Wextra','-Werror','-O2']
        else:
            args+=['-std=gnu11','-O1','-DPTT_SIM','-I',str(rx),'-I',str(usb),str(rx/'device.c')]
            args+=[str(usb/t) for t in ('tusb.c','common/tusb_fifo.c','device/usbd.c',
                    'device/usbd_control.c','class/audio/audio_device.c','class/cdc/cdc_device.c')]
        subprocess.run(args+['-o',str(out)],check=True)
        if name!='pcm':
            cmd=[str(out)]
            if name=='usb_sim':cmd.append(str(dest/'usb_sim.bin'))
            text=subprocess.run(cmd,check=True,capture_output=True,text=True).stdout.strip()
            print(text)
            logs.append(text)
    if (dest/'usb_sim.bin').read_bytes()!=(project/'validation'/'usb_sim.bin').read_bytes():
        raise RuntimeError('Unexpected USB trace. Inspect before updating reference.')
    (dest/'native.txt').write_text('\n'.join(logs)+'\n',encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path)
    run(p.parse_args().out.resolve())
