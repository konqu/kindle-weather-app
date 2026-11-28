#!/bin/sh
# Skrypt aktualizacji pogody dla zjailbreakowanego Kindle 4 (600x800, e-ink)

PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export PATH

SERVER_URL="https://konqu.github.io/kindle-weather-app/weather.png"
IMG_PATH="/tmp/weather.png"
WIFI_WAIT_SECONDS=30
LOW_BATTERY_THRESHOLD=15

# Strefa czasowa Polski (CET/CEST z automatyczną zmianą czasu letniego/zimowego)
POLAND_TZ="CET-1CEST,M3.5.0,M10.5.0/3"

# Cisza nocna 00:00–05:00 czasu polskiego (pomiń Wi-Fi i odświeżanie, chyba że podano --force)
if [ "$1" != "--force" ]; then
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

# Pobierz obraz pogody (do 3 prób na wypadek chwilowego braku trasy po wybudzeniu Wi-Fi;
# parametr ?t=... omija 10-minutowy cache CDN GitHub Pages) i wyświetl go na ekranie e-ink
DOWNLOAD_OK=0
for attempt in 1 2 3; do
    REQUEST_URL="${SERVER_URL}?t=$(date +%s)"
    if "$CURL_BIN" -fsSLk --connect-timeout 15 --max-time 30 "$REQUEST_URL" -o "$IMG_PATH" && [ -s "$IMG_PATH" ]; then
        DOWNLOAD_OK=1
        break
    fi
    sleep 4
done

if [ "$DOWNLOAD_OK" -eq 1 ]; then
    eips -c
    eips -g "$IMG_PATH"
fi

# Dyskretny komunikat w prawym górnym marginesie, gdy poziom baterii <= LOW_BATTERY_THRESHOLD
# (czysty ASCII bez znaku "%", bo wbudowany font eips na Kindle 4 go nie obsługuje)
BATT_LEVEL="$(gasgauge-info -s 2>/dev/null | tr -cd '0-9')"
case "$BATT_LEVEL" in
    ""|*[!0-9]*)
        ;;
    *)
        if [ "$BATT_LEVEL" -le "$LOW_BATTERY_THRESHOLD" ]; then
            eips 25 0 "Niska bateria: ${BATT_LEVEL} proc"
        fi
        ;;
esac

# Wyłącz Wi-Fi, aby oszczędzać baterię
lipc-set-prop com.lab126.cmd wirelessEnable 0
