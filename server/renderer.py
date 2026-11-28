from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont

# Konfiguracja obrazu dla Kindle 4 (600x800 px, 8-bit grayscale)
WIDTH = 600
HEIGHT = 800

# Lokalizacja: Warszawa
CITY_NAME = "Warszawa"
LATITUDE = 52.2297
LONGITUDE = 21.0122
TIMEZONE = "Europe/Warsaw"

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONT_BOLD_PATH = ASSETS_DIR / "DejaVuSans-Bold.ttf"
FONT_REGULAR_PATH = ASSETS_DIR / "DejaVuSans.ttf"

DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "weather.png"
DEFAULT_DETAILS_PATH = Path(__file__).resolve().parent / "details.png"
DOCS_OUTPUT_PATH = PROJECT_ROOT / "docs" / "weather.png"
DOCS_DETAILS_OUTPUT_PATH = PROJECT_ROOT / "docs" / "details.png"

POLISH_WEEKDAYS = [
    "Poniedziałek",
    "Wtorek",
    "Środa",
    "Czwartek",
    "Piątek",
    "Sobota",
    "Niedziela",
]

# Kody pogodowe WMO (Open-Meteo) -> (opis po polsku, typ ikony)
WMO_WEATHER_MAP: dict[int, tuple[str, str]] = {
    0: ("Bezchmurnie", "sun"),
    1: ("Przeważnie słonecznie", "partly_cloudy"),
    2: ("Częściowe zachmurzenie", "partly_cloudy"),
    3: ("Pochmurno", "cloud"),
    45: ("Mgła", "fog"),
    48: ("Mgła osadzająca szadź", "fog"),
    51: ("Lekka mżawka", "rain"),
    53: ("Umiarkowana mżawka", "rain"),
    55: ("Gęsta mżawka", "rain"),
    56: ("Marznąca mżawka", "rain"),
    57: ("Gęsta marznąca mżawka", "rain"),
    61: ("Słaby deszcz", "rain"),
    63: ("Umiarkowany deszcz", "rain"),
    65: ("Silny deszcz", "rain"),
    66: ("Marznący deszcz", "rain"),
    67: ("Silny marznący deszcz", "rain"),
    71: ("Słaby śnieg", "snow"),
    73: ("Umiarkowany śnieg", "snow"),
    75: ("Silny śnieg", "snow"),
    77: ("Ziarna śnieżne", "snow"),
    80: ("Przelotny deszcz", "rain"),
    81: ("Umiarkowane opady", "rain"),
    82: ("Ulewny deszcz", "rain"),
    85: ("Przelotny śnieg", "snow"),
    86: ("Silny przelotny śnieg", "snow"),
    95: ("Burza", "storm"),
    96: ("Burza z gradem", "storm"),
    99: ("Silna burza z gradem", "storm"),
}


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Ładuje lokalną czcionkę DejaVuSans z katalogu server/assets/."""
    font_path = FONT_BOLD_PATH if bold else FONT_REGULAR_PATH
    if not font_path.is_file():
        raise FileNotFoundError(f"Brak wymaganej czcionki: {font_path}")
    return ImageFont.truetype(str(font_path), size=size)


def fetch_weather_data(timeout: int = 10) -> dict[str, Any]:
    """Pobiera aktualną pogodę i prognozę z darmowego API Open-Meteo."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "current": (
            "temperature_2m,relative_humidity_2m,apparent_temperature,"
            "is_day,weather_code,pressure_msl,wind_speed_10m"
        ),
        "hourly": "temperature_2m,precipitation_probability",
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,sunrise,sunset,uv_index_max"
        ),
        "timezone": TIMEZONE,
        "forecast_days": 5,
    }
    response = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def fetch_air_quality_data(timeout: int = 10) -> dict[str, Any] | None:
    """Pobiera dane o jakości powietrza (smog: EAQI, PM2.5, PM10) z Open-Meteo."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "current": "european_aqi,pm2_5,pm10",
        "timezone": TIMEZONE,
    }
    try:
        response = requests.get(OPEN_METEO_AQ_URL, params=params, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return None


def describe_aqi(aqi: float) -> tuple[str, bool]:
    """Zwraca polską ocenę europejskiego indeksu jakości powietrza i flagę alertu."""
    if aqi <= 20:
        return ("BARDZO DOBRA", False)
    if aqi <= 40:
        return ("DOBRA", False)
    if aqi <= 60:
        return ("UMIARKOWANA", False)
    if aqi <= 80:
        return ("DOSTATECZNA", False)
    if aqi <= 100:
        return ("ZŁA", True)
    return ("BARDZO ZŁA", True)


def describe_weather(code: int, is_day: bool = True) -> tuple[str, str]:
    """Zwraca polski opis pogody oraz identyfikator ikony dla kodu WMO."""
    if code == 1 and not is_day:
        return ("Przeważnie bezchmurnie", "partly_cloudy")
    return WMO_WEATHER_MAP.get(code, ("Zmienna pogoda", "cloud"))


def draw_text(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: int = 0,
    align: str = "left",
) -> None:
    """Rysuje tekst z wyrównaniem left/center/right zgodnym z TrueType i load_default()."""
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    if align == "right":
        draw_x = x - text_width - bbox[0]
    elif align == "center":
        draw_x = x - text_width / 2 - bbox[0]
    else:
        draw_x = x - bbox[0]
    draw.text((draw_x, y), text, font=font, fill=fill)


def truncate_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: float,
) -> str:
    """Skraca tekst wielokropkiem, jeśli przekracza dostępną szerokość w pikselach."""
    bbox = draw.textbbox((0, 0), text, font=font)
    if bbox[2] - bbox[0] <= max_width:
        return text
    ellipsis = "…"
    trimmed = text
    while trimmed:
        trimmed = trimmed[:-1].rstrip()
        candidate = f"{trimmed}{ellipsis}"
        cbbox = draw.textbbox((0, 0), candidate, font=font)
        if cbbox[2] - cbbox[0] <= max_width:
            return candidate
    return ellipsis


def draw_sun(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, stroke: int) -> None:
    inner_r = r * 0.48
    ray_start = r * 0.66
    ray_end = r * 0.96
    draw.ellipse(
        (cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r),
        fill=255,
        outline=0,
        width=stroke,
    )
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        x1 = cx + math.cos(rad) * ray_start
        y1 = cy + math.sin(rad) * ray_start
        x2 = cx + math.cos(rad) * ray_end
        y2 = cy + math.sin(rad) * ray_end
        draw.line((x1, y1, x2, y2), fill=0, width=stroke)


def draw_cloud(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    scale: float,
    stroke: int,
    fill: int = 240,
) -> None:
    # Podstawa i kopuły chmury
    w = scale * 1.4
    h = scale * 0.52
    left = cx - w / 2
    right = cx + w / 2
    bottom = cy + h * 0.55

    # Wypełnienie chmury (bez obrysu w środku)
    circles = [
        (cx - w * 0.25, bottom - h * 0.45, h * 0.45),
        (cx - w * 0.02, bottom - h * 0.72, h * 0.58),
        (cx + w * 0.26, bottom - h * 0.48, h * 0.44),
    ]
    for ox, oy, cr in circles:
        draw.ellipse((ox - cr, oy - cr, ox + cr, oy + cr), fill=0)
    draw.rounded_rectangle(
        (left, bottom - h * 0.72, right, bottom),
        radius=h * 0.36,
        fill=0,
    )

    # Wewnętrzne wypełnienie (tworzy czysty kontur)
    inset = max(stroke, 2)
    for ox, oy, cr in circles:
        ir = max(cr - inset, 1)
        draw.ellipse((ox - ir, oy - ir, ox + ir, oy + ir), fill=fill)
    draw.rounded_rectangle(
        (left + inset, bottom - h * 0.72 + inset, right - inset, bottom - inset),
        radius=max(h * 0.36 - inset, 1),
        fill=fill,
    )


def draw_moon(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    stroke: int,
    with_stars: bool = True,
) -> None:
    """Rysuje wysokokontrastowy sierp księżyca (opcjonalnie z gwiazdkami)."""
    r1 = r * 0.88
    r2 = r * 0.76
    d = r * 0.50
    alpha = math.radians(-35)

    c2x = cx + d * math.cos(alpha)
    c2y = cy + d * math.sin(alpha)

    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))

    ux = math.cos(alpha)
    uy = math.sin(alpha)
    px = cx + a * ux
    py = cy + a * uy

    # Punkty przecięcia obu okręgów
    i1x, i1y = px - h * uy, py + h * ux
    i2x, i2y = px + h * uy, py - h * ux

    # Zewnętrzny łuk po okręgu C1 (od I1 do I2 z dala od C2)
    a1_start = math.atan2(i1y - cy, i1x - cx)
    a1_end = math.atan2(i2y - cy, i2x - cx)
    if a1_end <= a1_start:
        a1_end += 2 * math.pi

    outer_steps = 48
    points: list[tuple[float, float]] = []
    for k in range(outer_steps + 1):
        t = a1_start + (a1_end - a1_start) * (k / outer_steps)
        points.append((cx + r1 * math.cos(t), cy + r1 * math.sin(t)))

    # Wewnętrzny łuk po okręgu C2 (powrót od I2 do I1 wewnątrz C1)
    a2_start = math.atan2(i2y - c2y, i2x - c2x)
    a2_end = math.atan2(i1y - c2y, i1x - c2x)
    delta2 = (a2_end - a2_start) % (2 * math.pi)
    if delta2 > math.pi:
        delta2 -= 2 * math.pi

    inner_steps = 36
    for k in range(1, inner_steps):
        t = a2_start + delta2 * (k / inner_steps)
        points.append((c2x + r2 * math.cos(t), c2y + r2 * math.sin(t)))

    draw.polygon(points, fill=245)
    draw.line(points + [points[0]], fill=0, width=stroke, joint="curve")

    if with_stars:
        # Dwie małe czteroramienne gwiazdki po prawej górnej stronie księżyca
        for sx_off, sy_off, sr in ((0.42, -0.44, 0.14), (0.68, -0.06, 0.10)):
            sx = cx + r * sx_off
            sy = cy + r * sy_off
            arm = r * sr
            star_w = max(2, stroke - 1)
            draw.line((sx - arm, sy, sx + arm, sy), fill=0, width=star_w)
            draw.line((sx, sy - arm, sx, sy + arm), fill=0, width=star_w)


def draw_weather_icon(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    size: float,
    icon_type: str,
    is_day: bool = True,
) -> None:
    """Rysuje wysokokontrastową wektorową ikonę pogodową dla ekranu e-ink."""
    stroke = max(2, int(size / 26))

    if icon_type == "sun":
        if is_day:
            draw_sun(draw, cx, cy, size * 0.46, stroke)
        else:
            draw_moon(draw, cx, cy, size * 0.44, stroke, with_stars=True)
    elif icon_type == "partly_cloudy":
        if is_day:
            draw_sun(draw, cx + size * 0.16, cy - size * 0.16, size * 0.32, stroke)
        else:
            draw_moon(
                draw,
                cx + size * 0.18,
                cy - size * 0.16,
                size * 0.28,
                stroke,
                with_stars=False,
            )
        draw_cloud(draw, cx - size * 0.06, cy + size * 0.12, size * 0.55, stroke, fill=255)
    elif icon_type == "cloud":
        draw_cloud(draw, cx, cy + size * 0.04, size * 0.62, stroke, fill=235)
    elif icon_type == "fog":
        draw_cloud(draw, cx, cy - size * 0.08, size * 0.54, stroke, fill=240)
        for i in range(3):
            ly = cy + size * (0.20 + i * 0.12)
            half_w = size * (0.38 - i * 0.05)
            draw.line((cx - half_w, ly, cx + half_w, ly), fill=60, width=stroke)
    elif icon_type == "rain":
        draw_cloud(draw, cx, cy - size * 0.12, size * 0.56, stroke, fill=230)
        for dx in (-0.22, 0.0, 0.22):
            rx = cx + size * dx
            ry1 = cy + size * 0.18
            ry2 = cy + size * 0.38
            draw.line((rx, ry1, rx - size * 0.06, ry2), fill=0, width=stroke)
    elif icon_type == "snow":
        draw_cloud(draw, cx, cy - size * 0.12, size * 0.56, stroke, fill=245)
        dot_r = max(2, size * 0.045)
        for dx, dy in ((-0.22, 0.24), (0.0, 0.32), (0.22, 0.24)):
            sx = cx + size * dx
            sy = cy + size * dy
            draw.ellipse((sx - dot_r, sy - dot_r, sx + dot_r, sy + dot_r), fill=0)
    elif icon_type == "storm":
        draw_cloud(draw, cx, cy - size * 0.14, size * 0.56, stroke, fill=215)
        bolt = [
            (cx + size * 0.04, cy + size * 0.10),
            (cx - size * 0.08, cy + size * 0.28),
            (cx + size * 0.02, cy + size * 0.28),
            (cx - size * 0.06, cy + size * 0.46),
        ]
        draw.line(bolt, fill=0, width=max(stroke + 1, 3), joint="curve")
    else:
        draw_cloud(draw, cx, cy, size * 0.6, stroke, fill=235)


def format_day_label(iso_date: str) -> tuple[str, str]:
    """Zamienia datę YYYY-MM-DD na (polska nazwa dnia tygodnia, DD.MM)."""
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    weekday = POLISH_WEEKDAYS[dt.weekday()]
    return weekday, dt.strftime("%d.%m")


def render_weather_image(
    data: dict[str, Any],
    output_path: str | Path = DEFAULT_OUTPUT_PATH,
) -> Path:
    """Renderuje obraz 600x800 px (8-bit grayscale PNG) z danymi pogodowymi."""
    image = Image.new("L", (WIDTH, HEIGHT), color=255)
    draw = ImageDraw.Draw(image)

    # Czcionki
    font_city = load_font(40, bold=True)
    font_meta = load_font(18, bold=False)
    font_meta_small = load_font(15, bold=False)
    font_temp_big = load_font(104, bold=True)
    font_condition = load_font(24, bold=True)
    font_feels = load_font(22, bold=False)
    font_stat_label = load_font(14, bold=True)
    font_stat_val = load_font(24, bold=True)
    font_section = load_font(17, bold=True)
    font_day = load_font(19, bold=True)
    font_date = load_font(14, bold=False)
    font_desc = load_font(16, bold=False)
    font_temp_max = load_font(22, bold=True)
    font_temp_min = load_font(19, bold=False)
    font_footer = load_font(13, bold=False)

    current = data["current"]
    daily = data["daily"]

    now_local = datetime.now()
    current_time_str = current.get("time")
    if current_time_str:
        try:
            updated_dt = datetime.fromisoformat(current_time_str)
        except ValueError:
            updated_dt = now_local
    else:
        updated_dt = now_local

    # --- 1. Nagłówek: Miasto i czas aktualizacji ---
    margin_x = 36
    right_x = WIDTH - margin_x

    draw_text(draw, margin_x, 28, CITY_NAME, font_city, fill=0, align="left")
    draw_text(
        draw,
        right_x,
        32,
        f"Aktualizacja: {updated_dt.strftime('%H:%M')}",
        font_meta,
        fill=40,
        align="right",
    )
    draw_text(
        draw,
        right_x,
        58,
        updated_dt.strftime("%d.%m.%Y"),
        font_meta_small,
        fill=90,
        align="right",
    )
    draw.line((margin_x, 94, right_x, 94), fill=0, width=2)

    # --- 2. Aktualna pogoda (duża temperatura, opis, odczuwalna, ikona) ---
    temp = current["temperature_2m"]
    apparent = current["apparent_temperature"]
    weather_code = int(current.get("weather_code", 3))
    is_day = bool(current.get("is_day", 1))
    condition_text, icon_type = describe_weather(weather_code, is_day=is_day)

    draw_text(draw, margin_x, 114, f"{round(temp)}°C", font_temp_big, fill=0, align="left")
    draw_text(draw, margin_x, 234, condition_text, font_condition, fill=20, align="left")
    draw_text(
        draw,
        margin_x,
        268,
        f"Odczuwalna: {round(apparent)}°C",
        font_feels,
        fill=60,
        align="left",
    )

    draw_weather_icon(draw, cx=482, cy=188, size=132, icon_type=icon_type, is_day=is_day)

    # --- 3. Panel parametrów: wiatr, wilgotność, ciśnienie ---
    wind_speed = current["wind_speed_10m"]
    humidity = current["relative_humidity_2m"]
    pressure = current["pressure_msl"]

    box_top = 318
    box_bottom = 426
    draw.rounded_rectangle(
        (margin_x, box_top, right_x, box_bottom),
        radius=12,
        fill=248,
        outline=0,
        width=2,
    )

    col_width = (right_x - margin_x) / 3
    stats = [
        ("WIATR", f"{wind_speed:.0f} km/h"),
        ("WILGOTNOŚĆ", f"{humidity:.0f}%"),
        ("CIŚNIENIE", f"{pressure:.0f} hPa"),
    ]
    for idx, (label, value) in enumerate(stats):
        col_center = margin_x + col_width * (idx + 0.5)
        if idx > 0:
            divider_x = margin_x + col_width * idx
            draw.line((divider_x, box_top + 18, divider_x, box_bottom - 18), fill=160, width=1)
        draw_text(draw, col_center, box_top + 22, label, font_stat_label, fill=80, align="center")
        draw_text(draw, col_center, box_top + 54, value, font_stat_val, fill=0, align="center")

    # --- 4. Prognoza na kolejne 4 dni ---
    draw_text(draw, margin_x, 456, "PROGNOZA NA KOLEJNE 4 DNI", font_section, fill=40, align="left")
    draw.line((margin_x, 486, right_x, 486), fill=0, width=2)

    dates = daily.get("time", [])
    codes = daily.get("weather_code", [])
    t_max_list = daily.get("temperature_2m_max", [])
    t_min_list = daily.get("temperature_2m_min", [])
    precip_list = daily.get("precipitation_probability_max", [])

    # Pomijamy dzisiejszy dzień (indeks 0), jeśli API zwróciło 5 dni, aby pokazać kolejne 4 dni
    start_idx = 1 if len(dates) >= 5 else 0
    forecast_count = min(4, len(dates) - start_idx)

    row_start_y = 492
    row_height = 68

    for row_idx in range(forecast_count):
        i = start_idx + row_idx
        row_top = row_start_y + row_idx * row_height
        row_mid = row_top + row_height / 2

        day_name, date_str = format_day_label(dates[i])
        day_desc, day_icon = describe_weather(int(codes[i]))
        t_max = round(t_max_list[i])
        t_min = round(t_min_list[i])
        precip = precip_list[i] if i < len(precip_list) and precip_list[i] is not None else None

        # Nazwa dnia i data
        draw_text(draw, margin_x, row_top + 13, day_name, font_day, fill=0, align="left")
        draw_text(draw, margin_x, row_top + 41, date_str, font_date, fill=90, align="left")

        # Ikona pogodowa
        draw_weather_icon(draw, cx=208, cy=row_mid, size=36, icon_type=day_icon)

        # Opis pogody i opady
        desc_fitted = truncate_text(draw, day_desc, font_desc, max_width=206)
        if precip is not None:
            draw_text(draw, 238, row_top + 14, desc_fitted, font_desc, fill=40, align="left")
            draw_text(draw, 238, row_top + 41, f"Opady: {precip:.0f}%", font_date, fill=95, align="left")
        else:
            draw_text(draw, 238, row_top + 24, desc_fitted, font_desc, fill=40, align="left")

        # Temperatury max / min
        draw_text(draw, right_x - 66, row_top + 20, f"{t_max}°", font_temp_max, fill=0, align="right")
        draw_text(draw, right_x - 58, row_top + 22, "/", font_temp_min, fill=140, align="left")
        draw_text(draw, right_x, row_top + 22, f"{t_min}°", font_temp_min, fill=80, align="right")

        # Linia podziału między wierszami
        if row_idx < forecast_count - 1:
            sep_y = row_top + row_height
            draw.line((margin_x, sep_y, right_x, sep_y), fill=180, width=1)

    # --- 5. Stopka ---
    draw_text(
        draw,
        WIDTH / 2,
        774,
        "Dane pogodowe: Open-Meteo.com",
        font_footer,
        fill=120,
        align="center",
    )

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")
    return out_path


def render_details_image(
    data: dict[str, Any],
    air_quality: dict[str, Any] | None = None,
    output_path: str | Path = DOCS_DETAILS_OUTPUT_PATH,
) -> Path:
    """Renderuje drugi ekran szczegółowy (wykres 18h, smog, wschód/zachód, UV)."""
    image = Image.new("L", (WIDTH, HEIGHT), color=255)
    draw = ImageDraw.Draw(image)

    font_city = load_font(34, bold=True)
    font_subtitle = load_font(16, bold=False)
    font_meta = load_font(18, bold=False)
    font_meta_small = load_font(15, bold=False)
    font_section = load_font(17, bold=True)
    font_axis = load_font(14, bold=False)
    font_point = load_font(15, bold=True)
    font_legend = load_font(14, bold=False)
    font_aqi_badge = load_font(22, bold=True)
    font_stat_label = load_font(13, bold=True)
    font_stat_val = load_font(25, bold=True)
    font_footer = load_font(13, bold=False)

    current = data["current"]
    daily = data.get("daily", {})
    hourly = data.get("hourly", {})

    now_local = datetime.now()
    current_time_str = current.get("time")
    if current_time_str:
        try:
            updated_dt = datetime.fromisoformat(current_time_str)
        except ValueError:
            updated_dt = now_local
    else:
        updated_dt = now_local

    margin_x = 36
    right_x = WIDTH - margin_x

    # --- 1. Nagłówek ---
    draw_text(draw, margin_x, 24, CITY_NAME, font_city, fill=0, align="left")
    draw_text(draw, margin_x, 64, "Szczegóły • 18h i smog", font_subtitle, fill=80, align="left")
    draw_text(
        draw,
        right_x,
        32,
        f"Aktualizacja: {updated_dt.strftime('%H:%M')}",
        font_meta,
        fill=40,
        align="right",
    )
    draw_text(
        draw,
        right_x,
        58,
        updated_dt.strftime("%d.%m.%Y"),
        font_meta_small,
        fill=90,
        align="right",
    )
    draw.line((margin_x, 94, right_x, 94), fill=0, width=2)

    # --- 2. Wykres godzinowy 18h (temperatura + prawdopodobieństwo opadów) ---
    draw_text(draw, margin_x, 110, "PROGNOZA GODZINOWA (18H)", font_section, fill=40, align="left")
    draw.line((margin_x, 138, right_x, 138), fill=0, width=2)

    h_times = hourly.get("time", [])
    h_temps = hourly.get("temperature_2m", [])
    h_precip = hourly.get("precipitation_probability", [])

    # Znajdź bieżącą godzinę w tablicy hourly
    target_hour_key = updated_dt.strftime("%Y-%m-%dT%H:00")
    start_idx = 0
    for idx, ts in enumerate(h_times):
        if ts >= target_hour_key:
            start_idx = idx
            break

    count = min(18, len(h_times) - start_idx, len(h_temps) - start_idx)
    chart_left = 74
    chart_right = right_x - 20
    chart_top = 172
    chart_bottom = 352
    chart_w = chart_right - chart_left
    chart_h = chart_bottom - chart_top

    if count >= 2:
        slice_times = h_times[start_idx : start_idx + count]
        slice_temps = [float(v) for v in h_temps[start_idx : start_idx + count]]
        slice_precip = [
            float(h_precip[start_idx + k])
            if (start_idx + k) < len(h_precip) and h_precip[start_idx + k] is not None
            else 0.0
            for k in range(count)
        ]

        t_min = math.floor(min(slice_temps)) - 1
        t_max = math.ceil(max(slice_temps)) + 1
        if t_max - t_min < 4:
            mid = (t_min + t_max) / 2
            t_min = math.floor(mid - 2)
            t_max = math.ceil(mid + 2)
        t_span = max(t_max - t_min, 1)

        # Siatka pozioma + etykiety osi Y (°C)
        for step in (0.0, 0.5, 1.0):
            gy = chart_bottom - step * chart_h
            val = t_min + step * t_span
            draw.line((chart_left, gy, chart_right, gy), fill=200 if step > 0 else 100, width=1)
            draw_text(draw, chart_left - 10, gy - 8, f"{round(val)}°", font_axis, fill=80, align="right")

        # Słupki opadów w dolnej części wykresu (0–100% -> 0–55% wysokości wykresu)
        bar_w = max(8, int(chart_w / count * 0.55))
        for k in range(count):
            px = chart_left + (chart_w * k / (count - 1))
            prob = max(0.0, min(100.0, slice_precip[k]))
            if prob > 0:
                bar_h = (prob / 100.0) * (chart_h * 0.55)
                x1 = max(chart_left, px - bar_w / 2)
                x2 = min(chart_right, px + bar_w / 2)
                draw.rectangle((x1, chart_bottom - bar_h, x2, chart_bottom), fill=215, outline=130, width=1)

        # Krzywa temperatury
        pts: list[tuple[float, float]] = []
        for k in range(count):
            px = chart_left + (chart_w * k / (count - 1))
            py = chart_bottom - ((slice_temps[k] - t_min) / t_span) * chart_h
            pts.append((px, py))

        draw.line(pts, fill=0, width=4, joint="curve")

        # Punkty + etykiety co 3 godziny + ostatnia godzina
        label_indices = list(range(0, count, 3))
        if (count - 1) not in label_indices and (count - 1) - label_indices[-1] >= 2:
            label_indices.append(count - 1)

        for k in label_indices:
            px, py = pts[k]
            draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=0, outline=255, width=1)
            # Etykieta temperatury nad punktem (albo pod, jeśli bardzo wysoko)
            label_y = py - 24 if py > chart_top + 26 else py + 10
            draw_text(draw, px, label_y, f"{round(slice_temps[k])}°", font_point, fill=0, align="center")
            # Godzina na osi X
            hour_lbl = slice_times[k][11:16] if len(slice_times[k]) >= 16 else slice_times[k]
            draw_text(draw, px, chart_bottom + 10, hour_lbl, font_axis, fill=60, align="center")
            # Prawdopodobieństwo opadów pod godziną (jeśli > 0%)
            if slice_precip[k] >= 10:
                draw_text(
                    draw,
                    px,
                    chart_bottom + 29,
                    f"{round(slice_precip[k])}%",
                    font_axis,
                    fill=100,
                    align="center",
                )
    else:
        draw_text(draw, WIDTH / 2, 250, "Brak danych godzinowych", font_meta, fill=90, align="center")

    # Legenda wykresu
    draw.line((margin_x, 412, margin_x + 24, 412), fill=0, width=4)
    draw_text(draw, margin_x + 32, 403, "Temperatura (°C)", font_legend, fill=60, align="left")
    draw.rectangle((235, 405, 251, 419), fill=215, outline=130, width=1)
    draw_text(draw, 259, 403, "Szansa opadów (%)", font_legend, fill=60, align="left")

    # --- 3. Jakość powietrza (smog) ---
    draw_text(draw, margin_x, 444, "JAKOŚĆ POWIETRZA (SMOG)", font_section, fill=40, align="left")
    draw.line((margin_x, 472, right_x, 472), fill=0, width=2)

    aq_top = 486
    aq_bottom = 602
    draw.rounded_rectangle((margin_x, aq_top, right_x, aq_bottom), radius=12, fill=248, outline=0, width=2)

    aq_cur = (air_quality or {}).get("current", {})
    aqi_val = aq_cur.get("european_aqi")
    pm25_val = aq_cur.get("pm2_5")
    pm10_val = aq_cur.get("pm10")

    if aqi_val is not None:
        aqi_label, is_alert = describe_aqi(float(aqi_val))
        split_x = 304
        draw.line((split_x, aq_top + 18, split_x, aq_bottom - 18), fill=160, width=1)

        # Lewa część: ocena + indeks
        badge_left = margin_x + 18
        badge_right = split_x - 18
        badge_top = aq_top + 20
        badge_bottom = aq_top + 64
        if is_alert:
            draw.rounded_rectangle((badge_left, badge_top, badge_right, badge_bottom), radius=8, fill=0)
            draw_text(
                draw,
                (badge_left + badge_right) / 2,
                badge_top + 10,
                aqi_label,
                font_aqi_badge,
                fill=255,
                align="center",
            )
        else:
            draw_text(
                draw,
                (badge_left + badge_right) / 2,
                badge_top + 10,
                aqi_label,
                font_aqi_badge,
                fill=0,
                align="center",
            )
        draw_text(
            draw,
            (badge_left + badge_right) / 2,
            aq_top + 76,
            f"Indeks EAQI: {float(aqi_val):.0f}",
            font_meta_small,
            fill=70,
            align="center",
        )

        # Prawa część: PM2.5 oraz PM10
        pm_col_w = (right_x - split_x) / 2
        pm_stats = [
            ("PM2.5 (µg/m³)", f"{float(pm25_val):.0f}" if pm25_val is not None else "—"),
            ("PM10 (µg/m³)", f"{float(pm10_val):.0f}" if pm10_val is not None else "—"),
        ]
        for idx, (lbl, val) in enumerate(pm_stats):
            cx = split_x + pm_col_w * (idx + 0.5)
            if idx > 0:
                dx = split_x + pm_col_w
                draw.line((dx, aq_top + 24, dx, aq_bottom - 24), fill=190, width=1)
            draw_text(draw, cx, aq_top + 26, lbl, font_stat_label, fill=80, align="center")
            draw_text(draw, cx, aq_top + 56, val, font_stat_val, fill=0, align="center")
    else:
        draw_text(
            draw,
            WIDTH / 2,
            aq_top + 48,
            "Dane o jakości powietrza chwilowo niedostępne",
            font_meta,
            fill=90,
            align="center",
        )

    # --- 4. Słońce i indeks UV (dzisiaj) ---
    draw_text(draw, margin_x, 624, "SŁOŃCE I INDEKS UV (DZISIAJ)", font_section, fill=40, align="left")
    draw.line((margin_x, 652, right_x, 652), fill=0, width=2)

    sun_top = 666
    sun_bottom = 756
    draw.rounded_rectangle((margin_x, sun_top, right_x, sun_bottom), radius=12, fill=248, outline=0, width=2)

    sunrises = daily.get("sunrise", [])
    sunsets = daily.get("sunset", [])
    uvs = daily.get("uv_index_max", [])

    sunrise_str = sunrises[0][11:16] if sunrises and len(sunrises[0]) >= 16 else "—"
    sunset_str = sunsets[0][11:16] if sunsets and len(sunsets[0]) >= 16 else "—"
    uv_str = f"{float(uvs[0]):.1f}" if uvs and uvs[0] is not None else "—"

    col_w = (right_x - margin_x) / 3
    sun_stats = [
        ("WSCHÓD", sunrise_str),
        ("ZACHÓD", sunset_str),
        ("MAKS. UV", uv_str),
    ]
    for idx, (lbl, val) in enumerate(sun_stats):
        cx = margin_x + col_w * (idx + 0.5)
        if idx > 0:
            dx = margin_x + col_w * idx
            draw.line((dx, sun_top + 16, dx, sun_bottom - 16), fill=160, width=1)
        draw_text(draw, cx, sun_top + 18, lbl, font_stat_label, fill=80, align="center")
        draw_text(draw, cx, sun_top + 48, val, font_stat_val, fill=0, align="center")

    # --- 5. Stopka ---
    draw_text(
        draw,
        WIDTH / 2,
        774,
        "Ekran 2/2 • Przycisk zasilania przełącza widok • Open-Meteo.com",
        font_footer,
        fill=120,
        align="center",
    )

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")
    return out_path


def generate_weather_image(output_path: str | Path = DEFAULT_OUTPUT_PATH) -> Path:
    """Pobiera aktualne dane z Open-Meteo i generuje plik PNG dla Kindle 4."""
    data = fetch_weather_data()
    return render_weather_image(data, output_path=output_path)


def generate_all_images(
    weather_path: str | Path = DOCS_OUTPUT_PATH,
    details_path: str | Path = DOCS_DETAILS_OUTPUT_PATH,
) -> tuple[Path, Path]:
    """Pobiera dane z Open-Meteo i generuje oba ekrany (główny i szczegółowy)."""
    data = fetch_weather_data()
    air_quality = fetch_air_quality_data()
    saved_weather = render_weather_image(data, output_path=weather_path)
    saved_details = render_details_image(data, air_quality=air_quality, output_path=details_path)
    return saved_weather, saved_details


if __name__ == "__main__":
    weather_file, details_file = generate_all_images(DOCS_OUTPUT_PATH, DOCS_DETAILS_OUTPUT_PATH)
    print(f"Wygenerowano obrazy pogodowe: {weather_file}, {details_file}")
