#!/usr/bin/env python3
# ==============================================================================
# 🔍 [bio_task.json 구조 및 문법 정합성 검증 스크립트]
# ------------------------------------------------------------------------------
# work_bio_alarm.py가 bio_task.json을 정상적으로 파싱하고 에러 없이 처리할 수 있는지
# 미리 검증하는 유틸리티 스크립트입니다.
#
# 💻 실행 방법:
#    python3 validate_bio_task.py
# ==============================================================================

import os
import json
import re

# 경로 자동 설정 (메인 스크립트와 동일한 구조)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
TEAM_NAME = "bio"
TASK_FILE = os.path.join(DATA_DIR, f"{TEAM_NAME}_task.json")

# 정규식 및 유효성 규칙 정의
VALID_DAYS = ["월", "화", "수", "목", "금", "토", "일"]
TIME_REGEX = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")  # HH:MM 형식
DATE_REGEX = re.compile(r"^\d{8}$")                    # YYYYMMDD 형식 (8자리 숫자)

def validate_tasks():
    print(f"[*] 검사 대상 Task 파일 경로: {TASK_FILE}")
    
    # 1. 파일 존재 여부 확인
    if not os.path.exists(TASK_FILE):
        print(f"[ERROR] Task 파일이 존재하지 않습니다: {TASK_FILE}")
        return False

    # 2. JSON 문법(Syntax) 검증
    try:
        with open(TASK_FILE, 'r', encoding='utf-8') as f:
            tasks = json.load(f)
        print("[SUCCESS] JSON 문법(Syntax) 검증 통과")
    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON 문법 오류 발생: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] 파일 읽기 실패: {str(e)}")
        return False

    # 3. 루트 데이터 타입 검증 (List 여부)
    if not isinstance(tasks, list):
        print("[ERROR] bio_task.json의 최상위 구조는 리스트([ ... ]) 형태여야 합니다.")
        return False

    print(f"[*] 총 탐색된 Task 개수: {len(tasks)}")
    has_error = False

    # 4. 각 Task별 내부 필드 및 타입 정합성 검사
    for index, task in enumerate(tasks):
        task_id = task.get('id')
        task_name = task.get('name', f"Index {index}")
        
        print(f"\n--- 검사 중 [Task ID: {task_id}, 이름: {task_name}] ---")

        # ID 검사
        if task_id is None:
            print("  [WARN] 'id' 필드가 누락되었습니다.")
        elif task_id == 0:
            print("  [INFO] id가 0이므로 데몬에서 스킵(Skip)되는 항목입니다.")
            continue

        # 시작/종료일 형식 검사 (YYYYMMDD)
        s_date = task.get('start_date', "")
        e_date = task.get('end_date', "")
        if s_date and not DATE_REGEX.match(str(s_date)):
            print(f"  [ERROR] 'start_date' 형식 오류 ('{s_date}'). YYYYMMDD (8자리 숫자) 형식이어야 합니다.")
            has_error = True
        if e_date and not DATE_REGEX.match(str(e_date)):
            print(f"  [ERROR] 'end_date' 형식 오류 ('{e_date}'). YYYYMMDD (8자리 숫자) 형식이어야 합니다.")
            has_error = True

        # 요일 필터 검사 (work_days)
        w_days = task.get('work_days', [])
        if not isinstance(w_days, list):
            print(f"  [ERROR] 'work_days'는 리스트 타입이어야 합니다. (현재 타입: {type(w_days).__name__})")
            has_error = True
        else:
            for day in w_days:
                if day not in VALID_DAYS:
                    print(f"  [ERROR] 유효하지 않은 요일명 '{day}'. 허용 목록: {VALID_DAYS}")
                    has_error = True

        # 알람 시각 검사 (time)
        t_time = task.get('time')
        if not t_time:
            print("  [ERROR] 'time' 필드가 누락되었습니다.")
            has_error = True
        elif not TIME_REGEX.match(str(t_time)):
            print(f"  [ERROR] 'time' 형식 오류 ('{t_time}'). 'HH:MM' (24시간) 형식이어야 합니다.")
            has_error = True

        # 근무 형태 검사 (work_type)
        w_type = task.get('work_type', [])
        if not isinstance(w_type, list):
            print(f"  [ERROR] 'work_type'은 리스트 타입이어야 합니다.")
            has_error = True

        # 주말/휴일 스킵 플래그 검사 (Boolean)
        for b_field in ['skip_on_weekend', 'skip_on_holiday']:
            val = task.get(b_field, False)
            if not isinstance(val, bool):
                print(f"  [ERROR] '{b_field}' 필드는 불리언(true/false) 값이어야 합니다.")
                has_error = True

        # 전날 근무 조건 및 위치 필터 타입 검사
        y_cond = task.get('if_yesterday_was', [])
        if not isinstance(y_cond, list):
            print(f"  [ERROR] 'if_yesterday_was'는 리스트 타입이어야 합니다.")
            has_error = True

        pos = task.get('position', [])
        if not isinstance(pos, list):
            print(f"  [ERROR] 'position'은 리스트 타입이어야 합니다.")
            has_error = True

        # 메시지 타입 검사
        msg = task.get('message')
        if msg is not None and not isinstance(msg, str):
            print(f"  [ERROR] 'message'는 문자열(string) 타입이어야 합니다.")
            has_error = True

    print("\n========================================")
    if has_error:
        print("❌ 검증 결과: 오류가 발견되었습니다. 위 항목을 수정해주세요.")
    else:
        print("✅ 검증 결과: 완벽합니다! 문법 및 데이터 구조에 이상이 없습니다.")
    print("========================================")
    return not has_error

if __name__ == "__main__":
    validate_tasks()
