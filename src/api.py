"""API용 예측 함수 - main 로직을 dict 반환 (Azure Functions 등에서 사용)"""
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from config import (
    NUCLEAR_PLANT_LOCATIONS,
    DEFAULT_TARGET_LAT,
    DEFAULT_TARGET_LON,
    DEFAULT_TARGET_NAME,
    FUKUSHIMA_LEVEL_EMISSION_BQ_S,
    RAD_BASELINE_USV_H,
    RAD_THRESHOLD_CAUTION_USV_H,
    RAD_THRESHOLD_WARNING_USV_H,
    RAD_THRESHOLD_EMERGENCY_USV_H,
)
from src.data_fetchers.weather_api import WeatherFetcher
from src.dispersion_model.model import DispersionModel


def _rad_level(baseline: float, dose_usv_h: float) -> str:
    """예상 선량률로 방사선 단계 반환"""
    total = baseline + dose_usv_h
    if total >= RAD_THRESHOLD_EMERGENCY_USV_H:
        return "비상"
    if total >= RAD_THRESHOLD_WARNING_USV_H:
        return "경고"
    if total >= baseline + RAD_THRESHOLD_CAUTION_USV_H:
        return "주의"
    return "정상"


def run_prediction(
    plant: str = "KR",
    source_lat: float = None,
    source_lon: float = None,
    distance: float = 10,
    target_lat: float = None,
    target_lon: float = None,
    dose_rate_usv_h: float = None,
) -> dict:
    """
    예측 실행 후 JSON 직렬화 가능한 dict 반환 (기상 데이터는 항상 실시간)

    Args:
        plant: 원전 코드 (KR/YK/WS/UJ/SU)
        source_lat, source_lon: 출발 지점 (미지정 시 plant 사용)
        distance: 목표 거리 km (target 미지정 시)
        target_lat, target_lon: 목표 위경도 (미지정 시 현대중공업 울산 기본값)
        dose_rate_usv_h: 선택. 입력 시 이 선량률(μSv/h)로 level 계산 및 응답에 사용
    """
    # 출발 지점
    if source_lat is not None and source_lon is not None:
        plant_code = None
        source_name = f"사용자 지정 ({source_lat:.4f}°N, {source_lon:.4f}°E)"
    else:
        plant_code = (plant or "KR").upper()
        loc = NUCLEAR_PLANT_LOCATIONS[plant_code]
        source_lat, source_lon = loc["lat"], loc["lon"]
        source_name = f"{loc['name']}원전 ({plant_code})"

    # 기상 데이터
    weather = WeatherFetcher()
    wind_data = weather.fetch_by_location(source_lat, source_lon)
    wind_speed = wind_data.get("wind_speed_ms", 0)
    wind_dir = wind_data.get("wind_direction_deg", 0)

    model = DispersionModel()

    if target_lat is not None and target_lon is not None:
        # 목표 좌표 지정
        distance_km = DispersionModel.distance_km(
            source_lat, source_lon, target_lat, target_lon
        )
        target_bearing = DispersionModel.bearing_between(
            source_lat, source_lon, target_lat, target_lon
        )
        result = model.predict_arrival(
            distance_km=distance_km,
            wind_speed_ms=wind_speed,
            wind_direction_deg=wind_dir,
            target_bearing_deg=target_bearing,
            emission_rate_bq_s=FUKUSHIMA_LEVEL_EMISSION_BQ_S,
        )
        target_lat_out, target_lon_out = target_lat, target_lon
        target_name = None
    else:
        # 목적지 미지정 시 기본 좌표(현대중공업 울산) 사용
        target_lat_out, target_lon_out = DEFAULT_TARGET_LAT, DEFAULT_TARGET_LON
        target_name = DEFAULT_TARGET_NAME
        distance_km = DispersionModel.distance_km(
            source_lat, source_lon, target_lat_out, target_lon_out
        )
        target_bearing = DispersionModel.bearing_between(
            source_lat, source_lon, target_lat_out, target_lon_out
        )
        result = model.predict_arrival(
            distance_km=distance_km,
            wind_speed_ms=wind_speed,
            wind_direction_deg=wind_dir,
            target_bearing_deg=target_bearing,
            emission_rate_bq_s=FUKUSHIMA_LEVEL_EMISSION_BQ_S,
        )

    baseline = RAD_BASELINE_USV_H
    # 입력된 선량률(μSv/h)이 있으면 그걸로 level 계산, 없으면 모델 예측값 사용
    effective_dose = dose_rate_usv_h if dose_rate_usv_h is not None else result.dose_rate_usv_h
    level = _rad_level(baseline, effective_dose)

    return {
        "source": {
            "name": source_name,
            "lat": source_lat,
            "lon": source_lon,
        },
        "target": {
            "name": target_name,
            "lat": target_lat_out,
            "lon": target_lon_out,
            "distance_km": round(distance_km, 2),
        },
        "wind": {
            "speed_ms": wind_speed,
            "direction_deg": wind_dir,
            "cardinal": wind_data.get("wind_direction_cardinal", ""),
            "data_time": wind_data.get("datetime", ""),
        },
        "prediction": {
            "arrival_seconds": result.arrival_time_seconds,
            "arrival_minutes": result.arrival_time_minutes,
            "arrival_hours": result.arrival_time_hours,
            "concentration_bq_m3": result.concentration_bq_m3,
            "dose_rate_usv_h": effective_dose,
            "model_dose_rate_usv_h": result.dose_rate_usv_h,
            "level": level,
            "is_downwind": result.is_downwind,
            "message": result.message,
        },
    }
