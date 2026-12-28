#!/bin/bash
# Sin dispositivos reales, esperas, root, Telegram ni conexiones.
set -euo pipefail
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$SOURCE_DIR/bin/fumetaos-smart-short-test"
TEST_DIR="$(mktemp -d)"
trap 'rm -rf -- "$TEST_DIR"' EXIT

run_case() (
    local scenario="$1" expected="$2" result=0
    SHORT_LOCK="$TEST_DIR/$scenario.lock"
    HDD_DEVICE=hdd
    SSD_DEVICE=ssd
    SMART_WD_PENDING="$TEST_DIR/$scenario.pending"
    WD_USB_DEVICE=
    case "$scenario" in
        wd_success|wd_bad_log|wd_only_success|wd_only_bad_log|wd_only_unreadable|wd_only_slow|wd_only_pending|wd_only_resume|wd_only_resume_failed) WD_USB_DEVICE=wd ;;
    esac
    TEST_LOG="$TEST_DIR/$scenario.log"
    TEST_STARTED="$TEST_DIR/$scenario.started"
    : >"$TEST_LOG"
    if [[ "$scenario" = wd_only_resume* ]]; then
        touch "$SMART_WD_PENDING"
    fi
    sleep() { :; }
    smartctl_cmd() {
        printf '%s\n' "$*" >>"$TEST_LOG"
        if [ "$1" = -d ]; then
            [ "$2" = sat ] && [ "${@: -1}" = wd ] || return 1
            shift 2
        elif [ "${@: -1}" = wd ]; then
            return 1
        fi
        case "$1" in
        -t)
            [ "$scenario" != start_failure ] || return 1
            touch "$TEST_STARTED";;
        -c)
            if { [ "$scenario" = wd_only_pending ] && [ -e "$TEST_STARTED" ]; } ||
                { [ "$scenario" = wd_only_slow ] && [ -e "$TEST_STARTED" ] &&
                  [ "$(grep -c -- '-c wd$' "$TEST_LOG")" -lt 24 ]; } ||
                [ "$scenario" = busy ] ||
                { [ "$scenario" = timeout ] && [ -e "$TEST_STARTED" ]; }; then
                echo 'Self-test execution status: (249) Self-test routine in progress...'
            elif { [ "$scenario" = failed_result ] && [ -e "$TEST_STARTED" ]; } ||
                [ "$scenario" = wd_only_resume_failed ]; then
                echo 'Self-test execution status: (112) read failure'
            elif [[ "$scenario" = *unreadable ]]; then
                echo 'SMART Read Data failed: Input/output error' >&2
                return 2
            else
                echo 'Self-test execution status: (   0) previous self-test completed without error'
            fi;;
        -l)
            if [ "$scenario" = wrong_test ]; then
                echo '# 1 Extended offline Completed without error 00% 1000 -'
            elif [ "$scenario" = bad_log ] || { { [ "$scenario" = wd_bad_log ] || [ "$scenario" = wd_only_bad_log ]; } && [ "${@: -1}" = wd ]; }; then
                echo '# 1 Short offline Completed: read failure 00% 1000 123'
            else
                echo '# 1 Short offline Completed without error 00% 1000 -'
            fi;;
        -H)
            [ "$scenario" != bad_health ] || { echo FAILED; return 1; }
            echo 'SMART overall-health self-assessment test result: PASSED';;
        *) return 1;;
        esac
    }
    if [[ "$scenario" = wd_only* ]]; then
        smart_short_devices "$WD_USB_DEVICE" >"$TEST_DIR/$scenario.output" 2>&1 || result=$?
    else
        smart_short_run >"$TEST_DIR/$scenario.output" 2>&1 || result=$?
    fi
    [ "$result" -eq "$expected" ] || {
        cat "$TEST_DIR/$scenario.output"; echo "Falló $scenario: $result"; exit 1;
    }
    if [ "$scenario" = busy ] || [ "$scenario" = unreadable ]; then
        ! grep -q '^-t ' "$TEST_LOG" || exit 1
    fi
    if [ "$scenario" = wd_success ]; then
        [ "$(grep -c '^-t short ' "$TEST_LOG")" -eq 2 ]
        grep -Fxq -- '-d sat -t short wd' "$TEST_LOG"
        grep -Fxq -- '-d sat -l selftest wd' "$TEST_LOG"
        grep -q 'WD USB: pruebas' "$TEST_DIR/$scenario.output"
    fi
    if [ "$scenario" = wd_only_success ]; then
        grep -Fxq -- '-d sat -t short wd' "$TEST_LOG"
        ! grep -Eq ' (ssd|hdd)$' "$TEST_LOG"
        grep -q 'USB WD: prueba corta terminada' "$TEST_DIR/$scenario.output"
    fi
    if [ "$scenario" = wd_only_unreadable ]; then
        grep -Fxq 'smartctl (código 2): -d sat -c wd' "$TEST_DIR/$scenario.output"
        grep -Fxq 'SMART Read Data failed: Input/output error' "$TEST_DIR/$scenario.output"
        ! grep -q -- '-t short' "$TEST_LOG"
    fi
    case "$scenario" in
        wd_only_slow)
            grep -q 'USB WD: prueba corta terminada' "$TEST_DIR/$scenario.output"
            test ! -e "$SMART_WD_PENDING"
            ;;
        wd_only_pending)
            grep -q 'prueba corta aún en curso' "$TEST_DIR/$scenario.output"
            ! grep -q '🔴' "$TEST_DIR/$scenario.output"
            test -f "$SMART_WD_PENDING"
            ;;
        wd_only_resume|wd_only_resume_failed)
            ! grep -q -- '-t short' "$TEST_LOG"
            test ! -e "$SMART_WD_PENDING"
            ;;
    esac
    if [ "$scenario" = success ]; then
        [ "$(grep -c '^-t short ' "$TEST_LOG")" -eq 2 ] || exit 1
    fi
)

run_case success 0
run_case wd_success 0
run_case wd_bad_log 20
run_case wd_only_success 0
run_case wd_only_bad_log 20
run_case wd_only_unreadable 20
run_case wd_only_slow 0
run_case wd_only_pending 0
run_case wd_only_resume 0
run_case wd_only_resume_failed 20
for scenario in busy unreadable start_failure timeout failed_result wrong_test bad_log bad_health; do
    run_case "$scenario" 20
done
echo '✅ SMART corto: dieciocho escenarios simulados; sin pruebas ni esperas reales.'
