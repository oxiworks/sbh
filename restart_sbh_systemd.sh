#!/bin/bash

# SBH 서비스 일괄 재시작 스크립트
# 실행 계정: oxisnail

SERVICES=(
    "sbh_bio_mission_alarm.service"
    "sbh_bio_schedule_alarm.service"
    "sbh_bio_work_alarm.service"
    "sbh_power_schedule_alarm.service"
)

echo "======================================"
echo " SBH 서비스 일괄 재시작"
echo "======================================"

# sudo 권한 확인 및 인증
if ! sudo -v; then
    echo "[ERROR] sudo 인증 실패"
    exit 1
fi

SUCCESS=0
FAIL=0

for SERVICE in "${SERVICES[@]}"; do
    echo ""
    echo "[RESTART] $SERVICE"

    if sudo systemctl restart "$SERVICE"; then
        echo "[SUCCESS] $SERVICE 재시작 완료"
        ((SUCCESS++))
    else
        echo "[FAIL] $SERVICE 재시작 실패"
        ((FAIL++))
    fi
done

echo ""
echo "======================================"
echo " 재시작 결과"
echo "======================================"
echo "성공: $SUCCESS 개"
echo "실패: $FAIL 개"
echo "======================================"

echo ""
echo "[서비스 상태 확인]"

for SERVICE in "${SERVICES[@]}"; do
    sudo systemctl is-active "$SERVICE" >/dev/null 2>&1 \
        && echo "[RUNNING] $SERVICE" \
        || echo "[NOT RUNNING] $SERVICE"
done

echo ""
echo "작업 완료"
