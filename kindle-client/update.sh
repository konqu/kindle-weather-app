#!/bin/sh
# Skrypt aktualizacji pogody dla zjailbreakowanego Kindle 4 (600x800, e-ink)

SERVER_URL="https://konqu.github.io/kindle-weather-app/weather.png"
IMG_PATH="/tmp/weather.png"
WIFI_WAIT_SECONDS=20

# Włącz Wi-Fi
lipc-set-prop com.lab126.cmd wirelessEnable 1

# Poczekaj na nawiązanie połączenia Wi-Fi (maksymalnie WIFI_WAIT_SECONDS)
i=0
while [ "$i" -lt "$WIFI_WAIT_SECONDS" ]; do
    STATE="$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null)"
    if [ "$STATE" = "CONNECTED" ]; then
        break
    fi
    sleep 1
    i=$((i + 1))
done

# Pobierz obraz pogody i wyświetl go na ekranie e-ink
if curl -fsSL --connect-timeout 15 --max-time 30 "$SERVER_URL" -o "$IMG_PATH" && [ -s "$IMG_PATH" ]; then
    eips -c
    eips -g "$IMG_PATH"
fi

# Wyłącz Wi-Fi, aby oszczędzać baterię
lipc-set-prop com.lab126.cmd wirelessEnable 0
