-- eta_prediction 테이블 (도착 예정시간은 초 단위: eta_seconds)
-- 기존 테이블이 있다면 migrate_eta_to_seconds.sql 로 마이그레이션 후 사용

CREATE TABLE IF NOT EXISTS eta_prediction (
    id              BIGSERIAL PRIMARY KEY,
    plant_code      VARCHAR(100) NOT NULL,
    predicted_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    eta_seconds     DOUBLE PRECISION,   -- 도착 예정 시간(초), NULL = 하류 아님 또는 미도달
    distance_km     DOUBLE PRECISION NOT NULL,
    wind_dir_deg     DOUBLE PRECISION NOT NULL,
    wind_speed_mps   DOUBLE PRECISION NOT NULL,
    time_code       VARCHAR(10)        -- T-60, T-30, T-20, T-10 등
);
