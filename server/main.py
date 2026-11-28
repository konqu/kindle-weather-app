from __future__ import annotations

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

try:
    from server.renderer import (
        DEFAULT_DETAILS_PATH,
        DEFAULT_OUTPUT_PATH,
        generate_all_images,
        generate_weather_image,
    )
except ImportError:
    from renderer import (
        DEFAULT_DETAILS_PATH,
        DEFAULT_OUTPUT_PATH,
        generate_all_images,
        generate_weather_image,
    )

app = FastAPI(title="Kindle 4 Weather Station")


@app.get("/weather.png")
def get_weather_png() -> FileResponse:
    """Generuje aktualny obraz pogody dla Kindle 4 i zwraca go jako PNG."""
    try:
        output_path = generate_weather_image(DEFAULT_OUTPUT_PATH)
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Nie udało się pobrać danych z Open-Meteo: {exc}",
        ) from exc

    return FileResponse(
        path=output_path,
        media_type="image/png",
        filename="weather.png",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/details.png")
def get_details_png() -> FileResponse:
    """Generuje ekran szczegółowy (wykres 18h, smog, wschód/zachód, UV) jako PNG."""
    try:
        _, details_path = generate_all_images(DEFAULT_OUTPUT_PATH, DEFAULT_DETAILS_PATH)
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Nie udało się pobrać danych z Open-Meteo: {exc}",
        ) from exc

    return FileResponse(
        path=details_path,
        media_type="image/png",
        filename="details.png",
        headers={"Cache-Control": "no-store"},
    )
