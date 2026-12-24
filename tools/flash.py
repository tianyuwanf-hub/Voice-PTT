"""Guided setup. Without --guide this program only checks files. No discovery or flash."""
import argparse, json, hashlib, sys
from pathlib import Path
from contextlib import contextmanager
from pair import Board, NAMES, ROOT, PAIR_ADDR, create, check

sys.path.insert(0,str(Path(__file__).resolve().parent/'lib'))
import esptool
from serial.tools import list_ports

def verify_files():
    expected=json.loads((ROOT/'bin'/'sha256.json').read_text(encoding='utf-8'))
    for target in ['TX_S3','RX_S2','RX_S3']:
        for name in ['app.bin','bootloader.bin','partition-table.bin']:
            key=target+'/'+name
            data=(ROOT/'bin'/key).read_bytes()
            if hashlib.sha256(data).hexdigest()!=expected[key]:
                raise ValueError(key+' 校验失败，未写入。')
            if name!='partition-table.bin':
                chip_id=2 if target.endswith('S2') else 9
                if data[0]!=0xe9 or int.from_bytes(data[12:14],'little')!=chip_id:
                    raise ValueError(key+' 芯片标记无效。')
            if name=='app.bin' and len(data)>0x300000:
                raise ValueError(key+' 超出应用分区。')

def plan(path,role,found,update):
    verify_files()
    want=check(path)[role]
    if found!=want:
        raise ValueError(f'当前设备为 {found}，配对文件要求 {want}。已停止。')
    image=ROOT/'bin'/(role+'_'+want.chip).upper()
    if update:
        return [(0x10000,image/'app.bin')]
    return [(0x1000 if want.chip=='s2' else 0,image/'bootloader.bin'),
            (0x8000,image/'partition-table.bin'),(0x10000,image/'app.bin'),
            (PAIR_ADDR,path/(role+'.bin'))]

def identify(dev):
    if dev.CHIP_NAME not in ('ESP32-S2','ESP32-S3') or dev.secure_download_mode:
        raise ValueError('只支持未锁定的普通 S2 / S3 开发板。')
    if dev.get_secure_boot_enabled() or dev.get_flash_encryption_enabled():
        raise ValueError('设备已启用安全启动或闪存加密，停止操作。')
    return Board(dev.CHIP_NAME[-2:].lower(),bytes(dev.read_mac('BASE_MAC')))

@contextmanager
def connect(role):
    print('\n请接入'+NAMES[role]+'的原生 USB 数据口。按住 BOOT，点按 RESET，再松开 BOOT。')
    input('等 Windows 出现串口后按回车列出设备。')
    ports=[p for p in list_ports.comports() if p.vid==0x303a and p.device.upper().startswith('COM')]
    if not ports:
        raise ValueError('没看到乐鑫原生 USB 下载口。检查线材与 BOOT 操作，退出串口监视器后重试。')
    for p in ports:
        print(p.device,p.description)
    selected=input('输入这块板对应的 COM 编号，例 5 或 COM5。留空退出。 ').strip().upper()
    if selected.isdecimal():
        selected='COM'+selected
    if selected not in [p.device.upper() for p in ports]:
        raise ValueError('没有选择列表中的串口。')
    dev=esptool.detect_chip(port=selected,connect_mode='no_reset',connect_attempts=3)
    try:
        board=identify(dev)
        if role=='tx' and board.chip!='s3':
            raise ValueError('手持端必须为 ESP32-S3。')
        print(NAMES[role],board)
        yield dev,board
    finally:
        dev._port.close()

def write_board(path,role,dev,board,update=False,ask=input):
    files=plan(path,role,board,update)
    if update:
        print('升级仅覆盖应用固件。须为已按本工程同一布局烧录的设备。')
    else:
        print('初装将覆盖引导、分区表、应用和配对区。只对本项目专用的新板操作，原程序和数据可能丢失。')
    print('目标',NAMES[role],board)
    for addr,p in files:
        print(f'  0x{addr:06x}  {p.name}')
    phrase=board.mac[-2:].hex().upper()
    if ask('确认写入请键入设备地址末四位 '+phrase+'，其余输入一律取消。 ').strip().upper()!=phrase:
        raise ValueError('已取消本次写入。')
    if identify(dev)!=board:
        raise ValueError('设备发生变化，停止操作。')
    dev.flash_spi_attach(0)
    size=esptool.detect_flash_size(dev)
    if size not in ('4MB','8MB','16MB','32MB'):
        raise ValueError('无法确认闪存至少 4 MB，停止操作。')
    argv=['--chip','esp32'+board.chip,'--before','no_reset','--after','hard_reset',
          'write_flash','--flash_mode','dio','--flash_size','4MB','--flash_freq','80m']
    for addr,f in files:
        argv.extend((hex(addr),str(f)))
    # esptool uses the live, checked serial handle, no second device search.
    esptool.main(argv,esp=dev)
    print(NAMES[role]+'已完成写入。如未自动启动，请松开 BOOT，点按 RESET。')

def guide():
    print('建议先只用 USB 供电，不接电池。初装需先读两块板的地址，再分别写入。')
    print('1　首次配对并逐块烧录\n2　用已有配对文件补刷一块板\n3　升级单块板的应用，保留原配对')
    choice=input('选 1、2、3 或回车退出。 ').strip()
    if choice=='1':
        with connect('tx') as (_,tx): pass
        print('手持板已读完，可拔下。')
        with connect('rx') as (dev,rx):
            path=create(tx,rx)
            print('请保留私有配对目录，不要分享。',path)
            write_board(path,'rx',dev,rx)
        print('接收器已写好。请重新连接手持板。')
        with connect('tx') as (dev,found):
            write_board(path,'tx',dev,found)
    elif choice in ('2','3'):
        configs=sorted((ROOT/'private').glob('*/devices.json'),reverse=True)
        if not configs:
            raise ValueError('没有配对记录。请先执行首次配对。')
        for n,f in enumerate(configs,1):
            boards=check(f.parent)
            print(n,f.parent.name,'手持',boards['tx'],'接收',boards['rx'])
        i=int(input('选择上面的配对序号。 '))
        if not 1<=i<=len(configs):
            raise ValueError('序号不在列表中。')
        path=configs[i-1].parent
        role={'1':'tx','2':'rx'}.get(input('手持端选 1，接收端选 2。 ').strip())
        if not role: return
        with connect(role) as (dev,found):
            write_board(path,role,dev,found,choice=='3')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--guide',action='store_true',help='进入手动选择设备和写入的向导')
    args=parser.parse_args()
    verify_files()
    print('三套固件完整性校验通过。esptool',esptool.__version__)
    if args.guide:
        guide()
    else:
        print('仅检查文件。未连接设备，未写入。')

if __name__=='__main__':
    try:main()
    except (KeyboardInterrupt,EOFError):print('已中止。')
    except Exception as err:
        print('操作未完成。',err)
        print('已生成配对目录的情况下，重新进入下载模式后可用选项 2 补刷。')
        sys.exit(1)
