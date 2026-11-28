# Kindle 4 Weather Station (`kindle_weather_app`)

Projekt stacji pogodowej dla zjailbreakowanego czytnika Kindle 4 (ekran e-ink `600x800 px`, 8-bit grayscale PNG, tryb Pillow `"L"`). Obrazek pogody dla Warszawy jest generowany w Pythonie na podstawie darmowego API Open-Meteo (bez klucza API) i publikowany co 30 minut przez GitHub Actions na GitHub Pages, skąd pobiera go skrypt na czytniku.

## Struktura projektu

- `server/renderer.py` – główny generator obrazu (`600x800`, tryb `"L"`):
  - pobiera dane z Open-Meteo dla Warszawy (`52.2297, 21.0122`, strefa `Europe/Warsaw`), w tym `is_day` (`1` = dzień / słońce, `0` = noc / księżyc),
  - korzysta wyłącznie z lokalnych czcionek w `server/assets/`,
  - uruchomienie `python -m server.renderer` zapisuje wynik w `docs/weather.png`.
- `server/assets/` – lokalne czcionki TTF (`DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`) używane zarówno lokalnie, jak i na Ubuntu w CI.
- `server/main.py` – lokalny serwer FastAPI z endpointem `GET /weather.png` zwracającym `FileResponse` (z nagłówkiem `Cache-Control: no-store`).
- `kindle-client/update.sh` – pojedyncza aktualizacja pogody na Kindle 4: obsługuje ciszę nocną `00:00–05:00` czasu polskiego (pomijaną przez `--force`), włącza Wi-Fi (`lipc-set-prop com.lab126.cmd wirelessEnable 1`), pobiera `weather.png` (z parametrem `?t=...` omijającym cache CDN) przy użyciu statycznego `/mnt/us/weather/curl`, czyści ekran (`eips -c`), wyświetla obraz (`eips -g /tmp/weather.png`), przy baterii `<= 15%` wyświetla dyskretny komunikat ASCII przez `eips` i wyłącza Wi-Fi.
- `kindle-client/start-weather.sh` – energooszczędny tryb stacji pogodowej z głębokim usypianiem (`suspend-to-RAM` przez `/sys/power/state` + sprzętowy budzik `/sys/devices/platform/mxc_rtc.0/wakeup_enable`): zatrzymuje `framework`, `powerd` i `cron`, odświeża ekran co godzinę o `:05` w godz. `05:05–23:05` czasu polskiego i śpi ciągiem przez całą noc (`23:05 → 05:05`).
- `.github/workflows/update_weather.yml` – workflow GitHub Actions (Ubuntu, Python 3.12, wyzwalany przez `workflow_dispatch` z zewnętrznego `cron-job.org` co godzinę o `:50` w godz. `04:50–22:50` czasu polskiego), który uruchamia `python -m server.renderer` i wypycha `./docs` na gałąź `gh-pages` przez `peaceiris/actions-gh-pages@v4` (`force_orphan: true`).
- `requirements.txt` – zależności projektu (`fastapi`, `uvicorn`, `requests`, `pillow`).

## Komendy

- Generowanie obrazu (`docs/weather.png`):
  ```bash
  .venv/bin/python -m server.renderer
  ```
- Uruchomienie lokalnego serwera podglądu (`http://127.0.0.1:8000/weather.png`):
  ```bash
  .venv/bin/uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload
  ```
- Walidacja składni skryptu klienta Kindle:
  ```bash
  sh -n kindle-client/update.sh
  ```

## Konwencje i ograniczenia

- **Nie modyfikować `.venv/`** – lokalne środowisko wirtualne jest zarządzane ręcznie przez użytkownika.
- **Format docelowy dla Kindle 4** – zawsze `600x800 px`, tryb `"L"` (8-bit grayscale), wysoki kontrast na białym tle (`255`) z czarnym tekstem (`0`), bez polegania na kolorach.
- **Przenośność czcionek (macOS / Ubuntu CI)** – `server/renderer.py` używa wyłącznie czcionek z `server/assets/`; nie wprowadzać ścieżek do czcionek systemowych. Po zmianach typografii lub układu warto wizualnie sprawdzić wygenerowany PNG (szczególnie długie polskie nazwy dni typu `Poniedziałek`, opisy WMO i ujemne temperatury dwucyfrowe).
- **Kompatybilność z Kindle 4** – `kindle-client/update.sh` musi pozostać w pełni zgodny z POSIX `/bin/sh` (BusyBox na Kindle 4) i zawsze wyłączać Wi-Fi na końcu, niezależnie od powodzenia `curl`.
- **Ignorowane artefakty** – `docs/weather.png` i `server/weather.png` są w `.gitignore` i nie powinny być commitowane na `main` (publikacja odbywa się wyłącznie na `gh-pages` przez CI).
