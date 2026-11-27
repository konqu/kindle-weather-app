#!/bin/sh
# Energooszczędny tryb stacji pogodowej dla Kindle 4 z głębokim usypianiem (suspend-to-RAM + RTC).
# Budzi czytnik co godzinę w godz. 05:05–23:05 czasu polskiego; w nocy (23:05–05:05) śpi ciągiem.

PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export PATH

UPDATE_SCRIPT="/mnt/us/weather/update.sh"
RTC_WAKEUP="/sys/devices/platform/mxc_rtc.0/wakeup_enable"
POLAND_TZ="CET-1CEST,M3.5.0,M10.5.0/3"
LOG_FILE="/tmp/weather_daemon.log"
STOP_FILE="/tmp/stop_weather"

calc_sleep_seconds() {
    H="$(TZ="$POLAND_TZ" date +%H | sed 's/^0//')"
    M="$(TZ="$POLAND_TZ" date +%M | sed 's/^0//')"
    S="$(TZ="$POLAND_TZ" date +%S | sed 's/^0//')"
    [ -z "$H" ] && H=0
    [ -z "$M" ] && M=0
    [ -z "$S" ] && S=0

    NOW_SEC=$(( H * 3600 + M * 60 + S ))

    if [ "$H" -lt 5 ]; then
        # Cisza nocna 00:00–04:59 -> wybudzenie dzisiaj o 05:05
        TARGET_SEC=$(( 5 * 3600 + 5 * 60 ))
    elif [ "$H" -ge 23 ]; then
        # Po 23:00 -> głęboki sen przez całą noc aż do 05:05 jutro
        TARGET_SEC=$(( 29 * 3600 + 5 * 60 ))
    else
        # Dzień 05:00–22:59 -> wybudzenie o :05 następnej godziny
        TARGET_SEC=$(( (H + 1) * 3600 + 5 * 60 ))
    fi

    SLEEP_SEC=$(( TARGET_SEC - NOW_SEC ))
    if [ "$SLEEP_SEC" -lt 120 ]; then
        SLEEP_SEC=3600
    fi
    echo "$SLEEP_SEC"
}

run_loop() {
    trap '' HUP
    rm -f "$STOP_FILE"

    # Zatrzymaj interfejs Kindle, powerd i cron, aby nic nie wybudzało CPU ani nie zasłaniało ekranu
    /etc/init.d/framework stop >/dev/null 2>&1
    /etc/init.d/powerd stop >/dev/null 2>&1
    /etc/init.d/cron stop >/dev/null 2>&1

    # Pierwsze odświeżenie od razu po starcie
    /bin/sh "$UPDATE_SCRIPT" --force

    # Krótkie okno (8 s) na odłączenie kabla USB po uruchomieniu z SSH
    sleep 8

    while [ ! -f "$STOP_FILE" ]; do
        SLEEP_SEC="$(calc_sleep_seconds)"
        echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - gleboki sen na ${SLEEP_SEC}s" >> "$LOG_FILE"

        # Upewnij się, że Wi-Fi zdążyło się wyłączyć przed wejściem w suspend-to-RAM
        sleep 2

        echo 0 > "$RTC_WAKEUP"
        echo "$SLEEP_SEC" > "$RTC_WAKEUP"

        BEFORE="$(date +%s)"
        echo mem > /sys/power/state 2>>"$LOG_FILE"
        AFTER="$(date +%s)"

        # Krótka pauza po wybudzeniu na ustabilizowanie magistrali/Wi-Fi
        sleep 3

        # Jeśli suspend został przerwany natychmiast (np. podpięty kabel USB), unikaj pętli i poczekaj 60 s
        ELAPSED=$(( AFTER - BEFORE ))
        if [ "$ELAPSED" -lt 10 ]; then
            echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - suspend przerwany po ${ELAPSED}s (kabel USB?), czekam 60s" >> "$LOG_FILE"
            sleep 60
            continue
        fi

        [ -f "$STOP_FILE" ] && break
        /bin/sh "$UPDATE_SCRIPT" --force
    done
}

# Uruchomienie w tle odporne na rozłączenie SSH po odpięciu kabla USB
if [ "$1" = "--daemon" ]; then
    run_loop >> "$LOG_FILE" 2>&1
else
    /bin/sh "$0" --daemon </dev/null >> "$LOG_FILE" 2>&1 &
    echo "Uruchomiono tryb glebokiego usypiania (PID: $!). Mozesz teraz odlaczyc kabel USB."
fi
