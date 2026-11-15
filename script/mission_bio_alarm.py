#!/usr/bin/env python3
# ==============================================================================
# 💡 [TEST MODE 사용법 및 수동 검증 가이드]
# ------------------------------------------------------------------------------
# 스크립트 실행 시 뒤에 '대상날짜(YYYY/MM/DD)' 파라미터를 넘기면,
# 무한 루프(데몬)를 돌지 않고 해당 날짜의 JSON 데이터를 즉시 파싱하여
# 'ntfy.sh/sbhtest' 채널로 실제 메시지를 딱 한 번 발송한 뒤 종료됩니다.
#
# 💻 실행 예시 (터미널 입력):
#    python3 mission_bio_alarm.py 2026/12/05
#
# ※ 테스트 모드에서는 근무형태별 발송 시간(07:30 / 16:30)을 검사하지 않습니다.
#    해당 날짜에 실제로 어떤 메시지가 만들어지는지만 검증합니다.
# ==============================================================================
# ⚙️ [systemd 데몬 서비스 등록 및 관리 가이드]
# ------------------------------------------------------------------------------
# 1) 서비스 파일 생성 및 편집:
#    sudo vi /etc/systemd/system/sbh_bio_mission_alarm.service
#
# 2) 파일 내용 붙여넣기 (아래 6줄 복사):
#    [Unit]
#    Description=SBH Bio Mission Alarm Daemon
#    After=network.target
#
#    [Service]
#    ExecStart=/usr/bin/python3 /home/oxisnail/work/git/sbh/script/mission_bio_alarm.py
#    Restart=always
#    User=oxisnail
#
#    [Install]
#    WantedBy=multi-user.target
#
# 3) 데몬 명령어 가이드:
#    sudo systemctl daemon-reload               # systemd 설정 리로드
#    sudo systemctl enable sbh_bio_mission_alarm # 부팅 시 자동 시작 등록
#    sudo systemctl start sbh_bio_mission_alarm  # 서비스 즉시 시작
#    sudo systemctl status sbh_bio_mission_alarm # 서비스 상태 확인
#    sudo systemctl restart sbh_bio_mission_alarm # 서비스 재시작
# ==============================================================================

import os
import sys
import datetime
import time
import json
import requests
import socket
import base64

# ==============================================================================
# CONFIGURATION PART (경로 자동화 및 환경 설정)
# ==============================================================================
TEAM_NAME = "bio"  # "bio" 또는 "power" 등 팀명 지정

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
LOG_DIR = os.path.join(BASE_DIR, 'logs')


# 현재 연도를 자동으로 가져옴 (예: 2026)
CURRENT_YEAR = datetime.datetime.now().strftime("%Y")

# 미션 파일명 및 스케줄 캐시 파일명 정의 (연도 자동 반영)
JSON_MISSION_FILE = os.path.join(DATA_DIR, f"mission_{CURRENT_YEAR}_{TEAM_NAME}.json")
JSON_SCHEDULE_FILE = os.path.join(DATA_DIR, f"schedule_{CURRENT_YEAR}_{TEAM_NAME}.json")


LOG_FILE = os.path.join(LOG_DIR, f"mission_{TEAM_NAME}_alarm.log")

# 업무별 알림 발송 시간 설정 (HH:MM 형식, 24시간제)
DAY_WORK_ALERT_TIME = "07:30"     # 주간 / 당직 근무 시 알림 시간
NIGHT_WORK_ALERT_TIME = "16:30"   # 야간 근무 시 알림 시간

#NTFY_WORK_URL = f"https://ntfy.sh/sbh{TEAM_NAME}mission"  # sbhbiomission 등
NTFY_WORK_URL = f"https://ntfy.sh/sbhmission"  # sbhbiomission 등
NTFY_TEST_URL = "https://ntfy.sh/sbhtest"
NTFY_SYSTEM_URL = "https://ntfy.sh/oxinotify"
# ==============================================================================

def get_hostname():
    """현재 시스템의 호스트네임 반환"""
    try:
        return socket.gethostname()
    except:
        return "unknown"



SCRIPT_NAME = os.path.basename(__file__)

def log_message(msg):
    """타임스탬프와 스크립트명을 함께 로그에 기록"""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] [{SCRIPT_NAME}] {msg}"

    print(log_line)

    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(log_line + "\n")
    except:
        pass



def send_system_error_ntfy(title, error_msg):
    """스크립트 장애 발생 시 oxinotify 채널로 장치 호스트네임을 포함하여 즉시 발송"""
    hostname = get_hostname()
    payload = f"사유: {error_msg}\n\n- from '{hostname}'"

    utf8_title = title.encode('utf-8')
    base64_title = base64.b64encode(utf8_title).decode('utf-8')

    headers = {
        "Title": f"=?utf-8?B?{base64_title}?=",
        "Priority": "default",
        "Tags": "warning,computer"
    }
    try:
        requests.post(NTFY_SYSTEM_URL, data=payload.encode('utf-8'), headers=headers, timeout=10)
    except Exception as e:
        log_message(f"[ERROR-NOTIFY-FAIL] 시스템 장애 알림 전송 실패: {str(e)}")

def send_ntfy_message(url, message):
    """ntfy 채널로 가공된 텍스트 메시지 전송"""
    try:
        res = requests.post(url, data=message.encode('utf-8'), timeout=10)
        if res.status_code == 200:
            log_message(f"- NTFY.SH 전송 완료 (Target: {url.split('/')[-1]})")
            return True
        else:
            log_message(f"- NTFY.SH 전송 실패 (Status: {res.status_code})")
            return False
    except Exception as e:
        log_message(f"- NTFY.SH 통신 에러: {str(e)}")
        return False

def make_weekday_str(date_str, weekday_val):
    try:
        parts = date_str.split('/')
        month_day = f"{parts[1]}/{parts[2]}"
        val_str = str(weekday_val).strip()

        if val_str in ["월", "화", "수", "목", "금", "토", "일"]:
            return f"{month_day}({val_str})"

        weekday_map = {
            "1": "일", "2": "월", "3": "화", "4": "수",
            "5": "목", "6": "금", "7": "토"
        }
        w_char = weekday_map.get(val_str, "")

        return f"{month_day}({w_char})" if w_char else month_day
    except:
        return date_str

def process_schedule(target_day, is_test=False, alert_time=None):
    """스케줄 JSON의 근무형태를 읽고, 비번/휴무가 아니면 미션 JSON의 내용을 파싱하여 발송"""

    # 1. 스케줄 JSON 파일 존재 여부 및 근무형태 확인
    if not os.path.exists(JSON_SCHEDULE_FILE):
        err = f"스케줄 JSON 캐시 파일이 존재하지 않습니다: {JSON_SCHEDULE_FILE}"
        log_message(err)
        send_system_error_ntfy("⚠️ [Mission 데몬] 스케줄 파일 누락", err)
        return

    try:
        with open(JSON_SCHEDULE_FILE, "r", encoding="utf-8") as f:
            schedule_data = json.load(f)
    except Exception as e:
        err = f"스케줄 JSON 데이터 파싱에 실패했습니다: {str(e)}"
        log_message(err)
        send_system_error_ntfy("⚠️ [Mission 데몬] 스케줄 JSON 파싱 에러", err)
        return

    if target_day not in schedule_data:
        log_message(f"[검색결과] {target_day} 날짜에 해당하는 스케줄 데이터가 없습니다.")
        return

    day_schedule = schedule_data[target_day]
    work_type = day_schedule.get("work_type", "").strip()
    weekday = day_schedule.get("weekday", "")





    log_message(f"[검색결과] 대상날짜: {target_day} / 근무형태: {work_type}")

    # ==========================================================
    # 실제 데몬 모드에서만 근무형태 및 알림시간 검사
    # 테스트 모드에서는 근무형태와 관계없이
    # 해당 날짜의 미션 내용을 확인한다.
    # ==========================================================
    if not is_test:

        # 비번 / 휴무 / 빈 근무형태는 실제 발송하지 않음
        if work_type in ["비번", "휴무", "-", ""]:
            log_message(
                f"- 금일 근무 형태가 '{work_type}'이므로 "
                f"미션 메시지 전송을 건너뜁니다."
            )
            return

        # 근무형태별 알림 시간
        if work_type in ["주간", "당직"]:
            expected_alert_time = DAY_WORK_ALERT_TIME

        elif work_type == "야간":
            expected_alert_time = NIGHT_WORK_ALERT_TIME

        else:
            log_message(
                f"- 알 수 없는 근무형태 '{work_type}'이므로 "
                f"전송하지 않습니다."
            )
            return

        # 현재 시간이 해당 근무형태의 발송시간인지 확인
        if alert_time != expected_alert_time:
            log_message(
                f"- 근무형태 '{work_type}'의 알림시간은 "
                f"{expected_alert_time}이므로 "
                f"현재 {alert_time}에는 전송하지 않습니다."
            )
            return

    else:
        # 테스트 모드에서는 근무형태와 관계없이 미션 확인
        log_message(
            f"[TEST] 근무형태 '{work_type}'와 관계없이 "
            f"{target_day} 날짜의 미션을 확인합니다."
        )

    # ==========================================================
    # 미션 JSON 파일 읽기
    # ==========================================================
    if not os.path.exists(JSON_MISSION_FILE):
        err = f"미션 JSON 파일이 존재하지 않습니다: {JSON_MISSION_FILE}"
        log_message(err)
        send_system_error_ntfy("⚠️ [Mission 데몬] 미션 파일 누락", err)
        return

    try:
        with open(JSON_MISSION_FILE, "r", encoding="utf-8") as f:
            mission_data = json.load(f)
    except Exception as e:
        err = f"미션 JSON 데이터 파싱에 실패했습니다: {str(e)}"
        log_message(err)
        send_system_error_ntfy("⚠️ [Mission 데몬] 미션 JSON 파싱 에러", err)
        return

    schedule_dict = mission_data.get("schedule", {})
    missions = schedule_dict.get(target_day, [])

    if not missions:
        log_message(f"- {target_day} 날짜에 등록된 특이업무/미션이 없습니다.")
        return





    # 3. 메시지 빌드 및 전송
    date_display = make_weekday_str(target_day, weekday)
    hostname = get_hostname()

    mission_lines = "\n".join([f"• {mission}" for mission in missions])
    message_body = (
        f"[오늘의_업무 {date_display} - {work_type}]\n\n"
        f"{mission_lines}\n\n"
        f"From_{hostname}"
    )

    log_message(f"[BUILD MESSAGE]\n{message_body}\n")

    target_url = NTFY_TEST_URL if is_test else NTFY_WORK_URL
    send_ntfy_message(target_url, message_body)


def run_daemon():
    """07:30 / 16:30 알림 시간에만 실제 작업 수행"""
    log_message("### 미션 알림 데몬 기동 ###")

    last_checked_date = {
        DAY_WORK_ALERT_TIME: "",
        NIGHT_WORK_ALERT_TIME: ""
    }

    while True:
        try:
            now = datetime.datetime.now()
            current_minute_str = now.strftime("%H:%M")

            # ==========================================================
            # 알림 시간이 아니면 아무 작업도 하지 않음
            # 로그도 남기지 않음
            # ==========================================================
            if current_minute_str not in [
                DAY_WORK_ALERT_TIME,
                NIGHT_WORK_ALERT_TIME
            ]:
                time.sleep(30)
                continue

            now_day = now.strftime("%Y/%m/%d")

            # ==========================================================
            # 같은 날짜/시간에 중복 실행 방지
            # ==========================================================
            if last_checked_date[current_minute_str] == now_day:
                time.sleep(30)
                continue

            last_checked_date[current_minute_str] = now_day

            # ==========================================================
            # 여기서부터 실제 작업
            # ==========================================================
            log_message(
                f"[⏱️ ALARM TIME] {now_day} {current_minute_str}"
            )

            process_schedule(
                now_day,
                is_test=False,
                alert_time=current_minute_str
            )

            time.sleep(30)

        except Exception as e:
            err = f"데몬 메인 루프 내부 치명적 예외 발생: {str(e)}"
            log_message(err)
            send_system_error_ntfy(
                "🚨 [Mission 데몬] 루프 크래시",
                err
            )
            time.sleep(30)







if __name__ == "__main__":
    if len(sys.argv) > 1:
        input_date = sys.argv[1]  # 날짜만 입력받음 (예: python3 mission_bio_alarm.py 2026/09/07)

        log_message("==================================================")
        log_message(f"🎯 [수동 검증 모드] 파라미터가 감지되었습니다.")
        log_message(f"🎯 대상 날짜: {input_date}")
        log_message("==================================================")

        process_schedule(input_date, is_test=True)
    else:
        try:
            run_daemon()
        except Exception as fatal_err:
            err_text = f"최상단 메인 데몬 프로세스 사망: {str(fatal_err)}"
            log_message(f"[FATAL] {err_text}")
            send_system_error_ntfy("🚨 [Mission 데몬] 프로세스 사망", err_text)
