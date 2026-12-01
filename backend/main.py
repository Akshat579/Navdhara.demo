
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from dotenv import load_dotenv

from backend.mqtt.mqtt_client import start_mqtt_client, stop_mqtt_client


from backend.routes.cow_routes import router as cow_router
from backend.routes.health_routes import router as health_router
from backend.routes.milk_routes import router as milk_router
from backend.routes.reports_routes import router as reports_router
from backend.routes.settings_routes import router as settings_router
from backend.routes.auth_routes import router as auth_router
from backend.database.init_db import create_tables
from backend.routes.ai_routes import router as ai_router
from backend.routes.sensor_routes import router as sensor_router
from backend.routes.dairy_sensor_routes import router as dairy_sensor_router
from backend.routes.veterinary_routes import router as veterinary_router
from backend.database.dairy_sensor_schema import create_dairy_sensor_tables



# Project directories
BASE_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# Load local configuration and initialize the database
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
create_tables()
create_dairy_sensor_tables()


@asynccontextmanager
async def lifespan(app: FastAPI):
    mqtt_client = start_mqtt_client()
    app.state.mqtt_client = mqtt_client
    yield
    stop_mqtt_client(mqtt_client)


# FastAPI application
app = FastAPI(
    title="NAVDHARA - DairyVerse AI",
    description="Integrated Smart Dairy Farm Management System",
    version="1.0.0",
    lifespan=lifespan
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5501",
        "http://localhost:5501",
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API routers
app.include_router(auth_router)
app.include_router(cow_router)
app.include_router(health_router)
app.include_router(milk_router)
app.include_router(reports_router)
app.include_router(settings_router)
app.include_router(ai_router)
app.include_router(sensor_router)
app.include_router(dairy_sensor_router)
app.include_router(veterinary_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to NAVDHARA - DairyVerse AI!",
        "status": "Backend is running successfully"
    }
