# 원전 방사능 도달 시각 예측 시스템

풍향·풍속 데이터를 활용해, 원전 사고 시 특정 거리(예: 10km)에 방사능이 도달하는 시각을 예측합니다.

## 기능

- **기상 데이터**: Open-Meteo API로 풍향·풍속 조회 (API 키 불필요)
- **확산 모델**: 가우시안 플륨 + 이류 기반 도달 시각·농도·선량 예측
- **유출량 가정**: 후쿠시마 수준 (Cs-137 4×10¹⁰ Bq/s) - config에서 변경 가능

## 설치

```bash
pip install -r requirements.txt
```

## 사용법

### 기본 실행 (고리원전, 10km)

```bash
python run.py
```

### 옵션

```bash
python run.py --plant KR --distance 10
python run.py --lat 37.5 --lon 127.0 -d 10   # 사용자 지정 좌표
```

| 옵션 | 설명 | 기본값 |
|------|------|--------|
| `--plant`, `-p` | 원전 코드 (KR/YK/WS/UJ/SU) | KR |
| `--lat` | 출발 지점 위도 (--lon과 함께 사용) | - |
| `--lon` | 출발 지점 경도 (--lat과 함께 사용) | - |
| `--distance`, `-d` | 목표 거리 (km) | 10 |
| `--target-lat` | 목표 위도 | (풍향 하류로 가정) |
| `--target-lon` | 목표 경도 | (풍향 하류로 가정) |
**`--lat`, `--lon`**을 함께 지정하면 원전 대신 해당 좌표를 출발 지점으로 사용합니다.  
**기상 데이터**: 항상 실시간(Open-Meteo current)으로 조회합니다.

### 원전 코드

- **KR**: 고리
- **YK**: 한빛
- **WS**: 월성
- **UJ**: 한울
- **SU**: 새울

## Azure Functions (REST API)

로컬에서 API 서버 실행:

```bash
func start
```

호출 예시:

```
GET http://localhost:7071/api/predict?plant_code=KR&distance=10
GET http://localhost:7071/api/predict?plant_code=KR&target_lat=35.5&target_lon=129.4
GET http://localhost:7071/api/predict?plant_code=WS&distance=21&dose_rate_usv_h=0.5
```

| 파라미터 | 설명 |
|----------|------|
| `plant_code` (또는 `plant`) | 원전 코드 (KR/YK/WS/UJ/SU) |
| `distance` | 목표 거리 km |
| `target_lat`, `target_lon` | 목표 위경도 |
| `dose_rate_usv_h` | 선택. 선량률(μSv/h) 입력 시 해당 값으로 level 계산 |

응답의 도착 예정시간은 초 단위(`arrival_seconds`). 기상 데이터는 실시간 조회.

Azure 배포: `func azure functionapp publish <앱이름>`

## 학습 데이터 수집

지도학습(회귀) 또는 대리 모델 학습용 데이터 수집:

```bash
python collect_training_data.py --plant KR --distance 10 --count 5
```

- `--count`: 수집 횟수 (1분 간격으로 반복)
- 결과: `training_data.csv` (풍속, 풍향, 예측 도달시각)

## 프로젝트 구조

```
├── config.py              # 설정, 원전 좌표
├── run.py                 # 실행 진입점
├── collect_training_data.py  # 학습 데이터 수집
├── requirements.txt
├── .env.example
├── function_app.py    # Azure Functions 진입점
├── host.json          # Functions 설정
├── local.settings.json # 로컬 설정 (git 제외 권장)
├── sql/               # DB 마이그레이션 (eta_seconds, plant_code 등)
├── src/
│   ├── main.py         # 메인 파이프라인 (CLI)
│   ├── api.py          # API용 예측 함수
│   ├── data_fetchers/  # API 연동
│   │   └── weather_api.py
│   └── dispersion_model/
│       └── model.py    # 확산 모델
```

## 참고

- 본 모델은 단순화된 이류 모델이며, 실제 비상 대응에는 HYSPLIT 등 전문 확산 모델 사용을 권장합니다.
- 학습 데이터 수집용으로 활용 가능합니다.
