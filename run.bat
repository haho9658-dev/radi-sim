@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   방사능 도달 시각 예측 (내 위치)
echo ========================================
echo.

echo [원전 선택]
echo   KR = 고리    YK = 한빛    WS = 월성
echo   UJ = 한울    SU = 새울
echo.
set /p PLANT="원전 코드 입력 (기본 KR): "
if "%PLANT%"=="" set PLANT=KR

echo.
echo [내 위치 입력 - 위도/경도]
echo   예: 서울 37.5665 126.9780 / 부산 35.1796 129.0756
echo   구글맵에서 우클릭 - 좌표 복사로 확인 가능
echo.
set /p MY_LAT="위도 입력: "
set /p MY_LON="경도 입력: "

set PYTHON_CMD=python run.py --plant %PLANT%

if "%MY_LAT%"=="" goto :use_default
if "%MY_LON%"=="" goto :use_default
goto :use_coords

:use_coords
echo.
echo 원전: %PLANT% / 내 위치: %MY_LAT%°N, %MY_LON%°E (실시간 기상)
echo.
%PYTHON_CMD% --target-lat %MY_LAT% --target-lon %MY_LON%
goto :done

:use_default
echo.
echo 위도와 경도 모두 입력해주세요. 기본 10km 하류/상류 결과를 표시합니다.
%PYTHON_CMD% --distance 10

:done

echo.
pause
