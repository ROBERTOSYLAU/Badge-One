from fastapi import APIRouter, HTTPException, Depends, status
from motor.motor_asyncio import AsyncIOMotorClient
from models import User, UserCreate, UserLogin, Token, UserRole
from auth import get_password_hash, verify_password, create_access_token, get_current_active_user
from datetime import datetime, timedelta
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["autenticação"])

# MongoDB
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate):
    """
    Registra novo usuário (primeiro usuário torna-se SUPER_ADMIN automaticamente)
    """
    # Verifica se email já existe
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email já cadastrado"
        )
    
    # Se for o primeiro usuário, torna super admin
    user_count = await db.users.count_documents({})
    if user_count == 0:
        user_data.role = UserRole.SUPER_ADMIN
        logger.info("Primeiro usuário registrado como SUPER_ADMIN")
    
    # Cria usuário
    user = User(
        email=user_data.email,
        name=user_data.name,
        password_hash=get_password_hash(user_data.password),
        role=user_data.role,
        organization_id="",  # Será definido ao criar/entrar em organização
        department_ids=user_data.department_ids
    )
    
    user_dict = user.model_dump()
    user_dict['created_at'] = user_dict['created_at'].isoformat()
    user_dict['updated_at'] = user_dict['updated_at'].isoformat()
    if user_dict.get('last_login'):
        user_dict['last_login'] = user_dict['last_login'].isoformat()
    
    await db.users.insert_one(user_dict)
    
    # Cria token
    access_token = create_access_token(data={"sub": user.id})
    
    return Token(
        access_token=access_token,
        user={
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role
        }
    )

@router.post("/login", response_model=Token)
async def login(credentials: UserLogin):
    """
    Autentica usuário e retorna token JWT
    """
    user_doc = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    
    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos"
        )
    
    # Convert ISO strings back
    for field in ['created_at', 'updated_at', 'last_login']:
        if field in user_doc and isinstance(user_doc[field], str):
            user_doc[field] = datetime.fromisoformat(user_doc[field])
    
    user = User(**user_doc)
    
    if not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo"
        )
    
    # Atualiza último login
    await db.users.update_one(
        {"id": user.id},
        {"$set": {"last_login": datetime.utcnow().isoformat()}}
    )
    
    # Cria token
    access_token = create_access_token(data={"sub": user.id})
    
    return Token(
        access_token=access_token,
        user={
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "organization_id": user.organization_id
        }
    )

@router.get("/me")
async def get_current_user_info(current_user: User = Depends(get_current_active_user)):
    """
    Retorna informações do usuário autenticado
    """
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "role": current_user.role,
        "organization_id": current_user.organization_id,
        "department_ids": current_user.department_ids,
        "is_active": current_user.is_active
    }