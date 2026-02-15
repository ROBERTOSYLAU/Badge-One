from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional
import os

class Settings(BaseSettings):
    """Configurações da aplicação Badge One"""
    
    # MongoDB
    mongo_url: str
    db_name: str
    
    # Stripe
    stripe_api_key: str = "sk_test_emergent"
    
    # SendGrid
    sendgrid_api_key: Optional[str] = None
    sender_email: str = "noreply@badgeone.com.br"
    
    # Pinata IPFS
    pinata_api_key: Optional[str] = None
    pinata_api_secret: Optional[str] = None
    pinata_jwt: Optional[str] = None
    pinata_gateway: str = "gateway.pinata.cloud"
    
    # Polygon Blockchain
    polygon_rpc_url: str = "https://polygon.drpc.org"
    polygon_rpc_testnet_url: str = "https://polygon-amoy.drpc.org"
    polygon_private_key: Optional[str] = None
    polygon_wallet_address: Optional[str] = None
    contract_address: Optional[str] = None
    
    # JWT Authentication
    jwt_secret_key: str = "badge-one-super-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 hours
    
    # Application
    environment: str = "development"
    cors_origins: str = "*"
    
    # Storage
    storage_type: str = "local"  # local ou s3
    storage_path: str = "/app/backend/storage"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_s3_bucket: Optional[str] = None
    aws_region: str = "us-east-1"
    
    class Config:
        env_file = ".env"
        case_sensitive = False

@lru_cache()
def get_settings() -> Settings:
    return Settings()