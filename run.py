"""실행 진입점 - 프로젝트 루트에서 python run.py 로 실행"""
import sys
from pathlib import Path

# 프로젝트 루트를 path에 추가
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

# src.main 모듈 실행
from src.main import main

if __name__ == "__main__":
    main()
