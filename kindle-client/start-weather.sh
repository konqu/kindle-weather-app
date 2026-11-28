#!/bin/sh
# Energooszczędny tryb stacji pogodowej dla Kindle 4 z głębokim usypianiem (suspend-to-RAM + RTC).
# Budzi czytnik co godzinę w godz. 05:05–23:05 czasu polskiego; w nocy (23:05–05:05) śpi ciągiem.
# Krótkie kliknięcie przycisku zasilania przełącza ekran główny (weather.png) <-> szczegółowy (details.png) bez Wi-Fi.

PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export PATH

UPDATE_SCRIPT="/mnt/us/weather/update.sh"
RTC_WAKEUP="/sys/devices/platform/mxc_rtc.0/wakeup_enable"
POLAND_TZ="CET-1CEST,M3.5.0,M10.5.0/3"
LOG_FILE="/tmp/weather_daemon.log"
STOP_FILE="/tmp/stop_weather"
CURRENT_VIEW_FILE="/tmp/weather_current_view"

is_usb_host_connected() {
    # Aktywne połączenie USBNetwork (usb0) z komputerem
    if [ "$(cat /sys/class/net/usb0/carrier 2>/dev/null)" = "1" ]; then
        return 0
    fi
    # Host USB (komputer), z wyłączeniem zwykłej ładowarki ściennej (third_party=1)
    if [ "$(cat /sys/devices/platform/fsl-usb2-udc/connected 2>/dev/null)" = "1" ] && \
       [ "$(cat /sys/devices/platform/fsl-usb2-udc/third_party 2>/dev/null)" != "1" ]; then
        return 0
    fi
    return 1
}

sleep_while_usb_connected() {
    # Czeka w krótkich interwałach (10 s) dopóki kabel USB jest podłączony,
    # aż do upłynięcia SLEEP_SEC, odłączenia kabla lub pojawienia się STOP_FILE.
    REMAINING="$1"
    while [ "$REMAINING" -gt 0 ] && [ ! -f "$STOP_FILE" ]; do
        if ! is_usb_host_connected; then
            echo "$REMAINING"
            return 1
        fi
        STEP=10
        if [ "$REMAINING" -lt "$STEP" ]; then
            STEP="$REMAINING"
        fi
        sleep "$STEP"
        REMAINING=$((REMAINING - STEP))
    done
    echo 0
    return 0
}

toggle_screen_view() {
    CUR_VIEW="$(cat "$CURRENT_VIEW_FILE" 2>/dev/null)"
    if [ "$CUR_VIEW" = "details" ]; then
        NEXT_VIEW="weather"
    else
        NEXT_VIEW="details"
    fi
    echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - przycisk zasilania: przelaczam widok na ${NEXT_VIEW}" >> "$LOG_FILE"
    /bin/sh "$UPDATE_SCRIPT" --show-view "$NEXT_VIEW"
}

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

    # Pierwsze odświeżenie od razu po starcie (pobiera weather.png i details.png)
    /bin/sh "$UPDATE_SCRIPT" --force

    # Krótkie okno (8 s) na odłączenie kabla USB po uruchomieniu z SSH/KUAL
    sleep 8

    while [ ! -f "$STOP_FILE" ]; do
        SLEEP_SEC="$(calc_sleep_seconds)"

        # Jeśli podłączono kabel USB do komputera, nie usypiaj CPU (pełny dostęp do SSH)
        if is_usb_host_connected; then
            echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - wykryto USB (komputer), wstrzymuje gleboki sen (${SLEEP_SEC}s do aktualizacji)" >> "$LOG_FILE"
            LEFT="$(sleep_while_usb_connected "$SLEEP_SEC")"
            [ -f "$STOP_FILE" ] && break
            if [ "$LEFT" -le 0 ]; then
                /bin/sh "$UPDATE_SCRIPT" --force
                continue
            fi
            # Kabel USB został odłączony w trakcie czekania -> przejdź w głęboki sen na pozostały czas
            SLEEP_SEC="$LEFT"
        fi

        echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - gleboki sen na ${SLEEP_SEC}s" >> "$LOG_FILE"

        # Upewnij się, że Wi-Fi zdążyło się wyłączyć przed wejściem w suspend-to-RAM
        sleep 2

        echo 0 > "$RTC_WAKEUP"
        echo "$SLEEP_SEC" > "$RTC_WAKEUP"

        BEFORE="$(date +%s)"
        echo mem > /sys/power/state 2>>"$LOG_FILE"
        AFTER="$(date +%s)"

        # Krótka pauza po wybudzeniu na ustabilizowanie magistrali/USB/Wi-Fi
        sleep 2

        [ -f "$STOP_FILE" ] && break

        ELAPSED=$(( AFTER - BEFORE ))
        # Jeśli suspend został odrzucony natychmiast (< 2 s), poczekaj 60 s zamiast pętli
        if [ "$ELAPSED" -lt 2 ]; then
            echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - suspend przerwany po ${ELAPSED}s, czekam 60s" >> "$LOG_FILE"
            sleep 60
            continue
        fi

        # Jeśli wybudzenie nastąpiło przez podpięcie kabla USB do komputera, przejdź do pętli USB (SSH)
        if is_usb_host_connected; then
            echo "$(TZ="$POLAND_TZ" date '+%Y-%m-%d %H:%M:%S %Z') - wybudzono przez kabel USB po ${ELAPSED}s" >> "$LOG_FILE"
            continue
        fi

        # Jeśli wybudzenie nastąpiło przed czasem budzika RTC -> użytkownik kliknął przycisk zasilania!
        # Natychmiastowe przełączenie widoku weather <-> details bez włączania Wi-Fi.
        EXPECTED_MIN=$(( SLEEP_SEC - 90 ))
        if [ "$ELAPSED" -lt "$EXPECTED_MIN" ]; then
            toggle_screen_view
            continue
        fi

        # Zaplanowane wybudzenie z RTC o :05 -> pełna aktualizacja obu ekranów i powrót do widoku głównego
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
