-- 도착 예정시간 컬럼 eta_seconds 추가 (초 단위)
-- 1. eta_seconds 컬럼 추가 (필수)
ALTER TABLE eta_prediction
  ADD COLUMN IF NOT EXISTS eta_seconds DOUBLE PRECISION;

-- 2. (선택) 기존에 eta_minutes 컬럼이 있는 경우만 실행. 없으면 "column eta_minutes does not exist" 에러 발생
-- UPDATE eta_prediction SET eta_seconds = eta_minutes * 60.0 WHERE eta_minutes IS NOT NULL AND eta_seconds IS NULL;

-- (선택) eta_minutes 컬럼 제거: ALTER TABLE eta_prediction DROP COLUMN IF EXISTS eta_minutes;
