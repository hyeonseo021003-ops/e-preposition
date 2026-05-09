# e-preposition (Elevator Pre-positioning)

출입 인증 이벤트를 받아 **엘리베이터를 미리 로비에 대기**시키고 거주자의 목적층을 **사전 등록(pre-register)** 해서 대기시간을 줄이는 스마트 엘리베이터 스케줄러.

## 동작 흐름

1. 거주자가 공동현관에서 카드/지문/게스트코드로 인증 → `AuthEvent` 발생
2. 과거 인증 이력 기반으로 **시간대×층별 가중치 W** 산출 (혼잡도)
3. 각 엘리베이터 차량 후보에 대해 우선순위 `P = W / D` 계산 (D = 차량과 로비 거리)
4. P 최대인 차량을 선택 → PLC에 명령 전송
   - `idle_lobby` : 로비에 미리 대기
   - `register_destination` : 거주자 층 미리 등록
   - 사용자별 보행시간 **이동평균(MA)** 으로 예측 도착 시각 계산
   - 예측 보행시간이 `MAX_PRE_WAIT_SEC` 초과 시 `cancel_pre_wait`
5. **Passive 모드** : 게스트 코드 또는 비전형 시간대 인증이면 사전 호출 안 함 (오발 비용 회피)

## 핵심 모듈

- `core/scheduler.py` — `schedule_for_auth()` 메인 스케줄러, 차량 선택, PLC 명령 생성
- `core/congestion.py` — 시간×층 가중치 빌드 (`build_floor_hour_weights`)
- `core/walking_ma.py` — 사용자별 보행시간 이동평균
- `core/plc_mock.py` — PLC (엘리베이터 제어기) 목 (실 PLC 연동 인터페이스)
- `core/models.py` — `AuthEvent`, `ElevatorCarState`, `BuildingConfig`, `PLCCommand` 등 도메인 모델
- `core/exceptions.py` — `MAX_PRE_WAIT_SEC`, `MIN_FLOOR_DISTANCE` 같은 상수

## 시뮬레이션 / 평가 / 웹

- `sim/` — 시나리오 시뮬레이션 (`run.py`, `scenario.py`)
- `eval/` — 대기시간 감소 메트릭 + 시각화 (`metrics.py`, `plot_wait_reduction.py`)
- `web/server.py` — stdlib HTTP 서버 + 정적 시뮬레이터 (`/api/scenario` 엔드포인트)
- `scripts/generate_dataset.py` — 합성 데이터셋 생성기 (인증 이벤트 / 엘리베이터 스냅샷)

## 실행

```bash
pip install -r requirements.txt

# 데이터셋 생성 (data/ 는 .gitignore — 직접 생성 필요)
PYTHONPATH=. python -m e_preposition.scripts.generate_dataset

# 시뮬레이션
PYTHONPATH=. python -m e_preposition.sim

# 웹 시뮬레이터 (브라우저)
PYTHONPATH=. python -m e_preposition.web
# → http://127.0.0.1:8765/

# 대기시간 감소 평가
PYTHONPATH=. python -m e_preposition.eval
```

## 가정

- 건물: `num_floors=20`, `num_cars=2`, `lobby_floor=1` (`BuildingConfig` 기본값)
- 인증 종류: `RESIDENT`(주민) / `GUEST_CODE`(게스트)
- 거주자별 보행시간 분포는 `data/auth_week.jsonl` 의 과거 인증 이벤트 기반

## 한계 & 향후

- PLC 실 연동 미구현 (목으로 대체)
- 가중치 산출에 요일/계절성 미반영 — 시간(hour)만 사용
- 다층 로비/지하 주차장 등 비표준 진입은 미고려
