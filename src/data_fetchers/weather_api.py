"""기상 데이터 수집 - 풍향, 풍속"""
import requests
from datetime import datetime
from typing import Optional
import sys
from pathlib import Path

# 프로젝트 루트를 path에 추가
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import DATA_GO_KR_SERVICE_KEY, NUCLEAR_PLANT_LOCATIONS


class WeatherFetcher:
    """풍향/풍속 데이터 수집 (Open-Meteo 기본, 공공데이터포털 선택)"""

    def __init__(self, use_korean_api: bool = False):
        """
        Args:
            use_korean_api: True면 공공데이터포털 기상청 API 사용 (API 키 필요)
        """
        self.use_korean_api = use_korean_api and bool(DATA_GO_KR_SERVICE_KEY)

    def fetch_by_location(
        self, lat: float, lon: float, datetime_str: Optional[str] = None
    ) -> dict:
        """
        위도/경도로 풍향, 풍속 조회 (Open-Meteo - API 키 불필요)

        Args:
            lat, lon: 위도, 경도
            datetime_str: 지정 시 해당 시각 데이터 (YYYY-MM-DD HH:MM 또는 YYYY-MM-DDTHH:MM). None이면 실시간

        Returns:
            {"wind_speed_ms": float, "wind_direction_deg": float, "wind_direction_cardinal": str, "source": str, "datetime": str}
        """
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "wind_speed_unit": "ms",  # m/s
            "timezone": "Asia/Seoul",
        }

        if datetime_str:
            # 지정 시각: hourly API 사용 (형식: YYYY-MM-DD HH:MM 또는 YYYY-MM-DDTHH:MM)
            dt_clean = datetime_str.strip().replace(" ", "T", 1)
            params["hourly"] = "wind_speed_10m,wind_direction_10m"
            params["start_hour"] = dt_clean
            params["end_hour"] = dt_clean
        else:
            params["current"] = "wind_speed_10m,wind_direction_10m"

        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            if datetime_str:
                hourly = data.get("hourly", {})
                times = hourly.get("time", [])
                if times:
                    wind_speed = hourly.get("wind_speed_10m", [0])[0]
                    wind_dir = hourly.get("wind_direction_10m", [0])[0]
                    data_time = times[0]
                else:
                    wind_speed, wind_dir, data_time = 0, 0, ""
            else:
                current = data.get("current", {})
                wind_speed = current.get("wind_speed_10m", 0)
                wind_dir = current.get("wind_direction_10m", 0)
                data_time = current.get("time", "")

            return {
                "wind_speed_ms": wind_speed,
                "wind_direction_deg": wind_dir,
                "wind_direction_cardinal": self._deg_to_cardinal(wind_dir),
                "source": "open-meteo",
                "datetime": data_time,
            }
        except Exception as e:
            return {
                "wind_speed_ms": 0,
                "wind_direction_deg": 0,
                "wind_direction_cardinal": "N",
                "source": "open-meteo",
                "datetime": "",
                "error": str(e),
            }

    def fetch_for_plant(
        self, plant_code: str, datetime_str: Optional[str] = None
    ) -> dict:
        """원전 코드로 해당 위치의 풍향/풍속 조회"""
        loc = NUCLEAR_PLANT_LOCATIONS.get(plant_code.upper())
        if not loc:
            return {"error": f"Unknown plant code: {plant_code}"}
        result = self.fetch_by_location(loc["lat"], loc["lon"], datetime_str)
        result["plant"] = loc["name"]
        return result

    @staticmethod
    def _deg_to_cardinal(deg: float) -> str:
        """각도를 16방위로 변환"""
        directions = [
            "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"
        ]
        idx = round(deg / 22.5) % 16
        return directions[idx]
