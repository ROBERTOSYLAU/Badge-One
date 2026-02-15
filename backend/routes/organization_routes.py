from fastapi import APIRouter, HTTPException, Depends, status
from motor.motor_asyncio import AsyncIOMotorClient
from models import (
    Organization, OrganizationCreate, OrganizationUpdate,
    User, UserRole, SubscriptionTier
)
from auth import get_current_active_user, require_role
from services.utils import utils
from datetime import datetime
from typing import List
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/organizations", tags=["organizações"])

# MongoDB
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

@router.post("/", response_model=Organization, status_code=status.HTTP_201_CREATED)
async def create_organization(
    org_data: OrganizationCreate,
    current_user: User = Depends(get_current_active_user)
):
    """
    Cria nova organização
    """
    # Valida CNPJ se fornecido
    if org_data.cnpj:
        if not utils.validate_cnpj(org_data.cnpj):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CNPJ inválido"
            )
    
    # Cria organização
    org = Organization(
        name=org_data.name,
        cnpj_hash=utils.create_document_hash(org_data.cnpj) if org_data.cnpj else None,
        description=org_data.description,
        website=org_data.website,
        subscription_tier=SubscriptionTier.STARTER
    )
    
    org_dict = org.model_dump()
    org_dict['created_at'] = org_dict['created_at'].isoformat()
    org_dict['updated_at'] = org_dict['updated_at'].isoformat()
    
    await db.organizations.insert_one(org_dict)
    
    # Atualiza usuário para vincular à organização e tornar ADMIN
    await db.users.update_one(
        {"id": current_user.id},
        {"$set": {
            "organization_id": org.id,
            "role": UserRole.ADMIN,
            "updated_at": datetime.utcnow().isoformat()
        }}
    )
    
    logger.info(f"Organização {org.name} criada por {current_user.email}")
    
    return org

@router.get("/", response_model=List[Organization])
async def list_organizations(
    current_user: User = Depends(require_role([UserRole.SUPER_ADMIN]))
):
    """
    Lista todas as organizações (apenas SUPER_ADMIN)
    """
    orgs = await db.organizations.find({}, {"_id": 0}).to_list(1000)
    
    for org in orgs:
        if isinstance(org['created_at'], str):
            org['created_at'] = datetime.fromisoformat(org['created_at'])
        if isinstance(org['updated_at'], str):
            org['updated_at'] = datetime.fromisoformat(org['updated_at'])
    
    return orgs

@router.get("/{org_id}", response_model=Organization)
async def get_organization(
    org_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Obtém detalhes de uma organização
    """
    # Verifica permissão
    if current_user.role != UserRole.SUPER_ADMIN and current_user.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão para acessar esta organização"
        )
    
    org_doc = await db.organizations.find_one({"id": org_id}, {"_id": 0})
    
    if not org_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organização não encontrada"
        )
    
    if isinstance(org_doc['created_at'], str):
        org_doc['created_at'] = datetime.fromisoformat(org_doc['created_at'])
    if isinstance(org_doc['updated_at'], str):
        org_doc['updated_at'] = datetime.fromisoformat(org_doc['updated_at'])
    
    return Organization(**org_doc)

@router.get("/my/organization", response_model=Organization)
async def get_my_organization(
    current_user: User = Depends(get_current_active_user)
):
    """
    Obtém a organização do usuário autenticado
    """
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuário não vinculado a nenhuma organização"
        )
    
    org_doc = await db.organizations.find_one(
        {"id": current_user.organization_id},
        {"_id": 0}
    )
    
    if not org_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organização não encontrada"
        )
    
    if isinstance(org_doc['created_at'], str):
        org_doc['created_at'] = datetime.fromisoformat(org_doc['created_at'])
    if isinstance(org_doc['updated_at'], str):
        org_doc['updated_at'] = datetime.fromisoformat(org_doc['updated_at'])
    
    return Organization(**org_doc)

@router.patch("/{org_id}", response_model=Organization)
async def update_organization(
    org_id: str,
    org_update: OrganizationUpdate,
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.SUPER_ADMIN]))
):
    """
    Atualiza dados da organização
    """
    # Verifica permissão
    if current_user.role != UserRole.SUPER_ADMIN and current_user.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão para editar esta organização"
        )
    
    org_doc = await db.organizations.find_one({"id": org_id})
    if not org_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organização não encontrada"
        )
    
    # Prepara update
    update_data = org_update.model_dump(exclude_unset=True)
    if update_data:
        update_data['updated_at'] = datetime.utcnow().isoformat()
        
        await db.organizations.update_one(
            {"id": org_id},
            {"$set": update_data}
        )
    
    # Retorna organização atualizada
    updated_org = await db.organizations.find_one({"id": org_id}, {"_id": 0})
    
    if isinstance(updated_org['created_at'], str):
        updated_org['created_at'] = datetime.fromisoformat(updated_org['created_at'])
    if isinstance(updated_org['updated_at'], str):
        updated_org['updated_at'] = datetime.fromisoformat(updated_org['updated_at'])
    
    logger.info(f"Organização {org_id} atualizada por {current_user.email}")
    
    return Organization(**updated_org)

@router.get("/{org_id}/stats")
async def get_organization_stats(
    org_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Retorna estatísticas da organização
    """
    if current_user.role != UserRole.SUPER_ADMIN and current_user.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão"
        )
    
    # Conta badges
    total_badges = await db.badges.count_documents({"organization_id": org_id})
    active_badges = await db.badges.count_documents({
        "organization_id": org_id,
        "status": "active"
    })
    revoked_badges = await db.badges.count_documents({
        "organization_id": org_id,
        "status": "revoked"
    })
    
    # Conta usuários
    total_users = await db.users.count_documents({"organization_id": org_id})
    
    # Conta departamentos
    total_departments = await db.departments.count_documents({"organization_id": org_id})
    
    return {
        "organization_id": org_id,
        "badges": {
            "total": total_badges,
            "active": active_badges,
            "revoked": revoked_badges
        },
        "users": total_users,
        "departments": total_departments
    }