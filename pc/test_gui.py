"""Offline GUI integration smoke test (no Arduino, no pyserial needed)."""
import os
import struct
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from earth_gate import App
from uart_test import frame, STATUS_FORMAT, CONFIG_FORMAT

class FakeSerial:
    def __init__(self): self.tx=[]; self.rx=bytearray(); self.closed=False
    @property
    def in_waiting(self): return len(self.rx)
    def read(self,n): data=bytes(self.rx[:n]); del self.rx[:n]; return data
    def write(self,data): self.tx.append(bytes(data)); return len(data)
    def close(self): self.closed=True


def run():
    root=tk.Tk(); app=App(root); root.update()
    fake=FakeSerial(); app.ser=fake; app.ready=True; app.port.set('TEST'); app.update_buttons()
    status=struct.pack(STATUS_FORMAT,1,131,512,725,234,468,125,350,725,2,1,127,0,62)
    fake.rx.extend(frame(0xA0,status)); app.poll(); root.update_idletasks()
    assert app.state=='SCANNING' and app.progress==62
    assert app.sensor_labels['temperature']['text']=='23.4 °C'
    assert app.sensor_labels['pwm']['text']=='127 / 255'
    assert str(app.arm_button['state'])=='disabled'
    app.send(1); assert fake.tx[-1]==frame(1); assert app.pending[0]==1
    fake.rx.extend(frame(0x80,b'\1')); app.poll(); assert app.pending is None
    app.send(19,b'\1'); fake.rx.extend(frame(0x80,b'\x13')); app.poll()
    assert fake.tx[-1]==frame(3) and app.pending[0]==3
    cfg=struct.pack(CONFIG_FORMAT,100,400,150,900,350,100,1,0,128,850,200)
    fake.rx.extend(frame(0xB2,cfg)); app.poll(); assert app.config['tmax']==40 and app.pending is None
    assert app.config['dmax']==200 and app.config['lmax']==850
    assert '725' in app.flags_label['text'] and '350~850' in app.flags_label['text']
    app.range_lo.set('110'); app.range_hi.set('220'); app.apply_range()
    assert fake.tx[-1]==frame(36,struct.pack('>BHH',1,110,220))
    fake.rx.extend(frame(0x80,b'\x24')); app.poll(); assert fake.tx[-1]==frame(3)
    fake.rx.extend(frame(0xB2,struct.pack(CONFIG_FORMAT,100,400,150,900,350,110,1,0,128,850,220))); app.poll()
    assert app.config['delta']==110 and app.config['dmax']==220
    app.range_lo.set('221'); app.range_hi.set('220'); old=len(fake.tx); app.apply_range(); assert len(fake.tx)==old
    app.send(1); app.emergency(); assert fake.tx[-1]==frame(17) and app.pending[0]==17
    fake.rx.extend(frame(0x80,b'\1')+frame(0x90,b'\x05\x06')+frame(0x80,b'\x11')); app.poll()
    assert app.state=='EMERGENCY_STOP' and app.pending is None
    with tempfile.TemporaryDirectory() as tmp, patch('earth_gate.Path.home',return_value=Path(tmp)):
        fake.rx.extend(frame(0xB1,struct.pack('>BBHH',3,5,2,2))); app.poll()
        assert app.records[-1]['reason']=='INVALID_PERMIT' and app.count_labels['failed']['text']=='2'
        paths=list((Path(tmp)/'EARTH-GATE-logs').glob('*.csv')); assert len(paths)==1 and 'INVALID_PERMIT' in paths[0].read_text(encoding='utf-8-sig')
    app.send(2); app.pending=(2,time.monotonic()-1); app.poll(); assert app.pending is None
    app.disconnect('TEST'); assert app.state=='OFFLINE' and fake.closed
    app.closing=True; root.destroy(); print('PASS: Tk UI, telemetry, ACK/config refresh, emergency priority, result CSV, timeout, disconnect')

if __name__=='__main__': run()
