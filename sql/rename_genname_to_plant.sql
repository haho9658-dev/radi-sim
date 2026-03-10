-- eta_prediction 테이블: 원전 코드 컬럼명 → plant_code 로 변경
-- 현재 컬럼명에 맞는 한 줄만 실행 (나머지는 주석 처리)

ALTER TABLE eta_prediction RENAME COLUMN plant TO plant_code;

-- 컬럼이 genname 인 경우 (위 주석 처리 후 아래 사용):
-- ALTER TABLE eta_prediction RENAME COLUMN genname TO plant_code;

-- 컬럼이 ginname 인 경우 (위 주석 처리 후 아래 사용):
-- ALTER TABLE eta_prediction RENAME COLUMN ginname TO plant_code;
