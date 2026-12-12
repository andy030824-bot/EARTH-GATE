# EARTH GATE PC 관제 프로그램 (PART 8)

Windows PowerShell, Python 3 (Tkinter 포함), pyserial. 기존 PART 7 UART v1 펌웨어와 호환된다. 기존 `pc/uart_test.py`를 같은 디렉터리에 유지한다. PART 7 수정본이 포함된 배포본이다. Arduino 코드는 변경하지 않는다.

```powershell
py -m pip install -r .\pc\requirements.txt
py .\pc\earth_gate.py
```

COM 포트 선택 → 연결. 기존 시리얼 모니터와 uart_test.py는 먼저 종료한다. 포트를 열면 UNO가 리셋될 수 있어 약 2.5초의 초기화 대기 시간이 있다. 정상 수신 시 ONLINE / DATA LIVE 표시. 필요 시 상태 요청, PING, 현재 설정 읽기를 이용한다.

- DASHBOARD: 센서값, 상태, 진행률, UNO 승인·거부 횟수, 모드, 원격 명령. 레이더는 상태 시각화이며 방향 측정값이 아니다.
- SETTINGS: 읽어 온 기준값, 기준값 한 항목씩 적용, USB 조도 보정, 속도 소스, PWM 적용. 온도/습도는 소수 첫째 자리, ADC는 정수. UNO가 범위 및 최소/최대 관계를 검사한다. PC PWM은 요청값이며 RPM이 아니다.
- RECORDS: 연결 중 수신한 SCAN_RESULT 이벤트만 기록. PC 수신 시각을 사용한다. CSV는 사용자 홈의 `EARTH-GATE-logs/results_YYYYMMDD.csv`에 추가 저장되고, 현재 실행 기록은 별도 내보내기 가능하다. 연결 중 놓친 이벤트는 복구하지 못한다. UNO 카운터와 설정은 리셋 시 초기화된다.
- UART LOG: TX 및 CRC 검증에 성공한 RX HEX, ACK/NACK, 타임아웃. A0 주기 데이터 출력은 선택 사항이다. CRC 손상 패킷 자체는 로그에 표시하지 않는다.

## 안전 및 오류

외부 어댑터가 없으면 ENABLE_EXTERNAL_ACTUATORS=false 유지, 신호선 분리 상태 유지. ARM은 펌웨어 활성화 가능 플래그와 IDLE/대상 없음/스위치 해제 상태에서만 선택 가능하다. 실제 외부 전압을 검출하지 않는다. 전원, 공통 GND, 배선과 기구를 확인한 뒤 ARM 사용. 소프트웨어 비상정지는 안전 인증된 정지 장치가 아니다. PC 연결 해제 또는 프로그램 종료는 UNO를 정지시키지 않는다. 실제 위험 시 물리적 전원을 안전하게 차단한다. 응답 타임아웃 후 상태와 설정을 확인하고 필요한 경우 재시도한다. 비상정지 버튼은 이전 명령 응답 대기 중에도 전송할 수 있지만 통신 성공은 보장되지 않는다.

## 오프라인 자체 테스트

```powershell
py .\pc\earth_gate.py --self-test
py .\pc\test_gui.py
```

첫 테스트는 기존 CRC/프레임/디코딩 검사. 두 번째는 Tkinter 창과 모의 시리얼 객체를 사용한 센서값, ACK, 설정 갱신, 비상정지 우선 송신, CSV, 타임아웃, 연결 해제 검사다. 실제 UNO 테스트를 대체하지 않는다.
