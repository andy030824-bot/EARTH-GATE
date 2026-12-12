# EARTH GATE PC 관제 프로그램 (PART 9-A)

Windows PowerShell, Python 3 (Tkinter 포함), pyserial. UART v2 펌웨어와 함께 사용한다. `pc/uart_test.py`를 같은 디렉터리에 유지한다. 기존 v1 펌웨어와 혼용하지 않는다.

```powershell
py -m pip install -r .\pc\requirements.txt
py .\pc\earth_gate.py
```

COM 포트 선택 → 연결. 기존 시리얼 모니터와 uart_test.py는 먼저 종료한다. 포트를 열면 UNO가 리셋될 수 있어 약 2.5초의 초기화 대기 시간이 있다. 정상 수신 시 ONLINE / DATA LIVE 표시. 필요 시 상태 요청, PING, 현재 설정 읽기를 이용한다.

- DASHBOARD: 센서값, 상태, 진행률, UNO 승인·거부 횟수, 모드, 원격 명령. 레이더는 상태 시각화이며 방향 측정값이 아니다.
- SETTINGS: 읽어 온 기준값, 기준값 한 항목씩 적용, USB 조도 보정(현재 값 ±50), 허가증 범위 동시 적용(USB 절대 ADC 또는 외부 Δ ADC), 속도 소스, PWM 적용. 온도/습도는 소수 첫째 자리, ADC는 정수. UNO가 범위 및 최소/최대 관계를 검사한다. PC PWM은 요청값이며 RPM이 아니다.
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

## 허가증 인증 테스트 및 보정
1. 외부 전원 없는 경우 ENABLE_EXTERNAL_ACTUATORS=false 유지. SETTINGS에서 USB 모의 검사 범위를 선택하고 현재 LDR 값이 범위 안에 들어가도록 설정한다. 수동 모드에서 대상 감지 후 검사 시작. 정상 온습도에서 승인 확인.
2. 같은 LDR 상태를 유지하고 현재 값보다 높은 범위, 낮은 범위를 차례로 설정해 INVALID_PERMIT 확인. 값이 0 또는 1023으로 포화되면 중간 조도 환경에서 진행한다. 검사 종료 및 대상 제거 후 범위를 변경한다.
3. 외부 전원 연결과 ARM 후에는 외부 광학 인증 범위가 적용된다. 허가증을 먼저 삽입하고 검사를 시작해 끝까지 유지한다. DASHBOARD의 최근 Δ ADC를 정식 허가증/불투명 위조/미소지 각각 여러 번 기록하고 분포가 분리되는지 확인한다. USB 보정은 외부 인증을 보정하지 않는다.
4. 정식 허가증 측정값을 포함하면서 나머지 상태를 제외하는 범위를 설정한다. 겹치면 카드 필름, 차광, LED-LDR 방향 및 간격을 먼저 변경한다. 설정은 재부팅 시 초기화되므로 최종 보정값을 기록하고 나중에 펌웨어 기본값에 반영한다.
5. UART 콘솔 `range usb 350 850`, `range optical 100 200`, `config`로도 설정할 수 있다. 최솟값>최댓값은 NACK BAD_VALUE.
