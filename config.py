"""설정 및 상수 정의 (Azure Functions 배포 시 반드시 포함)"""
import os
from pathlib import Path

# 프로젝트 루트
PROJECT_ROOT = Path(__file__).parent

# API 키 (환경변수에서 로드)
DATA_GO_KR_SERVICE_KEY = os.getenv("DATA_GO_KR_SERVICE_KEY", "")

# 후쿠시마 수준 유출량 (Cs-137 기준)
FUKUSHIMA_LEVEL_EMISSION_BQ_S = 4e10  # Bq/s

# 방사선 단계 기준 (μSv/h)
RAD_BASELINE_USV_H = 0.1
RAD_THRESHOLD_CAUTION_USV_H = 0.1
RAD_THRESHOLD_WARNING_USV_H = 1.0
RAD_THRESHOLD_EMERGENCY_USV_H = 1000.0

# 기본 목적지 (target_lat, target_lon 미지정 시 - 현대중공업 울산)
DEFAULT_TARGET_LAT = 35.516769
DEFAULT_TARGET_LON = 129.438013
DEFAULT_TARGET_NAME = "현대중공업 울산"

# 원전 위치 (위도, 경도)
NUCLEAR_PLANT_LOCATIONS = {
    "KR": {"name": "고리", "lat": 35.3202, "lon": 129.2946},
    "YK": {"name": "한빛", "lat": 35.4150, "lon": 126.4239},
    "WS": {"name": "월성", "lat": 35.7135, "lon": 129.4380},
    "UJ": {"name": "한울", "lat": 37.0846, "lon": 129.3895},
    "SU": {"name": "새울", "lat": 35.3367, "lon": 129.3117},
}
