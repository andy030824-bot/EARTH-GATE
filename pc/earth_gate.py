"""EARTH GATE operator console. Run with Python 3 and pyserial."""
import csv
import math
import struct
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from uart_test import (Parser, frame, decode_status, decode_config, describe,
                       STATES, REASONS, ERRORS, name, self_test)

BG='#101923'; PANEL='#192838'; TEXT='#e1edf7'; MUTED='#9bb0c5'; CYAN='#5ad8e5'
GREEN='#59df9a'; RED='#ff777f'; YELLOW='#f2ca69'; LINE='#30485c'
COLORS=dict(IDLE=CYAN, SCANNING=YELLOW, APPROVED=GREEN, DENIED=RED,
            WAIT_CLEAR=CYAN, EMERGENCY_STOP=RED)
STATE_KR=dict(IDLE='검사 대기', SCANNING='생명체 검사 중', APPROVED='입국 승인',
              DENIED='입국 거부', WAIT_CLEAR='검사 대상 이탈 대기', EMERGENCY_STOP='비상정지')
REASON_KR=dict(NONE='이상 없음', TARGET_LOST='검사 대상 이탈', DHT_ERROR='온습도 센서 오류',
               TEMPERATURE='온도 기준 초과', HUMIDITY='습도 기준 초과', INVALID_PERMIT='입국허가증 인증 실패', STOPPED='비상정지')
THRESHOLDS=[('tmin','최소 온도 (°C)',-40,80),('tmax','최대 온도 (°C)',-40,80),
            ('hmin','최소 습도 (%)',0,100),('hmax','최대 습도 (%)',0,100),
            ('light','USB 최소 조도 (ADC)',0,1023),('delta','허가증 최소 변화량 (ADC)',1,1023),
            ('dmax','허가증 최대 변화량 (ADC)',1,1023),('lmax','USB 최대 조도 (ADC)',0,1023)]
COMMAND_NAMES={1:'PING',2:'GET_STATUS',3:'GET_CONFIG',16:'START_SCAN',17:'EMERGENCY_STOP',18:'RESET',19:'SET_MODE',20:'ARM',21:'DISARM',32:'SET_THRESHOLD',33:'SET_MOTOR_SPEED',34:'SET_SPEED_SRC',35:'CALIBRATE_LIGHT',36:'SET_PERMIT_RANGE'}
CSV_FIELDS=['time','port','result','reason','board_pass','board_fail']

class App:
    def __init__(self, root):
        self.root=root; root.title('EARTH GATE | Interplanetary Immigration Control')
        root.geometry('1220x820'); root.minsize(1000,760); root.configure(bg=BG)
        self.ser=None; self.parser=Parser(); self.pending=None; self.ready_at=0.; self.ready=False
        self.last_rx=0.; self.status=None; self.config=None; self.state='OFFLINE'; self.progress=0
        self.records=[]; self.buttons=[]; self.arm_button=None; self.angle=0; self.closing=False
        self.port=tk.StringVar(); self.link=tk.StringVar(value='DISCONNECTED'); self.feedback=tk.StringVar(value='COM 포트를 선택해 연결하세요.')
        self.include_telemetry=tk.BooleanVar(value=False); self.threshold_choice=tk.StringVar(value=THRESHOLDS[0][1]); self.threshold_value=tk.StringVar()
        self.range_mode=tk.StringVar(value='외부 광학 인증'); self.range_lo=tk.StringVar(value='100'); self.range_hi=tk.StringVar(value='200')
        self.pwm_value=tk.IntVar(value=128); self.pwm_label=tk.StringVar(value='128 / 255 · 50.2%')
        self.style(); self.build(); self.refresh_ports(); self.update_buttons()
        root.protocol('WM_DELETE_WINDOW', self.close); root.after(30,self.poll); root.after(75,self.animate)

    def style(self):
        s=ttk.Style(self.root); s.theme_use('clam')
        s.configure('.',background=BG,foreground=TEXT,font=('Malgun Gothic',10),fieldbackground=PANEL)
        s.configure('TFrame',background=BG); s.configure('Card.TFrame',background=PANEL)
        s.configure('TLabel',background=BG,foreground=TEXT)
        s.configure('TButton',background=LINE,foreground=TEXT,padding=(9,6),borderwidth=0)
        s.map('TButton',background=[('active','#45647d'),('disabled','#202c38')],foreground=[('disabled','#708397')])
        s.configure('Stop.TButton',background='#a72e40',foreground='white',font=('Malgun Gothic',12,'bold'),padding=9)
        s.map('Stop.TButton',background=[('active','#d34657'),('disabled','#432c36')])
        s.configure('TNotebook',background=BG,borderwidth=0); s.configure('TNotebook.Tab',background=PANEL,foreground=MUTED,padding=(18,9))
        s.map('TNotebook.Tab',background=[('selected',LINE)],foreground=[('selected',CYAN)])
        s.configure('TCombobox',fieldbackground=PANEL,background=LINE,foreground=TEXT,arrowcolor=TEXT)
        s.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',TEXT)])
        self.root.option_add('*TCombobox*Listbox.background',PANEL); self.root.option_add('*TCombobox*Listbox.foreground',TEXT)
        s.configure('TEntry',fieldbackground=PANEL,foreground=TEXT,insertcolor=TEXT)
        s.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=TEXT,rowheight=28,borderwidth=0)
        s.configure('Treeview.Heading',background=LINE,foreground=TEXT); s.map('Treeview',background=[('selected','#365874')])
        s.configure('Horizontal.TProgressbar',background=CYAN,troughcolor=LINE,borderwidth=0)

    def label(self,parent,text='',size=10,color=TEXT,bold=False,bg=BG,**kw):
        return tk.Label(parent,text=text,font=('Malgun Gothic',size,'bold' if bold else 'normal'),fg=color,bg=bg,**kw)
    def button(self,p,text,action,command=True,style='TButton',**pack):
        b=ttk.Button(p,text=text,command=action,style=style); b.pack(**pack)
        if command: self.buttons.append(b)
        return b
    def section(self,parent,title):
        f=tk.Frame(parent,bg=PANEL,padx=15,pady=12); self.label(f,title,10,CYAN,True,PANEL).pack(anchor='w',pady=(0,8)); return f
    def build(self):
        head=tk.Frame(self.root,bg=BG,padx=20,pady=12); head.pack(fill='x')
        left=tk.Frame(head,bg=BG); left.pack(side='left'); self.label(left,'EARTH GATE',24,CYAN,True).pack(anchor='w')
        self.label(left,'INTERPLANETARY IMMIGRATION CONTROL  /  지구 입국 심사 관제센터',9,MUTED).pack(anchor='w')
        right=tk.Frame(head,bg=BG); right.pack(side='right'); self.label(right,'UART 38400 · 8N1',9,MUTED).pack(anchor='e')
        row=tk.Frame(right,bg=BG); row.pack(anchor='e',pady=4)
        self.ports=ttk.Combobox(row,textvariable=self.port,width=12,state='readonly'); self.ports.pack(side='left',padx=4)
        self.button(row,'새로고침',self.refresh_ports,False,side='left',padx=3)
        self.connect_button=self.button(row,'연결',self.toggle_connection,False,side='left',padx=3)
        self.link_label=self.label(right,color=YELLOW,bold=True,textvariable=self.link); self.link_label.pack(anchor='e')
        self.nb=ttk.Notebook(self.root); self.nb.pack(fill='both',expand=True,padx=20,pady=(0,8))
        dash=tk.Frame(self.nb,bg=BG); settings=tk.Frame(self.nb,bg=BG); records=tk.Frame(self.nb,bg=BG); logs=tk.Frame(self.nb,bg=BG)
        for f,n in [(dash,'01  DASHBOARD'),(settings,'02  SETTINGS'),(records,'03  RECORDS'),(logs,'04  UART LOG')]: self.nb.add(f,text=n)
        self.build_dashboard(dash); self.build_settings(settings); self.build_records(records); self.build_logs(logs)
        foot=tk.Frame(self.root,bg=BG,padx=20,pady=5); foot.pack(side='bottom',fill='x',before=self.nb)
        self.label(foot,color=MUTED,textvariable=self.feedback,anchor='w').pack(side='left',fill='x',expand=True)
        self.global_stop=self.button(foot,'■ 비상정지',self.emergency,False,'Stop.TButton',side='right',padx=(8,0))
        self.label(foot,'SOFTWARE STOP ONLY',9,RED,True).pack(side='right')

    def build_dashboard(self,p):
        p.columnconfigure(0,weight=3); p.columnconfigure(1,weight=2); p.rowconfigure(0,weight=1)
        left=tk.Frame(p,bg=BG); left.grid(row=0,column=0,sticky='nsew',padx=(0,8),pady=8)
        right=tk.Frame(p,bg=BG); right.grid(row=0,column=1,sticky='nsew',padx=(8,0),pady=8)
        scan=self.section(left,'01 / BIO-SCAN STATUS'); scan.pack(fill='both',expand=True)
        self.state_label=self.label(scan,'OFFLINE',24,MUTED,True,PANEL); self.state_label.pack()
        self.state_sub=self.label(scan,'연결 대기',12,MUTED,False,PANEL); self.state_sub.pack()
        self.radar=tk.Canvas(scan,bg=PANEL,height=205,highlightthickness=0); self.radar.pack(fill='both',expand=True,pady=3)
        self.bar=ttk.Progressbar(scan,maximum=100); self.bar.pack(fill='x',padx=8)
        self.progress_label=self.label(scan,'검사 진행률  —',10,MUTED,False,PANEL); self.progress_label.pack(pady=4)
        self.reason_label=self.label(scan,'심사 사유: —',11,TEXT,True,PANEL); self.reason_label.pack()
        counts=tk.Frame(left,bg=BG); counts.pack(fill='x',pady=(8,0)); self.count_labels={}
        for key,heading,color in [('passed','APPROVED',GREEN),('failed','DENIED',RED),('total','TOTAL',CYAN)]:
            f=tk.Frame(counts,bg=PANEL,padx=12,pady=8); f.pack(side='left',fill='both',expand=True,padx=3)
            self.label(f,heading,10,MUTED,True,PANEL).pack(); v=self.label(f,'—',22,color,True,PANEL); v.pack(); self.count_labels[key]=v
        sensor=self.section(right,'02 / LIVE TELEMETRY'); sensor.pack(fill='x'); self.sensor_labels={}
        sensor_grid=tk.Frame(sensor,bg=PANEL); sensor_grid.pack(fill='x')
        for i,(key,heading) in enumerate([('temperature','온도 / TEMP'),('humidity','습도 / HUM'),('distance','거리 / DIST'),('light','조도 / ADC'),('pot','가변저항 / ADC'),('pwm','PWM 요청값')]):
            f=tk.Frame(sensor_grid,bg=BG,padx=10,pady=5); f.grid(row=1+i//2,column=i%2,sticky='nsew',padx=3,pady=3); sensor_grid.columnconfigure(i%2,weight=1)
            self.label(f,heading,9,MUTED).pack(anchor='w'); v=self.label(f,'—',17,TEXT,True); v.pack(anchor='w'); self.sensor_labels[key]=v
        self.flags_label=self.label(sensor,'대상 —  |  DHT —',10,MUTED,False,PANEL,justify='left',anchor='w'); self.flags_label.pack(fill='x',pady=4)
        control=self.section(right,'03 / REMOTE CONTROL'); control.pack(fill='x',pady=8)
        for items in [[('자동 모드',19,b'\0'),('수동 모드',19,b'\1'),('검사 시작',16,b'')],[('초기화',18,b''),('상태 요청',2,b''),('PING',1,b'')]]:
            row=tk.Frame(control,bg=PANEL); row.pack(fill='x',pady=2)
            for text,cmd,data in items: self.button(row,text,lambda c=cmd,d=data:self.send(c,d),side='left',fill='x',expand=True,padx=2)
        row=tk.Frame(control,bg=PANEL); row.pack(fill='x',pady=2)
        self.arm_button=self.button(row,'외부 장치 ARM',self.confirm_arm,side='left',fill='x',expand=True,padx=2)
        self.button(row,'DISARM',lambda:self.send(21),side='left',fill='x',expand=True,padx=2)
        self.stop_button=self.button(control,'■  EMERGENCY STOP  /  비상정지',self.emergency,False,'Stop.TButton',fill='x',pady=(6,0))
        self.label(right,'※ ARM은 실제 전원 감지가 아닙니다. 5V 외부 전원 확인 필수.',9,MUTED,wraplength=430,justify='left').pack(anchor='w')

    def build_settings(self,p):
        p.columnconfigure(0,weight=1); p.columnconfigure(1,weight=1)
        a=self.section(p,'04 / INSPECTION THRESHOLDS'); a.grid(row=0,column=0,sticky='nsew',padx=(0,8),pady=12)
        self.config_labels={}
        for key,title,lo,hi in THRESHOLDS:
            r=tk.Frame(a,bg=PANEL); r.pack(fill='x',pady=1); self.label(r,title,10,MUTED,False,PANEL).pack(side='left'); v=self.label(r,'—',13,TEXT,True,PANEL); v.pack(side='right'); self.config_labels[key]=v
        self.button(a,'현재 설정 읽기',lambda:self.send(3),fill='x',pady=(12,6))
        ttk.Combobox(a,textvariable=self.threshold_choice,values=[x[1] for x in THRESHOLDS],state='readonly').pack(fill='x',pady=4)
        ttk.Entry(a,textvariable=self.threshold_value).pack(fill='x',pady=4)
        self.button(a,'선택 기준값 적용',self.apply_threshold,fill='x',pady=4)
        self.button(a,'USB 현재 조도 ±50 보정 (CAL)',lambda:self.send(35),fill='x',pady=4)
        self.label(a,'기준값은 대기 상태에서 변경하세요.\n설정값은 UNO 리셋 시 기본값으로 복귀합니다.',10,MUTED,False,PANEL,justify='left').pack(anchor='w',pady=9)
        b=self.section(p,'05 / MOTOR SPEED CONTROL'); b.grid(row=0,column=1,sticky='nsew',padx=(8,0),pady=12)
        self.source_label=self.label(b,'현재 속도 소스: —',13,TEXT,True,PANEL); self.source_label.pack(anchor='w',pady=6)
        self.button(b,'가변저항 제어 (POT)',lambda:self.send(34,b'\0'),fill='x',pady=4)
        self.button(b,'PC 제어 (PC)',lambda:self.send(34,b'\1'),fill='x',pady=4)
        self.label(b,color=CYAN,bold=True,bg=PANEL,textvariable=self.pwm_label,size=18).pack(pady=(24,8))
        tk.Scale(b,from_=0,to=255,orient='horizontal',variable=self.pwm_value,command=self.pwm_changed,bg=PANEL,fg=TEXT,troughcolor=LINE,highlightthickness=0,showvalue=False).pack(fill='x')
        self.button(b,'PWM 적용',lambda:self.send(33,bytes([self.pwm_value.get()])),fill='x',pady=10)
        self.label(b,'PC 제어 모드에서만 PWM 적용 · 실제 RPM 아님',9,MUTED,False,PANEL).pack(anchor='w',pady=4)
        self.label(b,'06 / PERMIT RANGE',10,CYAN,True,PANEL).pack(anchor='w',pady=(10,4))
        ttk.Combobox(b,textvariable=self.range_mode,values=['외부 광학 인증','USB 모의 검사'],state='readonly').pack(fill='x',pady=2)
        r=tk.Frame(b,bg=PANEL); r.pack(fill='x',pady=3)
        self.label(r,'MIN',10,MUTED,False,PANEL).pack(side='left')
        ttk.Entry(r,textvariable=self.range_lo,width=8).pack(side='left',padx=5)
        self.label(r,'MAX',10,MUTED,False,PANEL).pack(side='left')
        ttk.Entry(r,textvariable=self.range_hi,width=8).pack(side='left',padx=5)
        self.button(b,'허가증 범위 동시 적용',self.apply_range,fill='x',pady=4)
        self.label(b,'외부: LED ON/OFF 차이 · USB: 절대 조도\n실물 측정 후 범위를 보정하세요.',9,MUTED,False,PANEL,justify='left').pack(anchor='w',pady=4)

    def build_records(self,p):
        row=tk.Frame(p,bg=BG); row.pack(fill='x',pady=10)
        self.session_label=self.label(row,'PC 수신 기록: 0건',12,CYAN,True); self.session_label.pack(side='left')
        self.button(row,'CSV 내보내기',self.export,False,side='right')
        f=tk.Frame(p,bg=BG); f.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(f,columns=CSV_FIELDS,show='headings'); scroll=ttk.Scrollbar(f,orient='vertical',command=self.tree.yview); self.tree.configure(yscrollcommand=scroll.set)
        for col,title,w in zip(CSV_FIELDS,['PC 수신 시간','포트','결과','사유','UNO 승인','UNO 거부'],[175,90,120,180,100,100]): self.tree.heading(col,text=title); self.tree.column(col,width=w,anchor='center')
        self.tree.tag_configure('APPROVED',foreground=GREEN); self.tree.tag_configure('DENIED',foreground=RED)
        self.tree.pack(side='left',fill='both',expand=True); scroll.pack(side='right',fill='y')
        self.label(p,'연결 중 수신한 SCAN_RESULT만 기록합니다. UNO 누적값과 PC 기록 건수는 다를 수 있습니다.',10,MUTED).pack(anchor='w',pady=8)

    def build_logs(self,p):
        r=tk.Frame(p,bg=BG); r.pack(fill='x',pady=8)
        ttk.Checkbutton(r,text='주기 센서 패킷(A0) 표시',variable=self.include_telemetry).pack(side='left')
        self.button(r,'로그 지우기',self.clear_log,False,side='right')
        f=tk.Frame(p,bg=BG); f.pack(fill='both',expand=True)
        self.logbox=tk.Text(f,bg='#0b131d',fg=TEXT,font=('Consolas',10),wrap='word',state='disabled',relief='flat',padx=8,pady=8)
        sb=ttk.Scrollbar(f,command=self.logbox.yview); self.logbox.configure(yscrollcommand=sb.set); self.logbox.pack(side='left',fill='both',expand=True); sb.pack(side='right',fill='y')
        for tag,color in [('TX',CYAN),('RX',TEXT),('OK',GREEN),('ERROR',RED),('INFO',YELLOW)]: self.logbox.tag_configure(tag,foreground=color)
        self.label(p,'RX HEX는 CRC 검증에 성공한 패킷을 표시합니다. 손상된 프레임은 파서에서 폐기됩니다.',10,MUTED).pack(anchor='w',pady=8)

    def log(self,msg,tag='INFO'):
        self.logbox.configure(state='normal'); self.logbox.insert('end',f'[{datetime.now():%H:%M:%S.%f}] {msg}\n',tag)
        if int(self.logbox.index('end-1c').split('.')[0])>1600: self.logbox.delete('1.0','201.0')
        self.logbox.see('end'); self.logbox.configure(state='disabled')
    def clear_log(self):
        self.logbox.configure(state='normal'); self.logbox.delete('1.0','end'); self.logbox.configure(state='disabled')
    def refresh_ports(self):
        try:
            from serial.tools import list_ports
            ports=[p.device for p in list_ports.comports()]
        except ImportError: ports=[]; self.feedback.set('pyserial 설치 필요: py -m pip install pyserial')
        self.ports['values']=ports
        if not self.ser and self.port.get() not in ports: self.port.set(ports[0] if ports else '')
    def toggle_connection(self):
        if self.ser:
            if messagebox.askyesno('연결 해제','PC 연결을 해제해도 UNO는 계속 동작합니다.\n연결을 해제하시겠습니까?'): self.disconnect('사용자 연결 종료')
            return
        if not self.port.get(): self.feedback.set('Arduino COM 포트를 선택하세요.'); return
        try:
            import serial
            self.ser=serial.Serial(self.port.get(),38400,timeout=0,write_timeout=.15)
        except (ImportError,OSError,ValueError) as e:
            self.feedback.set(f'연결 실패: {e}'); self.log(str(e),'ERROR'); self.ser=None; return
        self.parser=Parser(); self.pending=None; self.ready=False; self.last_rx=0.; self.ready_at=time.monotonic()+2.5
        self.link.set('BOOTING / UNO 초기화 대기'); self.connect_button.configure(text='연결 해제'); self.ports.configure(state='disabled')
        self.feedback.set('UNO 자동 리셋 가능성: 초기화 대기 중'); self.log(f'OPEN {self.port.get()} 38400 8N1'); self.update_buttons()
    def disconnect(self,reason):
        if self.ser:
            try: self.ser.close()
            except OSError: pass
        self.ser=None; self.ready=False; self.pending=None; self.last_rx=0.; self.status=None; self.config=None
        self.link.set('DISCONNECTED'); self.link_label.configure(fg=YELLOW); self.connect_button.configure(text='연결'); self.ports.configure(state='readonly')
        self.feedback.set(reason+' / 연결 해제는 비상정지가 아닙니다.'); self.log(reason,'ERROR'); self.set_state('OFFLINE','NONE',0)
        for v in (*self.sensor_labels.values(),*self.count_labels.values(),*self.config_labels.values()): v.configure(text='—')
        self.flags_label.configure(text='대상 —  |  DHT —'); self.source_label.configure(text='현재 속도 소스: —'); self.update_buttons()
    def update_buttons(self):
        enabled=bool(self.ser and self.ready and self.pending is None)
        for b in self.buttons: b.configure(state='normal' if enabled else 'disabled')
        if self.arm_button:
            s=self.status or {}; fresh=self.last_rx and time.monotonic()-self.last_rx<2
            self.arm_button.configure(state='normal' if enabled and fresh and s.get('external_enabled') and not s.get('armed') and s.get('state')=='IDLE' and not s.get('present') and not s.get('switch_pressed') else 'disabled')
        for b in (self.stop_button,self.global_stop): b.configure(state='normal' if self.ser and self.ready else 'disabled')
    def send(self,cmd,data=b'',urgent=False):
        if not self.ser or not self.ready: return
        if self.pending:
            if not urgent: self.feedback.set('이전 명령 응답 대기 중'); return
            if self.pending[0]==cmd: self.feedback.set('비상정지 응답 대기 중 / 물리 버튼 사용 가능'); return
            self.log('Emergency command supersedes pending response','INFO'); self.pending=None
        packet=frame(cmd,data)
        try:
            n=self.ser.write(packet)
            if n!=len(packet): raise OSError('partial serial write')
        except OSError as e: self.disconnect(f'전송 실패: {e}'); return
        self.pending=(cmd,time.monotonic()+1.5); self.log('TX '+packet.hex(' ').upper()+'  '+COMMAND_NAMES.get(cmd,''),'TX'); self.feedback.set(COMMAND_NAMES.get(cmd,'CMD')+' 응답 대기'); self.update_buttons()
    def emergency(self): self.send(17,urgent=True)
    def confirm_arm(self):
        if messagebox.askyesno('외부 전원 확인','5V 외부 전원 및 공통 GND, 배선, 기구 안전을 확인했습니까?\n서보 차단기가 움직일 수 있습니다.'):
            self.send(20)
    def pwm_changed(self,_=None):
        v=self.pwm_value.get(); self.pwm_label.set(f'{v} / 255 · {v/255*100:.1f}%')
    def apply_threshold(self):
        idx=next(i for i,x in enumerate(THRESHOLDS) if x[1]==self.threshold_choice.get()); _,_,lo,hi=THRESHOLDS[idx]
        try:
            v=float(self.threshold_value.get()); scale=10 if idx<4 else 1
            if not math.isfinite(v) or not lo<=v<=hi or abs(v*scale-round(v*scale))>1e-6: raise ValueError()
            self.send(32,struct.pack('>Bh',idx,round(v*scale)))
        except ValueError: self.feedback.set(f'허용 범위 {lo}~{hi}, '+('소수 첫째 자리까지' if idx<4 else '정수만 입력'))
    def apply_range(self):
        try:
            lo=int(self.range_lo.get()); hi=int(self.range_hi.get()); mode=int(self.range_mode.get()=='외부 광학 인증')
            if not (mode<=lo<=hi<=1023): raise ValueError()
            self.send(36,struct.pack('>BHH',mode,lo,hi))
        except ValueError: self.feedback.set('범위 오류: MIN ≤ MAX, 외부 1~1023 / USB 0~1023')
    def poll(self):
        if self.closing: return
        now=time.monotonic()
        if self.ser:
            try:
                data=self.ser.read(min(self.ser.in_waiting,4096)) if self.ser.in_waiting else b''
                for cmd,payload in self.parser.feed(data):
                    self.receive(cmd,payload)
                    if not self.ser: break
                if self.ser and not self.ready and now>=self.ready_at:
                    self.ready=True; self.link.set('WAITING FOR TELEMETRY'); self.send(3)
                if self.pending and now>=self.pending[1]:
                    cmd=self.pending[0]; self.pending=None; self.feedback.set('응답 시간 초과: 상태/설정 확인 후 재시도'); self.log(f'TIMEOUT {COMMAND_NAMES.get(cmd,cmd)}','ERROR')
                if self.ready:
                    fresh=self.last_rx and now-self.last_rx<2
                    self.link.set('ONLINE / DATA LIVE' if fresh else 'NO RECENT TELEMETRY'); self.link_label.configure(fg=GREEN if fresh else YELLOW)
                    if not fresh and self.status: self.set_state('STALE','NONE',0)
                self.update_buttons()
            except (OSError,ValueError) as e: self.disconnect(f'통신 오류: {e}')
        self.root.after(30,self.poll)
    def receive(self,cmd,d):
        expected={0x80:1,0x81:2,0x90:2,0xA0:23,0xB0:23,0xB1:6,0xB2:19}
        if cmd==0xB2 and len(d)==15:
            self.feedback.set('구형 펌웨어: PART 9-A 업로드 필요'); self.log('Protocol v1 CONFIG: update firmware to v2','ERROR'); self.disconnect('펌웨어 버전 불일치: PART 9-A 업로드 필요'); return
        if cmd not in expected or len(d)!=expected[cmd]: self.log(f'Unexpected RX CMD={cmd:02X} LEN={len(d)}','ERROR'); return
        if cmd!=0xA0 or self.include_telemetry.get(): self.log('RX '+frame(cmd,d).hex(' ').upper()+'  '+(describe(cmd,d) if cmd not in (0xA0,0xB0) else 'STATUS DATA'),'ERROR' if cmd==0x81 else 'OK' if cmd==0x80 else 'RX')
        if cmd in (0xA0,0xB0): self.last_rx=time.monotonic(); self.render_status(decode_status(d))
        elif cmd==0xB2: self.render_config(decode_config(d))
        elif cmd==0x90:
            st=name(STATES,d[0]); self.set_state(st,name(REASONS,d[1]),100 if st in ('APPROVED','DENIED') else 0)
        elif cmd==0xB1:
            st,r,p,f=struct.unpack('>BBHH',d); result=name(STATES,st); reason=name(REASONS,r)
            self.set_state(result,reason,100); self.set_counts(p,f); self.record_result(result,reason,p,f)
        if self.pending:
            pending=self.pending[0]
            matches=(cmd in (0x80,0x81) and d[0]==pending) or (cmd==0xB0 and pending==2) or (cmd==0xB2 and pending==3)
            if matches:
                self.pending=None; self.feedback.set(describe(cmd,d) if cmd in (0x80,0x81) else '상태 / 설정 수신 완료')
                if cmd==0x80 and pending in (19,32,33,34,35,36): self.send(3)
                self.update_buttons()
    def render_status(self,s):
        self.status=s; self.set_state(s['state'],s['reason'],s['progress']); self.set_counts(s['passed'],s['failed'])
        for k,unit in [('temperature','°C'),('humidity','%'),('distance','cm'),('light',''),('pot',''),('pwm','')]:
            v=s[k]; value='—' if v is None else f'{v:.1f} {unit}' if k in ('temperature','humidity','distance') else f'{v} / 255' if k=='pwm' else str(v)
            self.sensor_labels[k].configure(text=value)
        self.render_permit(s)
        self.source_label.configure(text='현재 속도 소스: '+('PC' if s['pc_speed'] else 'POT'))
    def render_permit(self,s):
        c=self.config or {}
        lo=c.get('delta') if s['armed'] else c.get('light',s['light_min'])
        hi=c.get('dmax') if s['armed'] else c.get('lmax')
        reading=str(s['delta']) if s['permit_valid'] else '—'
        limits=f'{lo}~{hi}' if lo is not None and hi is not None else '—'
        self.flags_label.configure(text=f"대상 {'감지' if s['present'] else '없음'}  |  DHT {'정상' if s['dht_valid'] else '대기/오류'}  |  {'MANUAL' if s['manual'] else 'AUTO'}\n외부 {'ARMED' if s['armed'] else 'OFF'} ({'활성화 가능' if s['external_enabled'] else 'USB MODE'})  |  SW {'눌림' if s['switch_pressed'] else '해제'}\n허가증 {'실시간' if s['state']=='SCANNING' else '최근'} {'Δ ADC' if s['armed'] else 'USB ADC'}: {reading}  |  현재 범위 {limits}")
    def render_config(self,c):
        self.config=c
        for key,v in self.config_labels.items(): v.configure(text=str(c[key]))
        if self.status: self.render_permit(self.status)
        self.source_label.configure(text='현재 속도 소스: '+('PC' if c['pc_speed'] else 'POT')); self.pwm_value.set(c['pc_pwm']); self.pwm_changed()
    def set_state(self,state,reason,progress):
        self.state=state; self.progress=max(0,min(100,progress)); color=COLORS.get(state,MUTED)
        self.state_label.configure(text=state,fg=color); self.state_sub.configure(text=STATE_KR.get(state,'통신 데이터 지연' if state=='STALE' else '연결 대기'),fg=color)
        self.bar['value']=self.progress; self.progress_label.configure(text=f'검사 진행률  {self.progress}%' if state not in ('OFFLINE','STALE') else '검사 진행률  —')
        self.reason_label.configure(text='심사 사유: '+(REASON_KR.get(reason,reason) if state not in ('OFFLINE','STALE') else '—'))
    def set_counts(self,p,f):
        for key,v in [('passed',p),('failed',f),('total',p+f)]: self.count_labels[key].configure(text=str(v))
    def record_result(self,result,reason,p,f):
        rec=dict(zip(CSV_FIELDS,[datetime.now().isoformat(timespec='seconds'),self.port.get(),result,reason,p,f])); self.records.append(rec)
        self.tree.insert('','end',values=list(rec.values()),tags=(result,)); self.tree.yview_moveto(1); self.session_label.configure(text=f'PC 수신 기록: {len(self.records)}건')
        try:
            folder=Path.home()/'EARTH-GATE-logs'; folder.mkdir(exist_ok=True); path=folder/f'results_{datetime.now():%Y%m%d}.csv'
            new=not path.exists() or path.stat().st_size==0
            with path.open('a',encoding='utf-8-sig' if new else 'utf-8',newline='') as out:
                writer=csv.DictWriter(out,fieldnames=CSV_FIELDS)
                if new: writer.writeheader()
                writer.writerow(rec)
        except OSError as e: self.log(f'자동 CSV 저장 실패: {e} (수동 내보내기 가능)','ERROR')
    def export(self):
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile=f'earth_gate_{datetime.now():%Y%m%d_%H%M}.csv')
        if not path: return
        try:
            with open(path,'w',encoding='utf-8-sig',newline='') as out:
                writer=csv.DictWriter(out,fieldnames=CSV_FIELDS); writer.writeheader(); writer.writerows(self.records)
            self.feedback.set(f'CSV 저장 완료: {path}')
        except OSError as e: messagebox.showerror('저장 실패',str(e))
    def animate(self):
        if self.closing: return
        c=self.radar; c.delete('all'); w=max(c.winfo_width(),10); h=max(c.winfo_height(),10); x=w/2; y=h/2; r=max(5,min(w,h)/2-14); color=COLORS.get(self.state,MUTED)
        for k in (.25,.5,.75,1): c.create_oval(x-r*k,y-r*k,x+r*k,y+r*k,outline=LINE,width=1)
        c.create_line(x-r,y,x+r,y,fill=LINE,dash=(3,5)); c.create_line(x,y-r,x,y+r,fill=LINE,dash=(3,5))
        if self.state=='SCANNING':
            self.angle=(self.angle+9)%360; a=math.radians(self.angle); c.create_arc(x-r,y-r,x+r,y+r,start=self.angle-42,extent=42,fill='#23463f',outline=''); c.create_line(x,y,x+r*math.cos(a),y-r*math.sin(a),fill=YELLOW,width=2)
        else: c.create_oval(x-7,y-7,x+7,y+7,outline=color,width=2)
        for i in range(16):
            a=2*math.pi*i/16-math.pi/2; xx=x+r*math.cos(a); yy=y+r*math.sin(a); active=(i<math.ceil(self.progress*16/100)) if self.state=='SCANNING' else self.state in ('APPROVED','DENIED','EMERGENCY_STOP')
            c.create_oval(xx-4,yy-4,xx+4,yy+4,fill=color if active else LINE,outline='')
        c.create_text(x,y+r-18,text='SCAN STATUS VISUAL',fill=MUTED,font=('Consolas',8)); self.root.after(75,self.animate)
    def close(self):
        if self.ser and not messagebox.askyesno('종료','PC 연결을 종료해도 UNO는 계속 동작합니다.\n필요하면 먼저 비상정지 또는 DISARM을 실행하세요.\n종료하시겠습니까?'): return
        self.closing=True
        if self.ser:
            try: self.ser.close()
            except OSError: pass
        self.root.destroy()

if __name__=='__main__':
    import sys
    if '--self-test' in sys.argv: self_test()
    else:
        root=tk.Tk(); App(root); root.mainloop()
