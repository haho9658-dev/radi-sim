"""
학습 데이터 수집 스크립트

풍향, 풍속, 예측 도달시각을 CSV로 저장합니다.
지도학습(회귀) 또는 대리 모델(Surrogate) 학습에 활용 가능합니다.
"""
import csv
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from config import NUCLEAR_PLANT_LOCATIONS
from src.data_fetchers.weather_api import WeatherFetcher
from src.dispersion_model.model import DispersionModel


def collect_one_sample(plant_code: str, distance_km: float = 10) -> dict:
    """한 번의 샘플 수집"""
    plant = NUCLEAR_PLANT_LOCATIONS[plant_code.upper()]
    lat, lon = plant["lat"], plant["lon"]

    weather = WeatherFetcher()
    wind = weather.fetch_for_plant(plant_code)
    wind_speed = wind.get("wind_speed_ms", 0)
    wind_dir = wind.get("wind_direction_deg", 0)

    # 풍향 하류 방향으로 도달 시각 예측
    target_bearing = (wind_dir + 180) % 360
    model = DispersionModel()
    result = model.predict_arrival(
        distance_km=distance_km,
        wind_speed_ms=wind_speed,
        wind_direction_deg=wind_dir,
        target_bearing_deg=target_bearing,
    )

    return {
        "timestamp": datetime.now().isoformat(),
        "plant_code": plant_code,
        "plant_name": plant["name"],
        "lat": lat,
        "lon": lon,
        "distance_km": distance_km,
        "wind_speed_ms": wind_speed,
        "wind_direction_deg": wind_dir,
        "arrival_time_seconds": result.arrival_time_seconds,
        "arrival_time_minutes": result.arrival_time_minutes,
        "arrival_time_hours": result.arrival_time_hours,
        "is_downwind": result.is_downwind,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--plant", "-p", default="KR", choices=list(NUCLEAR_PLANT_LOCATIONS.keys()))
    parser.add_argument("--distance", "-d", type=float, default=10)
    parser.add_argument("--output", "-o", default="training_data.csv")
    parser.add_argument("--count", "-n", type=int, default=1, help="수집 횟수 (반복 시 간격 1분)")
    args = parser.parse_args()

    output_path = ROOT / args.output
    file_exists = output_path.exists()

    with open(output_path, "a", newline="", encoding="utf-8") as f:
        writer = None
        for i in range(args.count):
            sample = collect_one_sample(args.plant, args.distance)
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=sample.keys())
                if not file_exists or f.tell() == 0:
                    writer.writeheader()
            writer.writerow(sample)
            print(f"[{i+1}/{args.count}] 수집 완료: 풍속={sample['wind_speed_ms']:.2f} m/s, "
                  f"도달={sample['arrival_time_seconds']:.0f}초")

            if i < args.count - 1 and args.count > 1:
                import time
                time.sleep(60)  # 1분 간격

    print(f"\n저장: {output_path}")


if __name__ == "__main__":
    main()
