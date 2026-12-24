from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.entities import MarketPrice
from app.seed.demo_data import seed_demo
from app.services.real_data_ingest import ingest_real_market_prices

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="FarmerConnect AI - Intelligent Agricultural Market Discovery & Connectivity Ecosystem",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list + ["*"] if settings.app_env == "development" else settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path("./storage").mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo(db)
        # On a fresh deployment, pull real historical market prices from
        # CEDA/AGMARKNET automatically. If offline, the app still starts.
        if db.query(MarketPrice).count() == 0:
            try:
                ingest_real_market_prices(db)
            except Exception as exc:  # noqa: BLE001
                print(f"Warning: real market-price ingest skipped: {exc}")
    finally:
        db.close()


app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health")
def health():
    return {"status": "ok", "service": "farmerconnect-ai-backend", "env": settings.app_env}


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def root():
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {
        "name": settings.app_name,
        "tagline": "Grow Better. Connect Smarter. Sell With Intelligence.",
        "docs": "/docs",
        "health": "/health",
    }
