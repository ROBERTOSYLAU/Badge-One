from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from datetime import datetime

# Importa rotas
from routes import (
    auth_routes,
    organization_routes,
    badge_routes,
    verify_routes,
    payment_routes
)
from config import get_settings

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

settings = get_settings()

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Badge One API",
    description="Autoridade Nacional de Validação Digital - API REST",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_routes.router)
app.include_router(organization_routes.router)
app.include_router(badge_routes.router)
app.include_router(verify_routes.router)
app.include_router(payment_routes.router)

# Root endpoint
@app.get("/api")
async def root():
    return {
        "service": "Badge One API",
        "version": "1.0.0",
        "description": "Autoridade Nacional de Validação Digital",
        "docs": "/api/docs",
        "status": "operational"
    }

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Testa conexão MongoDB
        await db.command("ping")
        db_status = "connected"
    except Exception as e:
        logger.error(f"MongoDB health check failed: {e}")
        db_status = "disconnected"
    
    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "database": db_status,
        "version": "1.0.0"
    }

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("=" * 60)
    logger.info("BADGE ONE - Autoridade Nacional de Validação Digital")
    logger.info("=" * 60)
    logger.info(f"Ambiente: {settings.environment}")
    logger.info(f"MongoDB: {settings.mongo_url}")
    logger.info(f"Database: {settings.db_name}")
    logger.info(f"Storage: {settings.storage_type}")
    logger.info("=" * 60)

@app.on_event("shutdown")
async def shutdown_db_client():
    """Cleanup on shutdown"""
    client.close()
    logger.info("Badge One API encerrado")