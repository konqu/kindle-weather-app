#!/bin/sh
# Akcje menu KUAL dla Stacji Pogodowej na Kindle 4

PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export PATH

case "$1" in
    start)
        # Uruchom demona z krótkim opóźnieniem, aby KUAL zdążył czysto zamknąć menu
        (
            trap '' HUP
            sleep 2
            /bin/sh /mnt/us/weather/start-weather.sh
        ) </dev/null >/dev/null 2>&1 &
        ;;
    once)
        /bin/sh /mnt/us/weather/update.sh --force --view weather
        ;;
    details)
        /bin/sh /mnt/us/weather/update.sh --force --view details
        ;;
    battery)
        BATT="$(gasgauge-info -s 2>/dev/null | tr -cd '0-9')"
        eips 2 38 "Bateria: ${BATT} proc"
        ;;
esac
