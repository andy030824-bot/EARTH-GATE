# EARTH GATE

**외계 생명체 자동 입국 심사 시스템**  
2026학년도 마이크로컨트롤러 응용 기말 프로젝트

## 프로젝트 소개

Arduino UNO와 PC 관제 프로그램을 연동하여 외계인의 지구 입국을 심사하는 모의 시스템이다. 초음파센서로 대상을 감지하고 온습도와 입국허가증의 광학 특성을 검사한다. 심사 결과에 따라 차단기와 상태 표시 장치를 제어하며, PC에서 센서값과 검사 기록을 확인할 수 있다.

## 주요 기능

- 자동·수동 입국 심사 및 FSM 기반 상태 관리
- 초음파센서를 이용한 대상 감지, DHT22 온습도 검사
- 릴레이로 제어하는 검사 LED와 LDR을 이용한 반투명·불투명 허가증 구분
- DC 모터 회전형 스캐너 및 가변저항/PC PWM 속도 제어
- 서보모터 차단기, NeoPixel 진행률, 상태 LED와 부저
- 물리 버튼의 외부 인터럽트 및 PC 명령을 이용한 소프트웨어 비상정지
- CRC-8을 포함한 양방향 UART 통신, ACK/NACK 및 상태·검사 이벤트
- PC GUI 실시간 모니터링, 기준값 변경, 검사 기록 CSV 저장, UART 로그

## 하드웨어 구성

Arduino UNO (ATmega328P), HC-SR04, DHT22, LDR, B10K 가변저항, 택트 스위치, 상태 LED 3개, 검사 LED, 부저, NeoPixel 링, SG90 서보모터, TB6612FNG, DC 기어모터, 5V 릴레이 모듈, 외부 DC 5V/3A 어댑터를 사용한다.

| Arduino 핀 | 연결 대상 |
|---|---|
| D0/D1 | USB 시리얼 통신 |
| D2 | 비상정지 버튼 (INPUT_PULLUP) |
| D3 / D4 | HC-SR04 ECHO / TRIG |
| D5 / D7 / D8 / D9 | TB6612 PWMA / AIN1 / AIN2 / STBY |
| D6 | 릴레이 IN (HIGH 트리거) |
| D10 | 서보모터 신호 |
| D11 | 부저 |
| D12 | NeoPixel DIN (직렬저항 경유) |
| A0 / A1 / A2 | 가변저항 / LDR 분압 / DHT22 DATA |
| A3 / A4 / A5 | 녹색 / 황색 / 적색 상태 LED (직렬저항 경유) |

전원은 UNO USB 5V와 외부 어댑터 5V를 분리하고 GND만 공통으로 연결한다. 센서와 TB6612 로직은 UNO 5V, 서보·NeoPixel·TB6612 VM·릴레이 DC+ 및 COM은 외부 5V를 사용한다. 검사 LED는 릴레이 NO와 직렬저항을 통해 연결한다.

## 시스템 동작

```mermaid
flowchart TD
    A[IDLE: 검사 대기] -->|대상 감지 및 검사 시작| B[SCANNING: 3초 검사]
    B -->|검사 조건 충족| C[APPROVED: 차단기 개방]
    B -->|검사 조건 불충족| D[DENIED: 입국 거부]
    C --> E[WAIT_CLEAR: 대상 이탈 대기]
    D --> E
    E -->|대상 이탈| A
    F[EMERGENCY_STOP: 비상정지] -->|스위치 해제 후 RESET| E
```

모든 정상 상태에서 비상정지 요청을 처리한다. 외부 장치 ARM 상태에서는 LED 점등 전후의 LDR ADC 변화량을 사용하며, USB 모의 검사에서는 절대 ADC값을 사용한다. 각 검사 결과는 PC에 전송된다.

### 최종 기본 설정

| 항목 | 값 |
|---|---|
| 온도 / 습도 허용 범위 | 10~40 °C / 15~90 % |
| USB 절대 조도 | 15~850 ADC |
| 외부 광학 인증 | 15~200 Δ ADC |
| 서보 차단기 | 닫힘 10° / 열림 100° |
| 검사 시간 / 결과 표시 시간 | 3000 ms / 2000 ms |
| UART | 38400 bps, 8N1 |

## 설치 및 실행 (Windows)

VS Code + PlatformIO, Python 3 (Tkinter 포함)이 필요하다. 프로젝트 루트에서 아래 명령을 실행한다.

```powershell
git clone https://github.com/andy030824-bot/EARTH-GATE.git
cd EARTH-GATE
pio run
pio run -t upload
py -m pip install -r .\pc\requirements.txt
py .\pc\earth_gate.py
```

`pio`가 PATH에 없으면 PlatformIO IDE의 Build/Upload 버튼 또는 설치된 `platformio.exe`의 전체 경로를 사용한다. 다른 시리얼 모니터나 UART 콘솔은 먼저 종료한다.

1. 외부 전원과 배선, 공통 GND, 차단기 및 회전판의 간섭 여부를 확인한다.
2. 외부 5V 어댑터와 UNO USB를 연결하고 PC 관제 프로그램에서 COM 포트를 선택하여 연결한다.
3. 검사 구역을 비우고 비상정지 스위치를 해제한 상태에서 ARM을 선택한다.
4. 허가증을 넣은 뒤 대상을 배치하고 자동 모드 또는 수동 검사 시작 버튼으로 검사한다.
5. 결과와 사유를 확인하고 대상을 제거하여 대기 상태로 복귀한다.

최종 펌웨어는 외부 장치 활성화가 가능한 상태로 설정되어 있다. USB 전원만으로 시험할 때는 `include/config.h`의 `ENABLE_EXTERNAL_ACTUATORS`를 `false`로 바꿔 다시 업로드하고 외부 장치 신호선과 TB6612 로직 전원을 분리한다. ARM은 실제 외부 전압을 감지하지 않는다.

## PC 관제 화면

| 탭 | 기능 |
|---|---|
| DASHBOARD | 실시간 센서, 상태, 진행률, 원격 명령 |
| SETTINGS | 기준값, 허가증 범위, PWM 속도 설정 |
| RECORDS | 검사 결과, 거부 사유, CSV 내보내기 |
| UART LOG | TX/RX 프레임, ACK/NACK 및 통신 로그 |

UART 콘솔과 오프라인 테스트:

```powershell
py .\pc\uart_test.py COM7
py .\pc\earth_gate.py --self-test
py .\pc\test_gui.py
```

COM7은 예시이며 실제 연결 포트로 변경한다. 오프라인 테스트는 실제 하드웨어 검증을 대체하지 않는다.

## UART 통신

```text
STX(02) | CMD | LEN | DATA | CRC8 | ETX(03)
```

CRC-8 다항식은 `0x07`, 초기값은 `0x00`이며 CMD, LEN, DATA를 대상으로 계산한다. 자세한 명령 및 응답 구조는 [UART 통신 명세](docs/protocol.md)를 참고한다.

## 프로젝트 구조

```text
EARTH-GATE/
├── platformio.ini
├── include/         # 핀 설정 및 헤더
├── src/             # FSM, 센서, 구동 장치, UART
├── pc/              # GUI, UART 콘솔 및 테스트
├── docs/            # 통신 명세 및 사용 설명서
└── README.md
```

- [PC 관제 프로그램 사용 설명서](docs/pc_manual.md)
- [UART 통신 명세](docs/protocol.md)

## 통합 테스트 및 한계

2026-12-14 실물 통합 테스트에서 관제 화면 기준 총 16건(승인 13건, 거부 3건)의 검사 결과를 확인했다. 거부는 검사 조건에 따른 결과이며 장치 고장을 뜻하지 않는다. 정상 허가증의 조도 변화량 23 ADC가 확인되었다. 이 기록은 인증 정확도를 측정한 통계적 시험은 아니다.

본 시스템은 교육용 모형이다. 카드 미삽입 여부를 별도로 감지하지 않으며 광학 범위 판정은 실제 신원 인증을 보장하지 않는다. 회전판과 레이더 화면은 검사 상태를 시각화하며 실제 방향이나 RPM을 측정하지 않는다. 설정과 UNO 누적 카운터는 리셋 시 초기화된다. 비상정지는 물리적 전원 차단 기능이 아닌 소프트웨어 방식이므로 위험 상황에서는 전원을 안전하게 차단해야 한다.
