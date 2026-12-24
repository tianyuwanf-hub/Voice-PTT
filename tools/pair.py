"""PTT60 offline pair generator. No drivers, network or serial access."""
from __future__ import annotations
import argparse, json, re, secrets, struct, zlib
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
WIRE = struct.Struct('<4sBBBB6s6s16s16s')
PAIR_ADDR = 0x310000
NAMES = {'tx':'手持端', 'rx':'接收端'}
ROLES = {'tx':1,'rx':2}

def mac_bytes(s):
    if isinstance(s,str):
        if not re.fullmatch(r'(?:[0-9a-fA-F]{2}[:-]?){5}[0-9a-fA-F]{2}',s):
            raise ValueError('请输入 6 字节的 MAC 地址。')
        s=bytes.fromhex(s.replace(':','').replace('-',''))
    if not isinstance(s,bytes) or len(s)!=6 or s[0]&1 or s==bytes(6):
        raise ValueError('无效的设备地址。')
    return s

@dataclass(frozen=True)
class Board:
    chip: str
    mac: bytes
    def __post_init__(self):
        mac_bytes(self.mac)
        if self.chip not in ('s2','s3'):
            raise ValueError('只接受 ESP32-S2 或 S3。')
    def __str__(self):
        return f'ESP32-{self.chip.upper()}  {self.mac.hex(":").upper()}'

def block(role,local,remote,channel,pmk,lmk):
    b=WIRE.pack(b'PTK1',1,ROLES[role],channel,0,local.mac,remote.mac,pmk,lmk)
    return (b+struct.pack('<I',zlib.crc32(b))).ljust(4096,b'\xff')

def create(tx:Board,rx:Board,channel=1,parent=ROOT/'private'):
    if tx.chip!='s3' or tx.mac==rx.mac or not (1<=channel<=11):
        raise ValueError('手持板必须为 S3，两块板的地址必须不同，信道可选 1 至 11。')
    tag=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)
    path=Path(parent)/tag
    path.mkdir(parents=True,exist_ok=False)
    pmk,lmk=secrets.token_bytes(16),secrets.token_bytes(16)
    for role,a,b in (('tx',tx,rx),('rx',rx,tx)):
        with (path/(role+'.bin')).open('xb') as f:
            f.write(block(role,a,b,channel,pmk,lmk))
    info={'tx':tx.mac.hex(':'),'rx':rx.mac.hex(':'),'rx_chip':rx.chip,'channel':channel}
    with (path/'devices.json').open('x',encoding='utf-8') as f:
        json.dump(info,f,indent=2)
    check(path)
    return path

def check(path):
    meta=json.loads((path/'devices.json').read_text(encoding='utf-8'))
    tx=Board('s3',mac_bytes(meta['tx']))
    rx=Board(meta['rx_chip'],mac_bytes(meta['rx']))
    channel=meta['channel']
    if tx.mac==rx.mac or type(channel)!=int or not 1<=channel<=11:
        raise ValueError('设备清单无效。')
    keys=None
    for role,a,b in (('tx',tx,rx),('rx',rx,tx)):
        raw=(path/(role+'.bin')).read_bytes()
        if len(raw)!=4096:
            raise ValueError('配对分区长度异常。')
        current=WIRE.unpack_from(raw)[-2:]
        if (keys and current!=keys) or raw!=block(role,a,b,channel,*current):
            raise ValueError('两个配对文件不一致或已损坏。')
        keys=current
    return {'tx':tx,'rx':rx}

if __name__=='__main__':
    p=argparse.ArgumentParser(description='仅在本机为一对新板生成私有配对文件。此命令不烧录。')
    p.add_argument('--tx-mac',required=True)
    p.add_argument('--rx-mac',required=True)
    p.add_argument('--rx-chip',choices=['s2','s3'],required=True)
    p.add_argument('--channel',type=int,default=1)
    args=p.parse_args()
    print('保存至',create(Board('s3',mac_bytes(args.tx_mac)),
                          Board(args.rx_chip,mac_bytes(args.rx_mac)),args.channel))
