"""Azure Functions - 방사능 도달 시각 예측 API + PostgreSQL 저장"""
# Azure에서 프로젝트 루트를 path에 넣어 src 패키지를 찾을 수 있게 함
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import os
import json
import urllib.request
import azure.functions as func

# psycopg2 없어도 앱은 로드되도록 (배포 후 함수 목록에 predict 표시)
try:
    import psycopg2
except ImportError:
    psycopg2 = None  # type: ignore

# run_prediction은 predict 호출 시에만 import (로드 시 src.api 실패해도 함수 목록에 predict 표시)
app = func.FunctionApp()


def get_time_code(eta_remaining_min: float) -> str:
    if eta_remaining_min >= 45:
        return "T-60"
    elif eta_remaining_min >= 25:
        return "T-30"
    elif eta_remaining_min >= 15:
        return "T-20"
    elif eta_remaining_min >= 5:
        return "T-10"
    else:
        return "T-5"


def insert_prediction_and_maybe_queue(result: dict):
    """PostgreSQL에 저장. (prediction_id 또는 None, db_error 메시지 또는 None) 반환."""
    if psycopg2 is None:
        return None, None
    conn_str = os.environ.get("PG_CONN_STR")
    if not conn_str:
        return None, None

    plant_code = result["source"]["name"]
    distance_km = float(result["target"]["distance_km"])
    wind_dir_deg = float(result["wind"]["direction_deg"])
    wind_speed_mps = float(result["wind"]["speed_ms"])
    arrival_seconds = float(result["prediction"]["arrival_seconds"])
    is_downwind = bool(result["prediction"]["is_downwind"])

    eta_seconds = arrival_seconds if (is_downwind and arrival_seconds > 0) else None
    eta_minutes = eta_seconds / 60.0 if eta_seconds is not None else None
    time_code = get_time_code(eta_minutes) if eta_minutes is not None else None

    try:
        with psycopg2.connect(conn_str) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO eta_prediction
                      (plant_code, predicted_at, eta_seconds, distance_km, wind_dir_deg, wind_speed_mps, time_code)
                    VALUES
                      (%s, now(), %s, %s, %s, %s, %s)
                    RETURNING id, predicted_at;
                    """,
                    (plant_code, eta_seconds, distance_km, wind_dir_deg, wind_speed_mps, time_code),
                )
                prediction_id, predicted_at = cur.fetchone()
                # alert_queue 사용 시: eta_seconds 기준으로 T-60/T-30/T-20/T-10 알람 INSERT (필요 시 구현)
                conn.commit()
                return prediction_id, None
    except Exception as e:
        return None, str(e)


@app.route(route="predict", methods=["GET", "POST"], auth_level=func.AuthLevel.ANONYMOUS)
def predict(req: func.HttpRequest) -> func.HttpResponse:
    """
    GET /api/predict?plant_code=KR&distance=10&target_lat=35.5&target_lon=129.4&dose_rate_usv_h=0.5
    POST /api/predict + JSON body: {"plant_code":"KR","distance":10,"target_lat":35.52,"target_lon":129.44,"dose_rate_usv_h":0.5}
    plant_code(또는 plant)로 원전 코드 지정. dose_rate_usv_h(μSv/h) 선택 입력 시 해당 선량률로 level 계산.
    기상 데이터는 항상 실시간 조회. PG_CONN_STR·psycopg2 있으면 PostgreSQL에 저장.
    """
    if req.method == "POST" and req.get_body():
        try:
            body = req.get_json()
        except (ValueError, TypeError):
            body = {}
        plant = (body.get("plant_code") or body.get("plant") or req.params.get("plant_code") or req.params.get("plant") or "KR").upper()
        distance = float(body.get("distance") or req.params.get("distance") or 10)
        target_lat = body.get("target_lat") or req.params.get("target_lat")
        target_lon = body.get("target_lon") or req.params.get("target_lon")
        dose_rate_usv_h = body.get("dose_rate_usv_h") or req.params.get("dose_rate_usv_h")
        if target_lat is not None:
            target_lat = float(target_lat)
        if target_lon is not None:
            target_lon = float(target_lon)
        if dose_rate_usv_h is not None:
            dose_rate_usv_h = float(dose_rate_usv_h)
    else:
        plant = (req.params.get("plant_code") or req.params.get("plant") or "KR").upper()
        distance = float(req.params.get("distance", 10))
        target_lat = req.params.get("target_lat")
        target_lon = req.params.get("target_lon")
        dose_rate_usv_h = req.params.get("dose_rate_usv_h")
        if target_lat is not None:
            target_lat = float(target_lat)
        if target_lon is not None:
            target_lon = float(target_lon)
        if dose_rate_usv_h is not None:
            dose_rate_usv_h = float(dose_rate_usv_h)

    try:
        from src.api import run_prediction
        result = run_prediction(
            plant=plant,
            distance=distance,
            target_lat=target_lat,
            target_lon=target_lon,
            dose_rate_usv_h=dose_rate_usv_h,
        )
        prediction_id, db_error = insert_prediction_and_maybe_queue(result)
        result["prediction_id"] = prediction_id
        result["psycopg2_available"] = psycopg2 is not None
        result["db_error"] = db_error

        # plant_code + eta(초) 형식으로 webhook 전송
        webhook_url = "http://20.196.201.166:5000/api/webhook/eta"
        eta_sec = result.get("prediction", {}).get("arrival_seconds", 0)
        payload = json.dumps({"plant_code": plant, "eta": eta_sec}).encode("utf-8")
        webhook_req = urllib.request.Request(webhook_url, data=payload, method="POST", headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(webhook_req, timeout=10)
        except Exception:
            pass

        return func.HttpResponse(
            body=json.dumps(result, ensure_ascii=False),
            mimetype="application/json",
            status_code=200,
        )
    except Exception as e:
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}, ensure_ascii=False),
            mimetype="application/json",
            status_code=500,
        )
