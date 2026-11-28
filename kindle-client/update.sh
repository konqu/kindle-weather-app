#!/bin/sh
# Skrypt aktualizacji pogody dla zjailbreakowanego Kindle 4 (600x800, e-ink)
# Tryby wywołania:
#   update.sh                      - standardowa aktualizacja z ciszą nocną 00:00-05:00
#   update.sh --force              - wymuszona aktualizacja (pobiera weather.png i details.png, rysuje weather)
#   update.sh --force --view details - wymuszona aktualizacja i wyświetlenie ekranu szczegółowego
#   update.sh --show-view weather|details - natychmiastowe lokalne przełączenie ekranu (bez Wi-Fi)

PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export PATH

BASE_URL="https://konqu.github.io/kindle-weather-app"
WEATHER_URL="${BASE_URL}/weather.png"
DETAILS_URL="${BASE_URL}/details.png"
WEATHER_IMG="/tmp/weather.png"
DETAILS_IMG="/tmp/details.png"
CURRENT_VIEW_FILE="/tmp/weather_current_view"
FAIL_COUNT_FILE="/tmp/weather_fail_count"
WIFI_WAIT_SECONDS=30
LOW_BATTERY_THRESHOLD=15
OFFLINE_FAIL_THRESHOLD=3

# Strefa czasowa Polski (CET/CEST z automatyczną zmianą czasu letniego/zimowego)
POLAND_TZ="CET-1CEST,M3.5.0,M10.5.0/3"

draw_overlays() {
    # Dyskretny komunikat trybu offline (lewy górny margines), jeśli >= OFFLINE_FAIL_THRESHOLD
    FAIL_CNT="$(cat "$FAIL_COUNT_FILE" 2>/dev/null | tr -cd '0-9')"
    case "$FAIL_CNT" in
        ""|*[!0-9]*) ;;
        *)
            if [ "$FAIL_CNT" -ge "$OFFLINE_FAIL_THRESHOLD" ]; then
                eips 3 0 "Offline: ${FAIL_CNT}h"
            fi
            ;;
    esac

    # Dyskretny komunikat w prawym górnym marginesie, gdy poziom baterii <= LOW_BATTERY_THRESHOLD
    # (czysty ASCII bez znaku "%", bo wbudowany font eips na Kindle 4 go nie obsługuje)
    BATT_LEVEL="$(gasgauge-info -s 2>/dev/null | tr -cd '0-9')"
    case "$BATT_LEVEL" in
        ""|*[!0-9]*) ;;
        *)
            if [ "$BATT_LEVEL" -le "$LOW_BATTERY_THRESHOLD" ]; then
                eips 25 0 "Niska bateria: ${BATT_LEVEL} proc"
            fi
            ;;
    esac
}

show_cached_view() {
    VIEW="$1"
    if [ "$VIEW" = "details" ] && [ -s "$DETAILS_IMG" ]; then
        TARGET_IMG="$DETAILS_IMG"
        ACTUAL_VIEW="details"
    elif [ -s "$WEATHER_IMG" ]; then
        TARGET_IMG="$WEATHER_IMG"
        ACTUAL_VIEW="weather"
    else
        return 1
    fi

    echo "$ACTUAL_VIEW" > "$CURRENT_VIEW_FILE"
    eips -c
    eips -g "$TARGET_IMG"
    draw_overlays
    return 0
}

# Parsowanie argumentów
FORCE=0
TARGET_VIEW="weather"
SHOW_ONLY=0

while [ $# -gt 0 ]; do
    case "$1" in
        --force)
            FORCE=1
            shift
            ;;
        --view)
            TARGET_VIEW="${2:-weather}"
            shift 2
            ;;
        --show-view)
            SHOW_ONLY=1
            TARGET_VIEW="${2:-weather}"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

# Tryb natychmiastowego lokalnego przełączania ekranu (bez włączania Wi-Fi)
if [ "$SHOW_ONLY" -eq 1 ]; then
    show_cached_view "$TARGET_VIEW"
    exit $?
fi

# Cisza nocna 00:00–05:00 czasu polskiego (pomiń Wi-Fi i odświeżanie, chyba że podano --force)
if [ "$FORCE" -ne 1 ]; then
    LOCAL_HOUR="$(TZ="$POLAND_TZ" date +%H)"
    case "$LOCAL_HOUR" in
        00|01|02|03|04)
            exit 0
            ;;
    esac
fi

if [ -x /mnt/us/weather/curl ]; then
    CURL_BIN="/mnt/us/weather/curl"
else
    CURL_BIN="curl"
fi

# Włącz Wi-Fi
lipc-set-prop com.lab126.cmd wirelessEnable 1

# Poczekaj na nawiązanie połączenia Wi-Fi (maksymalnie WIFI_WAIT_SECONDS)
i=0
while [ "$i" -lt "$WIFI_WAIT_SECONDS" ]; do
    STATE="$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null)"
    if [ "$STATE" = "CONNECTED" ]; then
        sleep 3
        break
    fi
    sleep 1
    i=$((i + 1))
done

# Pobierz główny obraz pogody (do 3 prób na wypadek chwilowego braku trasy po wybudzeniu Wi-Fi;
# parametr ?t=... omija 10-minutowy cache CDN GitHub Pages)
DOWNLOAD_OK=0
for attempt in 1 2 3; do
    TS="$(date +%s)"
    if "$CURL_BIN" -fsSLk --connect-timeout 15 --max-time 30 "${WEATHER_URL}?t=${TS}" -o "$WEATHER_IMG" && [ -s "$WEATHER_IMG" ]; then
        DOWNLOAD_OK=1
        break
    fi
    sleep 4
done

# W tej samej sesji Wi-Fi pobierz również drugi ekran szczegółowy (details.png)
if [ "$DOWNLOAD_OK" -eq 1 ]; then
    TS="$(date +%s)"
    "$CURL_BIN" -fsSLk --connect-timeout 10 --max-time 20 "${DETAILS_URL}?t=${TS}" -o "${DETAILS_IMG}.tmp" && \
        [ -s "${DETAILS_IMG}.tmp" ] && mv "${DETAILS_IMG}.tmp" "$DETAILS_IMG"
    rm -f "${DETAILS_IMG}.tmp"

    echo 0 > "$FAIL_COUNT_FILE"
    show_cached_view "$TARGET_VIEW"
else
    PREV_FAILS="$(cat "$FAIL_COUNT_FILE" 2>/dev/null | tr -cd '0-9')"
    case "$PREV_FAILS" in
        ""|*[!0-9]*) PREV_FAILS=0 ;;
    esac
    FAIL_COUNT=$((PREV_FAILS + 1))
    echo "$FAIL_COUNT" > "$FAIL_COUNT_FILE"
    draw_overlays
fi

# Wyłącz Wi-Fi, aby oszczędzać baterię
lipc-set-prop com.lab126.cmd wirelessEnable 0
