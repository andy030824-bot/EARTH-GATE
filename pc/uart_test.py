"""EARTH GATE UART test console (Python 3 + pyserial)."""
import argparse
import struct
import threading
import time

STX, ETX, MAX_DATA = 2, 3, 32
STATES = ['IDLE', 'SCANNING', 'APPROVED', 'DENIED', 'WAIT_CLEAR', 'EMERGENCY_STOP']
REASONS = ['NONE', 'TARGET_LOST', 'DHT_ERROR', 'TEMPERATURE', 'HUMIDITY', 'INVALID_PERMIT', 'STOPPED']
ERRORS = {1:'BAD_CMD', 2:'BAD_LEN', 3:'BAD_VALUE', 4:'INVALID_STATE', 5:'EXTERNAL_DISABLED',
          6:'SWITCH_PRESSED', 7:'TOO_DARK', 8:'NO_TARGET', 9:'SENSOR_NOT_READY'}
COMMANDS = {'ping':1, 'status':2, 'config':3, 'start':0x10, 'stop':0x11, 'reset':0x12,
            'arm':0x14, 'disarm':0x15, 'cal':0x23}
THRESHOLDS = {'tmin':0, 'tmax':1, 'hmin':2, 'hmax':3, 'light':4, 'delta':5, 'dmax':6, 'lmax':7}
STATUS_FORMAT = '>BBHHhHhHhHHBBB'
CONFIG_FORMAT = '>hhHHHHBBBHH'


def crc8(data):
    crc = 0
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 0x80 else 0)) & 255
    return crc


def frame(cmd, data=b''):
    if len(data)>MAX_DATA:
        raise ValueError('payload too large')
    body = bytes([cmd, len(data)]) + data
    return bytes([STX]) + body + bytes([crc8(body), ETX])


class Parser:
    def __init__(self):
        self.buf = bytearray()
        self.last = 0.0

    def feed(self, data):
        now = time.monotonic()
        if self.buf and now-self.last >= .1:
            self.buf.clear()
        out=[]
        for b in data:
            self.last=now
            if not self.buf:
                if b==STX:
                    self.buf.append(b)
                continue
            self.buf.append(b)
            if len(self.buf)==3 and self.buf[2]>MAX_DATA:
                self.buf=bytearray([STX]) if b==STX else bytearray()
                continue
            if len(self.buf)>=3 and len(self.buf)==self.buf[2]+5:
                f=self.buf
                if f[-1]==ETX and crc8(f[1:-2])==f[-2]:
                    out.append((f[1],bytes(f[3:-2])))
                    self.buf=bytearray()
                else:
                    self.buf=bytearray([STX]) if b==STX else bytearray()
        return out


def name(names, value):
    return names[value] if 0<=value<len(names) else str(value)


def decode_status(data):
    st,flags,pot,light,t,h,dist,light_min,delta,passed,failed,pwm,reason,progress=struct.unpack(STATUS_FORMAT,data)
    return dict(state=name(STATES,st), flags=flags, present=bool(flags&1), dht_valid=bool(flags&2),
                armed=bool(flags&4), external_enabled=bool(flags&8), switch_pressed=bool(flags&16),
                manual=bool(flags&32), pc_speed=bool(flags&64), pot=pot, light=light,
                temperature=None if t==-32768 else t/10, humidity=None if h==65535 else h/10,
                distance=None if dist==-1 else dist/10, light_min=light_min, delta=delta, permit_valid=bool(flags&128),
                passed=passed, failed=failed, pwm=pwm, reason=name(REASONS,reason),progress=progress)


def decode_config(data):
    tmin,tmax,hmin,hmax,light,delta,mode,source,pwm,lmax,dmax=struct.unpack(CONFIG_FORMAT,data)
    return dict(tmin=tmin/10,tmax=tmax/10,hmin=hmin/10,hmax=hmax/10,
                light=light,delta=delta,lmax=lmax,dmax=dmax,manual=bool(mode),pc_speed=bool(source),pc_pwm=pwm)


def describe(cmd,data):
    if cmd==0x80 and len(data)==1:
        return f'ACK cmd=0x{data[0]:02X}'
    if cmd==0x81 and len(data)==2:
        return f'NACK cmd=0x{data[0]:02X} {ERRORS.get(data[1],data[1])}'
    if cmd==0x90 and len(data)==2:
        return f'[STATE] {name(STATES,data[0])} / {name(REASONS,data[1])}'
    if cmd==0xB1 and len(data)==6:
        st,r,p,f=struct.unpack('>BBHH',data)
        return f'[RESULT] {name(STATES,st)} REASON={name(REASONS,r)} PASS={p} FAIL={f}'
    if cmd in (0xA0,0xB0) and len(data)==struct.calcsize(STATUS_FORMAT):
        s=decode_status(data)
        return ('STATUS={state} | POT={pot} LDR={light} TEMP={temperature} HUM={humidity} '
                'DIST={distance} | LIGHT_MIN={light_min} PERMIT_ADC={delta} VALID={permit_valid} | PWM={pwm} '
                'PASS={passed} FAIL={failed} | EXT={armed} MANUAL={manual} PC_SPEED={pc_speed} '
                'PROGRESS={progress}% REASON={reason}').format(**s)
    if cmd==0xB2 and len(data)==struct.calcsize(CONFIG_FORMAT):
        return 'CONFIG '+str(decode_config(data))
    return f'RX CMD=0x{cmd:02X} DATA={data.hex(" ")}'


def self_test():
    assert crc8(b'123456789')==0xF4
    assert struct.calcsize(STATUS_FORMAT)==23
    assert struct.calcsize(CONFIG_FORMAT)==19
    f=frame(0x20,b'\x02\x03\x01')
    p=Parser()
    assert p.feed(f[:4])==[]
    assert p.feed(f[4:])==[(0x20,b'\x02\x03\x01')]
    bad=bytearray(f); bad[-2]^=1
    assert p.feed(bytes(bad)+frame(1))==[(1,b'')]
    assert p.feed(b'\x99\x00'+frame(2)+frame(3))==[(2,b''),(3,b'')]
    p.feed(b'\x02\x10'); p.last-=.2
    assert p.feed(frame(1))==[(1,b'')]
    s=decode_status(struct.pack(STATUS_FORMAT,3,0,512,100,-32768,65535,-1,350,-50,2,1,128,5,100))
    assert s['state']=='DENIED' and s['temperature'] is None and s['delta']==-50 and s['reason']=='INVALID_PERMIT'
    c=decode_config(struct.pack(CONFIG_FORMAT,100,400,150,900,350,100,0,0,128,850,200))
    assert c['lmax']==850 and c['dmax']==200 and c['delta']==100
    assert frame(0x24,struct.pack('>BHH',1,100,200))[2]==5
    print('PASS: CRC, fragmented frames, corrupt frames, resync, timeout, status/config v2 layout')


HELP='''Commands:
  ping / status / config / cal / start / stop / reset / arm / disarm
  mode auto | mode manual
  source pot | source pc
  pwm 0..255
  threshold tmin|tmax|hmin|hmax|light|delta|dmax|lmax VALUE
  range usb|optical MIN MAX  (set both limits atomically)
  live       print sensor data for 5 seconds, then return to prompt
  badlen     valid CRC, incorrect PING length (expect NACK BAD_LEN)
  badvalue   mode=2 (expect NACK BAD_VALUE)
  unknown    unsupported command (expect NACK BAD_CMD)
  badcrc     invalid CRC (expect no response; then try ping)
  help / quit
'''


def run(port):
    import serial
    parser=Parser()
    stop=threading.Event()
    live=False
    output_lock=threading.Lock()
    ser=serial.Serial(port,38400,timeout=.05,write_timeout=1)
    def reader():
        while not stop.is_set():
            try:
                for cmd,data in parser.feed(ser.read(128)):
                    with output_lock:
                        if cmd!=0xA0 or live:
                            print('\n'+describe(cmd,data),flush=True)
            except (serial.SerialException,OSError) as e:
                if not stop.is_set(): print('\nSerial disconnected:',e,flush=True)
                stop.set()
    thread=threading.Thread(target=reader,daemon=True)
    thread.start()
    try:
        print('Connected:',port,'38400 8N1. Waiting for UNO boot...')
        time.sleep(2.5)
        print(HELP)
        while not stop.is_set():
            try:
                words=input('EARTH-GATE> ').strip().lower().split()
                if not words: continue
                cmd=words[0]
                if cmd=='quit': break
                if cmd=='help': print(HELP); continue
                if cmd=='live':
                    print('Live: ON (5 seconds; Ctrl+C stops live only)')
                    with output_lock:
                        live=True
                    try:
                        stop.wait(5.0)
                    except KeyboardInterrupt:
                        pass
                    finally:
                        with output_lock:
                            live=False
                            print('\nLive: OFF',flush=True)
                    continue
                if cmd in COMMANDS and len(words)==1:
                    packet=frame(COMMANDS[cmd])
                elif cmd=='mode' and len(words)==2 and words[1] in ('auto','manual'):
                    packet=frame(0x13,bytes([words[1]=='manual']))
                elif cmd=='source' and len(words)==2 and words[1] in ('pot','pc'):
                    packet=frame(0x22,bytes([words[1]=='pc']))
                elif cmd=='pwm' and len(words)==2:
                    packet=frame(0x21,bytes([int(words[1])]))
                elif cmd=='threshold' and len(words)==3 and words[1] in THRESHOLDS:
                    key=words[1]; idx=THRESHOLDS[key]
                    value=round(float(words[2])*(10 if idx<4 else 1))
                    packet=frame(0x20,struct.pack('>Bh',idx,value))
                elif cmd=='range' and len(words)==4 and words[1] in ('usb','optical'):
                    packet=frame(0x24,struct.pack('>BHH',int(words[1]=='optical'),int(words[2]),int(words[3])))
                elif cmd=='badlen': packet=frame(1,b'\x00')
                elif cmd=='badvalue': packet=frame(0x13,b'\x02')
                elif cmd=='unknown': packet=frame(0x7F)
                elif cmd=='badcrc':
                    packet=bytearray(frame(1)); packet[-2]^=1
                else: print('Unknown input. Type help.'); continue
                ser.write(packet)
                print('TX:',bytes(packet).hex(' ').upper())
            except (ValueError,OverflowError,struct.error) as e:
                print('Invalid input:',e)
            except EOFError: break
    except KeyboardInterrupt: pass
    finally:
        stop.set(); thread.join(timeout=1); ser.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('port',nargs='?',help='COM port, e.g. COM3')
    ap.add_argument('--self-test',action='store_true')
    args=ap.parse_args()
    if args.self_test: self_test()
    elif args.port: run(args.port)
    else: ap.error('Specify a COM port or --self-test')
