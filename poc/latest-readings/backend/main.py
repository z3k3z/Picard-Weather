from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from models import LatestReadings
from readings import LatestReadingsProvider


app = FastAPI(
    title="Picard Weather",
    version="0.2.0",
)

provider = LatestReadingsProvider(
    Path("/var/lib/weather/raw")
)


@app.get(
    "/api/weather/latest",
    response_model=LatestReadings,
)
def get_latest_readings() -> LatestReadings:
    return provider.get_latest()


frontend_dir = (
    Path(__file__).resolve().parent.parent
    / "frontend"
    / "dist"
)

app.mount(
    "/",
    StaticFiles(directory=frontend_dir, html=True),
    name="frontend",
)
