"""
원전 사고 시 방사능 도달 시각 예측 - 메인 파이프라인

사용 예:
  python -m src.main --plant KR --distance 10
  python -m src.main --plant WS --distance 5 --target-lat 37.1 --target-lon 129.3
"""
import argparse
from pathlib import Path
import sys

# 프로젝트 루트
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from config import (
    NUCLEAR_PLANT_LOCATIONS,
    FUKUSHIMA_LEVEL_EMISSION_BQ_S,
    RAD_BASELINE_USV_H,
    RAD_THRESHOLD_CAUTION_USV_H,
    RAD_THRESHOLD_WARNING_USV_H,
    RAD_THRESHOLD_EMERGENCY_USV_H,
)
from src.data_fetchers.weather_api import WeatherFetcher
from src.dispersion_model.model import DispersionModel


def _rad_level(baseline: float, dose_usv_h: float) -> str:
    """예상 선량률로 방사선 단계 반환 (총량 = baseline + plume)"""
    total = baseline + dose_usv_h
    if total >= RAD_THRESHOLD_EMERGENCY_USV_H:
        return "비상"
    if total >= RAD_THRESHOLD_WARNING_USV_H:
        return "경고"
    if total >= baseline + RAD_THRESHOLD_CAUTION_USV_H:
        return "주의"
    return "정상"


def main():
    parser = argparse.ArgumentParser(
        description="원전 사고 시 풍향/풍속 기반 방사능 도달 시각 예측"
    )
    parser.add_argument(
        "--plant",
        "-p",
        default="KR",
        type=lambda x: x.upper() if x else "KR",
        choices=list(NUCLEAR_PLANT_LOCATIONS.keys()),
        help="원전 코드 (--lat/--lon 미지정 시 사용, 대소문자 구분 없음)",
    )
    parser.add_argument(
        "--lat",
        type=float,
        default=None,
        help="방사능 출발 지점 위도 (--lon과 함께 지정 시 원전 대신 사용)",
    )
    parser.add_argument(
        "--lon",
        type=float,
        default=None,
        help="방사능 출발 지점 경도 (--lat과 함께 지정 시 원전 대신 사용)",
    )
    parser.add_argument(
        "--distance",
        "-d",
        type=float,
        default=10,
        help="목표 지점까지 거리 (km)",
    )
    parser.add_argument(
        "--target-lat",
        type=float,
        default=None,
        help="목표 위도 (미지정 시 풍향 기준으로만 판단)",
    )
    parser.add_argument(
        "--target-lon",
        type=float,
        default=None,
        help="목표 경도 (미지정 시 풍향 기준으로만 판단)",
    )
    args = parser.parse_args()

    # 출발 지점: 사용자 지정 좌표 또는 원전
    if args.lat is not None and args.lon is not None:
        source_lat, source_lon = args.lat, args.lon
        source_name = f"사용자 지정 ({source_lat:.4f}°N, {source_lon:.4f}°E)"
        plant_code = None
    else:
        plant_code = args.plant.upper()
        plant_info = NUCLEAR_PLANT_LOCATIONS[plant_code]
        source_lat, source_lon = plant_info["lat"], plant_info["lon"]
        source_name = f"{plant_info['name']}원전 ({plant_code})"

    print("=" * 60)
    print(f"방사능 도달 시각 예측 - 출발 지점: {source_name}")
    if plant_code:
        print(f"  원전 위치: {source_lat:.4f}°N, {source_lon:.4f}°E")
    print("=" * 60)

    # 1. 기상 데이터 (풍향, 풍속)
    print("\n[1] 기상 데이터 조회 중...")
    weather = WeatherFetcher()
    wind_data = weather.fetch_by_location(source_lat, source_lon)
    if "error" in wind_data:
        print(f"  경고: {wind_data['error']}")
    wind_speed = wind_data.get("wind_speed_ms", 0)
    wind_dir = wind_data.get("wind_direction_deg", 0)
    data_time = wind_data.get("datetime", "")
    print(f"  조회 위치: {source_lat:.4f}°N, {source_lon:.4f}°E")
    print(f"  풍속: {wind_speed:.2f} m/s")
    print(f"  풍향: {wind_dir:.0f}° ({wind_data.get('wind_direction_cardinal', '')})")
    if data_time:
        print(f"  예보 기준 시각: {data_time} (KST)")
    else:
        print(f"  예보 기준: 실시간 (최신)")
    print(f"  출처: {wind_data.get('source', '')}")

    # 2. 바람 방향
    wind_to_direction = (wind_dir + 180) % 360  # 바람이 가는 방향 (하류)
    wind_from_direction = wind_dir  # 바람이 불어오는 방향 (상류)

    print(f"\n[2] 바람 방향: {wind_to_direction:.0f}° (하류) / 반대: {wind_from_direction:.0f}° (상류)")
    print(f"  유출량 가정: 후쿠시마 수준 (Cs-137 {FUKUSHIMA_LEVEL_EMISSION_BQ_S:.0e} Bq/s)")

    model = DispersionModel()

    # 3. 내 위치 입력 시 → 해당 위치 도달 시각·농도·선량
    if args.target_lat is not None and args.target_lon is not None:
        target_lat, target_lon = args.target_lat, args.target_lon
        distance_km = DispersionModel.distance_km(source_lat, source_lon, target_lat, target_lon)
        target_bearing = DispersionModel.bearing_between(source_lat, source_lon, target_lat, target_lon)

        print(f"\n[3] 내 위치 도달 시각 예측")
        print(f"  원전에서 내 위치까지: 약 {distance_km:.1f} km")

        result = model.predict_arrival(
            distance_km=distance_km,
            wind_speed_ms=wind_speed,
            wind_direction_deg=wind_dir,
            target_bearing_deg=target_bearing,
            emission_rate_bq_s=FUKUSHIMA_LEVEL_EMISSION_BQ_S,
        )

        print(f"\n  ★ 내 위치 ({target_lat:.4f}°N, {target_lon:.4f}°E):")
        if result.is_downwind and result.arrival_time_seconds > 0:
            print(f"     예상 도달: 약 {result.arrival_time_seconds:.0f}초 후")
            if result.concentration_bq_m3 > 0:
                print(f"     예상 농도: {result.concentration_bq_m3:.2e} Bq/m³ (Cs-137)")
                print(f"     예상 선량률: {result.dose_rate_usv_h:.2f} μSv/h (구름 피폭)")
                # 목표 지점 예측: 해당 위치 자연방사선 기준 사용 (원전 avg 아님)
                baseline = RAD_BASELINE_USV_H
                level = _rad_level(baseline, result.dose_rate_usv_h)
                print(f"     [단계] {level}")
        else:
            print(f"     도달하지 않음 (바람이 반대 방향으로 불어감)")

    else:
        # 3. 목표 미지정 시 → 하류 10km / 상류 10km
        print("\n[3] 도달 시각 예측 (각 방향 10km 지점)")
        result_downwind = model.predict_arrival(
            distance_km=args.distance,
            wind_speed_ms=wind_speed,
            wind_direction_deg=wind_dir,
            target_bearing_deg=wind_to_direction,
            emission_rate_bq_s=FUKUSHIMA_LEVEL_EMISSION_BQ_S,
        )
        result_upwind = model.predict_arrival(
            distance_km=args.distance,
            wind_speed_ms=wind_speed,
            wind_direction_deg=wind_dir,
            target_bearing_deg=wind_from_direction,
            emission_rate_bq_s=FUKUSHIMA_LEVEL_EMISSION_BQ_S,
        )

        print(f"\n  ▶ 바람이 부는 방향 {args.distance}km (하류):")
        if result_downwind.is_downwind and result_downwind.arrival_time_seconds > 0:
            print(f"     예상 도달: 약 {result_downwind.arrival_time_seconds:.0f}초 후")
            if result_downwind.concentration_bq_m3 > 0:
                print(f"     예상 농도: {result_downwind.concentration_bq_m3:.2e} Bq/m³")
                print(f"     예상 선량률: {result_downwind.dose_rate_usv_h:.2f} μSv/h")
                # 목표 지점 예측: 해당 위치 자연방사선 기준 사용
                baseline = RAD_BASELINE_USV_H
                level = _rad_level(baseline, result_downwind.dose_rate_usv_h)
                print(f"     [단계] {level}")
        else:
            print(f"     {result_downwind.message}")

        print(f"\n  ▶ 바람 반대 방향 {args.distance}km (상류):")
        if result_upwind.is_downwind:
            print(f"     예상 도달: 약 {result_upwind.arrival_time_seconds:.0f}초 후")
        else:
            print(f"     도달하지 않음 (바람이 반대 방향으로 불어감)")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
