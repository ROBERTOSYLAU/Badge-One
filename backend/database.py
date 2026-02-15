from motor.motor_asyncio import AsyncIOMotorClient
from config import get_settings

settings = get_settings()

# Singleton MongoDB client
_client = None
_db = None

def get_database():
    """Retorna instância do banco de dados MongoDB"""
    global _client, _db
    
    if _client is None:
        _client = AsyncIOMotorClient(settings.mongo_url)
        _db = _client[settings.db_name]
    
    return _db

# Exporta db para uso direto
db = get_database()
