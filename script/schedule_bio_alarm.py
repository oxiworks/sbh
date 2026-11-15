#!/usr/bin/env python3
# ==============================================================================
# 💡 [TEST MODE 사용법 및 수동 검증 가이드]
# ------------------------------------------------------------------------------
# 스크립트 실행 시 뒤에 '대상날짜(YYYY/MM/DD)'와 '시간(시)' 파라미터를 넘기면,
# 무한 루프(데몬)를 돌지 않고 해당 날짜의 JSON 데이터를 즉시 파싱하여 
# 'ntfy.sh/sbhtest' 채널로 실제 메시지를 딱 한 번 발송한 뒤 종료됩니다.
#
# 💻 실행 예시 (터미널 입력):
#    python3 bio_gisu_alarm.py 2026/12/29 07  (주간/당직 테스트)
#    python3 bio_gisu_alarm.py 2026/12/30 16  (야간 테스트)
#
# ==============================================================================
# ⚙️ [systemd 데몬 서비스 등록 및 관리 가이드]
# ------------------------------------------------------------------------------
# 1) 서비스 파일 생성 및 편집:
#    sudo vi /etc/systemd/system/ sbh_bio_schedule_alarm.service
#
# 2) 파일 내용 붙여넣기 (아래 6줄 복사):
#    [Unit]
#    Description=SBH Bio Schedule Alarm Daemon
#    After=network.target
#
#    [Service]
#    ExecStart=/usr/bin/python3 /home/oxisnail/work/git/sbh/script/schedule_bio_alarm.py
#    Restart=always
#    User=oxisnail
#
#    [Install]
#    WantedBy=multi-user.target
#
# 3) 데몬 명령어 가이드:
#    sudo systemctl daemon-reload        # systemd 설정 리로드
#    sudo systemctl enable sbh_bio_schedule_alarm # 부팅 시 자동 시작 등록
#    sudo systemctl start sbh_bio_schedule_alarm  # 서비스 즉시 시작
#    sudo systemctl status sbh_bio_schedule_alarm # 서비스 상태 확인
#    sudo systemctl restart sbh_bio_schedule_alarm # 서비스 재시작
# ==============================================================================



import os
import sys
import datetime
import time
import json
import requests
import socket
import base64
import subprocess


# ==============================================================================
# CONFIGURATION PART (경로 자동화 및 환경 설정)
# ==============================================================================
# 1. 🌟 이 변수 하나만 변경하면 아래 모든 경로와 NTFY 채널이 자동으로 매핑됩니다.
TEAM_NAME = "bio"  # "bio" 또는 "power" 등 팀명 지정

# 2. 파일 시스템 기반 디렉터리 동적 정의
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
LOG_DIR = os.path.join(BASE_DIR, 'logs')

# 현재 연도를 자동으로 가져옴 (상단에 정의되어 있지 않다면 추가 필요)
CURRENT_YEAR = datetime.datetime.now().strftime("%Y")

# 3. 팀별 맞춤 파일 및 로그 자동 바인딩
# (예: /home/oxisnail/script/data/schedule_{CURRENT_YEAR}_bio.json)
JSON_CACHE_FILE = os.path.join(DATA_DIR, f"schedule_{CURRENT_YEAR}_{TEAM_NAME}.json")
LOG_FILE = os.path.join(LOG_DIR, f"schedule_{TEAM_NAME}_alarm.log")


# 4. 업무별 알림 발송 시간 설정 (HH:MM 형식, 24시간제)
DAY_WORK_ALERT_TIME = "07:30"     # 주간 / 당직 근무 시 알림 시간
NIGHT_WORK_ALERT_TIME = "16:30"   # 야간 근무 시 알림 시간

# 5. NTFY 채널 설정
NTFY_WORK_URL = f"https://ntfy.sh/sbh{TEAM_NAME}"  # 정상 알림 채널 (sbhbio, sbhpower 등)
NTFY_TEST_URL = "https://ntfy.sh/sbhtest"         # 테스트 모드 전송 채널
NTFY_SYSTEM_URL = "https://ntfy.sh/oxinotify"      # 시스템 에러 알림 채널
# ==============================================================================

def get_hostname():
    """현재 시스템의 호스트네임 반환"""
    try:
        return socket.gethostname()
    except:
        return "unknown"


SCRIPT_NAME = os.path.basename(__file__)

def log_message(msg):
    """타임스탬프와 실제 스크립트명을 함께 로그에 기록"""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] [{SCRIPT_NAME}] {msg}"

    print(log_line)

    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(log_line + "\n")
    except Exception:
        pass


def send_system_error_ntfy(title, error_msg):
    """스크립트 장애 발생 시 oxinotify 채널로 장치 호스트네임을 포함하여 즉시 발송"""
    hostname = get_hostname()
    payload = f"사유: {error_msg}\n\n- from '{hostname}'"

    # 한글 깨짐 방지를 위한 RFC 2047 Base64 타이틀 인코딩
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

        # 엑셀 표준 요일 규격 반영 (1: 일, 2: 월, 3: 화, 4: 수, 5: 목, 6: 금, 7: 토)
        weekday_map = {
            "1": "일",
            "2": "월",
            "3": "화",
            "4": "수",
            "5": "목",
            "6": "금",
            "7": "토"
        }
        w_char = weekday_map.get(val_str, "")
        
        return f"{month_day}({w_char})" if w_char else month_day
    except:
        return date_str





def process_schedule(target_day, is_test=False, alert_time=None):
    """스케줄 JSON을 읽어 대상 날짜의 근무 데이터를 확인하고 알림 발송"""

    # ==========================================================
    # 1. JSON 파일 존재 여부 확인
    # ==========================================================
    if not os.path.exists(JSON_CACHE_FILE):
        err = f"스케줄 JSON 캐시 파일이 존재하지 않습니다: {JSON_CACHE_FILE}"
        log_message(err)
        send_system_error_ntfy("⚠️ [Schedule] JSON 파일 누락", err)
        return

    # ==========================================================
    # 2. JSON 로드
    # ==========================================================
    try:
        with open(JSON_CACHE_FILE, "r", encoding="utf-8") as f:
            schedule_data = json.load(f)

    except Exception as e:
        err = f"JSON 데이터 파싱에 실패했습니다: {str(e)}"
        log_message(err)
        send_system_error_ntfy("⚠️ [Schedule] JSON 파싱 에러", err)
        return

    # ==========================================================
    # 3. 대상 날짜 확인
    # ==========================================================
    if target_day not in schedule_data:
        log_message(
            f"[검색결과] {target_day} 날짜에 해당하는 "
            f"스케줄 데이터가 JSON에 없습니다."
        )
        return

    day_data = schedule_data[target_day]

    work_type = day_data.get("work_type", "").strip()
    weekday = day_data.get("weekday", "")

    log_message(
        f"[검색결과] 대상날짜: {target_day} / "
        f"근무형태: {work_type}"
    )

    # ==========================================================
    # 4. TEST MODE / DAEMON MODE 분기
    #
    # TEST MODE:
    #   - 근무형태 검사 안 함
    #   - 알림시간 검사 안 함
    #   - 비번/휴무도 확인 가능
    #
    # DAEMON MODE:
    #   - 비번/휴무 제외
    #   - 근무형태에 따른 알림시간 검사
    # ==========================================================
    if is_test:
        log_message(
            f"[TEST] 근무형태 '{work_type}'와 관계없이 "
            f"{target_day} 날짜의 근무 데이터를 확인합니다."
        )

    else:
        # ------------------------------------------------------
        # 실제 데몬 모드: 비번 / 휴무 필터
        # ------------------------------------------------------
        if work_type in ["비번", "휴무", "-", ""]:
            log_message(
                f"- 금일 근무 형태가 '{work_type}'이므로 "
                f"메시지 전송을 건너뜁니다."
            )
            return

        # ------------------------------------------------------
        # 실제 데몬 모드: 근무형태별 발송시간 결정
        # ------------------------------------------------------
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

        # ------------------------------------------------------
        # 실제 데몬 모드: 현재 시간이 발송시간인지 확인
        # ------------------------------------------------------
        if alert_time != expected_alert_time:
            log_message(
                f"- 근무형태 '{work_type}'의 알림시간은 "
                f"{expected_alert_time}이므로 "
                f"현재 {alert_time}에는 전송하지 않습니다."
            )
            return

    # ==========================================================
    # 5. 근무자 데이터 선택
    #
    # 야간 / 당직 → night_workers
    # 주간        → day_workers
    #
    # TEST MODE에서는 work_type이 비번이어도 데이터가 있으면
    # 해당 구조에 맞춰 확인한다.
    # ==========================================================
    worker_key = (
        "night_workers"
        if work_type in ["야간", "당직"]
        else "day_workers"
    )

    workers = day_data.get(worker_key, {})

    # ==========================================================
    # 6. 날짜 표시
    # ==========================================================
    date_display = make_weekday_str(target_day, weekday)
    hostname = get_hostname()

    # ==========================================================
    # 7. 용역원실 근무자 표시
    # ==========================================================
    staffroom_worker = day_data.get("staffroom", "").strip()

    def check_sr(worker_name):
        if not worker_name or worker_name == "-":
            return "-"

        return (
            f"{worker_name}(용)"
            if worker_name == staffroom_worker
            else worker_name
        )

    # ==========================================================
    # 8. 메시지 생성
    # ==========================================================
    message_body = (
        f"[오늘의_근무 {date_display} - {work_type}]\n"
        f"▸ 산업지원동 : {check_sr(workers.get('지원동', '-'))}\n"
        f"▸ 글로벌센터 : {check_sr(workers.get('글로벌', '-'))}\n"
        f"▸ 외      곽1 : {check_sr(workers.get('외곽1', '-'))}\n"
        f"▸ 외      곽2 : {check_sr(workers.get('외곽2', '-'))}\n\n"
        f"🔗 시간표 확인\n"
        f"https://{TEAM_NAME}.oxisnail.top\n"
        f"https://sbh.oxisnail.top/{TEAM_NAME}/\n\n"
        f"From_{hostname}"
    )

    # ==========================================================
    # 9. 메시지 로그
    # ==========================================================
    log_message(
        f"[BUILD MESSAGE]\n{message_body}\n"
    )

    # ==========================================================
    # 10. 후속 스크립트 실행
    # ==========================================================
    trigger_sub_scripts(is_test)

    # ==========================================================
    # 11. NTFY 발송
    # ==========================================================
    target_url = NTFY_TEST_URL if is_test else NTFY_WORK_URL

    send_ntfy_message(
        target_url,
        message_body
    )










def trigger_sub_scripts(is_test=False):
    """알림 발송 후 추가로 실행할 외부 부가 스크립트 목록 제어 센터"""
    try:
        log_message("▶ [Chain] 후속 부가 스크립트 실행 트리거")
        
        script_pipeline = [
            "move_alarm.py",  # aaa.py에서 실제 이름으로 매핑
        ]
        
        for script_name in script_pipeline:
            script_path = os.path.join(BASE_DIR, script_name)
            
            if not os.path.exists(script_path):
                log_message(f"  [⚠️ WARNING] 후속 스크립트 누락으로 건너뜀: {script_name}")
                continue
                
            try:
                log_message(f"  [EXECUTE] {script_name} 스크립트 구동 시작...")
                
                # 🌟 [일관성 유지] 기본 실행 명령어를 만들고, 테스트 모드면 뒤에 인자를 추가합니다.
                cmd = [sys.executable, script_path]
                if is_test:
                    cmd.append("test")
                
                subprocess.run(cmd, check=True)
                
                log_message(f"  [SUCCESS] {script_name} 백그라운드 호출 완료")
            except Exception as e:
                log_message(f"  [❌ ERROR] {script_name} 실행 중 실패: {str(e)}")

    except Exception as fatal_e:
        log_message(f"  [❌ FATAL-CHAIN] 트리거 함수 자체 오류 발생 (패스함): {str(fatal_e)}")
        




def run_daemon():
    """07:30 / 16:30 알림 시간에만 실제 작업 수행"""
    log_message("### 스크립트 실시간 서비스 데몬 기동 ###")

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
            # 같은 날짜 / 같은 시간 중복 실행 방지
            # ==========================================================
            if last_checked_date[current_minute_str] == now_day:
                time.sleep(30)
                continue

            last_checked_date[current_minute_str] = now_day

            # ==========================================================
            # 실제 작업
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
                "🚨 [Alarm 데몬] 루프 크래시",
                err
            )
            time.sleep(30)




if __name__ == "__main__":
    # 파라미터 기반 동적 CLI 실행 스펙 분기 조율
    if len(sys.argv) > 1:
        input_date = sys.argv[1]

        log_message("==================================================")
        log_message("🎯 [수동 검증 모드] 대상 날짜 데이터 확인")
        log_message(f"🎯 대상 날짜: {input_date}")
        log_message("🎯 근무형태 및 시간 조건은 검사하지 않습니다.")
        log_message("==================================================")

        process_schedule(input_date, is_test=True)
    else:
        try:
            run_daemon()
        except Exception as fatal_err:
            err_text = f"최상단 메인 데몬 프로세스 사망: {str(fatal_err)}"
            log_message(f"[FATAL] {err_text}")
            send_system_error_ntfy("🚨 [Alarm 데몬] 프로세스 사망", err_text)
