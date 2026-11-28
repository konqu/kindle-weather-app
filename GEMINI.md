# Kindle 4 Weather Station (`kindle_weather_app`)

Projekt stacji pogodowej dla zjailbreakowanego czytnika Kindle 4 (ekran e-ink `600x800 px`, 8-bit grayscale PNG, tryb Pillow `"L"`). Obrazek pogody dla Warszawy jest generowany w Pythonie na podstawie darmowego API Open-Meteo (bez klucza API) i publikowany co 30 minut przez GitHub Actions na GitHub Pages, skąd pobiera go skrypt na czytniku.

## Struktura projektu

- `server/renderer.py` – główny generator obrazów (`600x800`, tryb `"L"`):
  - pobiera dane pogodowe (bieżące, godzinowe, 4-dniowe, wschód/zachód, UV) oraz jakość powietrza (EAQI, PM2.5, PM10) z darmowego API Open-Meteo dla Warszawy (`52.2297, 21.0122`, strefa `Europe/Warsaw`), w tym `is_day` (`1` = dzień / słońce, `0` = noc / księżyc),
  - korzysta wyłącznie z lokalnych czcionek w `server/assets/`,
  - uruchomienie `python -m server.renderer` zapisuje dwa ekrany: `docs/weather.png` (główny) oraz `docs/details.png` (wykres 18h, smog, słońce i UV).
- `server/assets/` – lokalne czcionki TTF (`DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`) używane zarówno lokalnie, jak i na Ubuntu w CI.
- `server/main.py` – lokalny serwer FastAPI z endpointami `GET /weather.png` i `GET /details.png` zwracającymi `FileResponse` (z nagłówkiem `Cache-Control: no-store`).
- `kindle-client/update.sh` – pojedyncza aktualizacja pogody na Kindle 4: obsługuje ciszę nocną `00:00–05:00` czasu polskiego (pomijaną przez `--force`), włącza Wi-Fi, pobiera w jednej sesji `weather.png` i `details.png` (do 3 prób, z `?t=...` omijającym cache CDN) przez statyczny `/mnt/us/weather/curl`, obsługuje lokalne przełączanie widoku (`--show-view weather|details`), wyświetla dyskretne komunikaty ASCII przez `eips` dla trybu offline (`>= 3` kolejne błędy, `eips 3 0`) i niskiej baterii (`<= 15%`, `eips 25 0`) oraz wyłącza Wi-Fi.
- `kindle-client/start-weather.sh` – energooszczędny tryb stacji pogodowej z głębokim usypianiem (`suspend-to-RAM` + budzik `/sys/devices/platform/mxc_rtc.0/wakeup_enable`): zatrzymuje `framework`, `powerd` i `cron`, wstrzymuje głęboki sen przy podłączeniu kabla USB do komputera (`usb0/carrier` / `fsl-usb2-udc`), odświeża ekran co godzinę o `:05` w godz. `05:05–23:05` (w nocy śpi ciągiem `23:05 → 05:05`), a krótkie kliknięcie przycisku zasilania natychmiast przełącza widok `weather.png` ↔ `details.png` bez włączania Wi-Fi.
- `kindle-client/kual-extension/weather-station/` – wtyczka menu KUAL (`config.xml`, `menu.json`, `bin/actions.sh`) do uruchamiania stacji pogodowej i podglądu ekranów bez komputera/SSH.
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
