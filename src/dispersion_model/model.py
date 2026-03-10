"""
대기 확산 모델 - 풍향/풍속 기반 방사능 도달 시각·농도·선량 예측

가우시안 플륨(Gaussian Plume) + 이류(Advection) 모델
- 풍속으로 이류 시간 계산
- 유출량으로 농도·선량률 계산
"""
import math
from typing import Tuple, Optional
from dataclasses import dataclass


@dataclass
class PredictionResult:
    """예측 결과"""
    arrival_time_seconds: float
    arrival_time_hours: float
    arrival_time_minutes: float
    distance_km: float
    wind_speed_ms: float
    wind_direction_deg: float
    is_downwind: bool
    message: str
    concentration_bq_m3: float = 0  # Bq/m³
    dose_rate_usv_h: float = 0  # μSv/h (구름 피폭)


class DispersionModel:
    """
    풍향/풍속을 이용한 방사능 도달 시각 예측

    가정:
    - 바람이 일정하게 불어옴
    - 목표 지점이 바람 하류(downwind)에 있을 때만 도달
    - 이류(advection)가 지배적 - 확산은 2차적
    """

    def __init__(self, horizontal_diffusion_coef: float = 10.0):
        """
        Args:
            horizontal_diffusion_coef: 수평 확산계수 (m²/s), 대략 5~50 범위
        """
        self.Kh = horizontal_diffusion_coef

    def _sigma_pasquill_d(self, x_m: float) -> Tuple[float, float]:
        """Pasquill D(중립) 안정도 Briggs 공식: σy, σz (m)"""
        x = max(x_m, 100)  # 최소 100m
        sigma_y = 0.08 * x / math.sqrt(1 + 0.0001 * x)
        sigma_z = 0.06 * x / math.sqrt(1 + 0.0015 * x)
        return max(sigma_y, 10), max(sigma_z, 5)

    def _min_downwind_for_lateral_spread(self, y_m: float) -> float:
        """횡방 거리 y_m에 플륨이 닿기 위한 최소 하류 거리 x (m). y_m <= 0 이면 0."""
        if y_m <= 0:
            return 0.0
        x_lo, x_hi = 100.0, 100.0
        while self._sigma_pasquill_d(x_hi)[0] < y_m:
            x_lo, x_hi = x_hi, x_hi * 2
            if x_hi > 1e7:
                return x_hi
        for _ in range(60):
            mid = (x_lo + x_hi) * 0.5
            if self._sigma_pasquill_d(mid)[0] >= y_m:
                x_hi = mid
            else:
                x_lo = mid
        return x_hi

    def predict_arrival(
        self,
        distance_km: float,
        wind_speed_ms: float,
        wind_direction_deg: float,
        target_bearing_deg: float,
        emission_rate_bq_s: Optional[float] = None,
    ) -> PredictionResult:
        """
        원전에서 특정 거리/방향의 목표 지점까지 방사능 도달 시각 예측

        Args:
            distance_km: 원전에서 목표 지점까지 거리 (km)
            wind_speed_ms: 풍속 (m/s)
            wind_direction_deg: 풍향 (도, 바람이 불어오는 방향, 0=N)
            target_bearing_deg: 원전에서 목표 지점의 방위각 (도, 0=N)

        Returns:
            PredictionResult
        """
        # 풍향: 바람이 "어디서" 불어오는가 (meteorological convention)
        # 바람이 북쪽에서 불어오면 0도 = 남쪽으로 이동
        wind_to_direction = (wind_direction_deg + 180) % 360  # 바람이 가는 방향

        # 목표가 바람 하류에 있는지: 방위각 차이
        angle_diff = abs(
            (target_bearing_deg - wind_to_direction + 180) % 360 - 180
        )
        is_downwind = angle_diff <= 90  # 90도 이내면 하류로 간주

        if not is_downwind:
            return PredictionResult(
                arrival_time_seconds=0,
                arrival_time_hours=0,
                arrival_time_minutes=0,
                distance_km=distance_km,
                wind_speed_ms=wind_speed_ms,
                wind_direction_deg=wind_direction_deg,
                is_downwind=False,
                message=f"목표 지점이 바람 하류에 있지 않습니다. (풍향과 목표 방위 차이: {angle_diff:.1f}°)",
            )

        if wind_speed_ms <= 0:
            return PredictionResult(
                arrival_time_seconds=0,
                arrival_time_hours=0,
                arrival_time_minutes=0,
                distance_km=distance_km,
                wind_speed_ms=wind_speed_ms,
                wind_direction_deg=wind_direction_deg,
                is_downwind=True,
                message="풍속이 0이어서 도달 시간을 계산할 수 없습니다.",
            )

        # 각도 반영: 풍향 기준 하류 거리(x_m), 횡방 거리(y_m)
        distance_m = distance_km * 1000
        angle_diff_rad = math.radians(angle_diff)
        cos_a = max(math.cos(angle_diff_rad), 0.01)
        x_m = distance_m * cos_a  # 풍향 방향 유효 거리
        y_m = distance_m * math.sin(angle_diff_rad)  # 횡방 거리

        # 도착 시간: 플륨이 (x_m, y_m)에 실제로 처음 도달하는 시각
        # (중심이 x_m 지나고, 그 위치에서 횡방 확산 σy >= y_m 이 되는 최소 시간)
        x_min = self._min_downwind_for_lateral_spread(y_m)
        x_reach = max(x_m, x_min)
        arrival_time_sec = x_reach / wind_speed_ms
        arrival_time_hours = arrival_time_sec / 3600
        arrival_time_minutes = arrival_time_sec / 60

        # 농도·선량: 하류 거리 x_m에서 σ 계산, 횡방 가우시안 감쇠 적용
        conc_bq = 0.0
        dose_usv = 0.0
        if emission_rate_bq_s and emission_rate_bq_s > 0 and wind_speed_ms > 0:
            sigma_y, sigma_z = self._sigma_pasquill_d(x_m)
            conc_center = emission_rate_bq_s / (math.pi * wind_speed_ms * sigma_y * sigma_z)
            # 가우시안 플륨: C = C_center * exp(-0.5 * (y/σy)²)
            conc_bq = conc_center * math.exp(-0.5 * (y_m / sigma_y) ** 2)
            # Cs-137 구름 피폭: ~0.02 μSv/h per Bq/m³ (ICRP 근사)
            dose_usv = conc_bq * 0.02

        return PredictionResult(
            arrival_time_seconds=round(arrival_time_sec, 2),
            arrival_time_hours=round(arrival_time_hours, 2),
            arrival_time_minutes=round(arrival_time_minutes, 2),
            distance_km=distance_km,
            wind_speed_ms=wind_speed_ms,
            wind_direction_deg=wind_direction_deg,
            is_downwind=True,
            message=f"예상 도달 시간: 약 {arrival_time_sec:.0f}초 ({arrival_time_minutes:.1f}분)",
            concentration_bq_m3=conc_bq,
            dose_rate_usv_h=dose_usv,
        )

    @staticmethod
    def bearing_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        두 위경도 사이의 방위각( bearing ) 계산 (도)

        Returns:
            0~360 도 (0=북, 90=동, 180=남, 270=서)
        """
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlon = lon2 - lon1
        x = math.sin(dlon) * math.cos(lat2)
        y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
        bearing = math.degrees(math.atan2(x, y))
        return (bearing + 360) % 360

    @staticmethod
    def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """두 위경도 사이의 거리 (km) - Haversine 공식"""
        R = 6371  # 지구 반경 km
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        return R * c

    @staticmethod
    def destination_point(
        lat: float, lon: float, distance_km: float, bearing_deg: float
    ) -> Tuple[float, float]:
        """
        출발지에서 거리·방위각으로 도착지 위경도 계산

        Returns:
            (target_lat, target_lon)
        """
        R = 6371  # 지구 반경 km
        lat_rad = math.radians(lat)
        lon_rad = math.radians(lon)
        brng_rad = math.radians(bearing_deg)
        d_rad = distance_km / R
        lat2_rad = math.asin(
            math.sin(lat_rad) * math.cos(d_rad)
            + math.cos(lat_rad) * math.sin(d_rad) * math.cos(brng_rad)
        )
        lon2_rad = lon_rad + math.atan2(
            math.sin(brng_rad) * math.sin(d_rad) * math.cos(lat_rad),
            math.cos(d_rad) - math.sin(lat_rad) * math.sin(lat2_rad),
        )
        return (round(math.degrees(lat2_rad), 6), round(math.degrees(lon2_rad), 6))
