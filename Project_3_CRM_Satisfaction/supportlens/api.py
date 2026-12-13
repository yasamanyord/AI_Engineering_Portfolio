import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .analytics import report
from .data import demo, load_csv

STATIC = Path(__file__).parent / "static"


def create_app(csv_path=None):
    rows = load_csv(csv_path) if csv_path else demo()
    app = FastAPI(title="SupportLens CRM Satisfaction", version="1.0")
    app.mount("/assets", StaticFiles(directory=STATIC), name="assets")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    def health():
        return {"status": "ready"}

    @app.get("/api/options")
    def options():
        return {
            "source": "Local CSV" if csv_path else "Synthetic CRM data",
            "channels": sorted({r.channel for r in rows}),
            "topics": sorted({r.topic for r in rows}),
        }

    @app.get("/api/report")
    def satisfaction(
        days: Literal["14", "28", "56"] = "28",
        channel: str | None = None,
        topic: str | None = None,
        page: int = Query(1, ge=1, le=1000000),
    ):
        return report(rows, int(days), channel, topic, page)

    return app


app = create_app(os.getenv("SUPPORTLENS_CSV"))
