from fastapi import APIRouter, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorClient
from models import BadgeVerification, Badge, Organization, BadgeStatus
from services.blockchain import get_blockchain_service
from services.ipfs import get_ipfs_service
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/verify", tags=["verificação pública"])

# MongoDB
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

blockchain_service = get_blockchain_service()
ipfs_service = get_ipfs_service()

@router.get("/{badge_id}", response_model=BadgeVerification)
async def verify_badge_public(badge_id: str):
    """
    Endpoint público para verificação de badges
    Usado na página /verify/{uuid}
    """
    # Busca badge
    badge_doc = await db.badges.find_one({"id": badge_id}, {"_id": 0})
    
    if not badge_doc:
        return BadgeVerification(
            valid=False,
            message="Badge não encontrado no sistema",
            blockchain_verified=False,
            ipfs_accessible=False
        )
    
    # Convert dates
    for field in ['issue_date', 'created_at', 'updated_at', 'expiration_date', 'revoked_at']:
        if field in badge_doc and badge_doc[field] and isinstance(badge_doc[field], str):
            badge_doc[field] = datetime.fromisoformat(badge_doc[field])
    
    badge = Badge(**badge_doc)
    
    # Busca organização
    org_doc = await db.organizations.find_one(
        {"id": badge.organization_id},
        {"_id": 0}
    )
    
    org_name = None
    if org_doc:
        org_name = org_doc.get("name")
    
    # Verifica status
    if badge.status == BadgeStatus.REVOKED:
        return BadgeVerification(
            valid=False,
            badge=badge,
            organization_name=org_name,
            message="Badge revogado",
            blockchain_verified=False,
            ipfs_accessible=False
        )
    
    # Verifica expiração
    if badge.expiration_date and badge.expiration_date < datetime.utcnow():
        return BadgeVerification(
            valid=False,
            badge=badge,
            organization_name=org_name,
            message=f"Badge expirado em {badge.expiration_date.strftime('%d/%m/%Y')}",
            blockchain_verified=False,
            ipfs_accessible=False
        )
    
    # Verifica blockchain
    blockchain_verified = False
    if badge.blockchain_hash:
        try:
            blockchain_verified = await blockchain_service.verify_badge_on_chain(
                badge.blockchain_hash
            )
        except Exception as e:
            logger.error(f"Erro ao verificar blockchain: {e}")
    
    # Verifica IPFS
    ipfs_accessible = False
    if badge.ipfs_cid:
        try:
            # Simples check se o CID existe
            ipfs_accessible = len(badge.ipfs_cid) > 0
        except Exception as e:
            logger.error(f"Erro ao verificar IPFS: {e}")
    
    # Incrementa view_count
    await db.badges.update_one(
        {"id": badge_id},
        {"$inc": {"view_count": 1}}
    )
    
    return BadgeVerification(
        valid=True,
        badge=badge,
        organization_name=org_name,
        message="Badge válido e ativo",
        blockchain_verified=blockchain_verified,
        ipfs_accessible=ipfs_accessible
    )

@router.get("/hash/{blockchain_hash}")
async def verify_by_blockchain_hash(blockchain_hash: str):
    """
    Verifica badge pelo hash blockchain
    """
    badge_doc = await db.badges.find_one(
        {"blockchain_hash": blockchain_hash},
        {"_id": 0}
    )
    
    if not badge_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Badge não encontrado com este hash"
        )
    
    # Redireciona para verificação completa
    badge_id = badge_doc["id"]
    return {"badge_id": badge_id, "redirect_to": f"/api/verify/{badge_id}"}

@router.get("/stats/global")
async def get_global_stats():
    """
    Estatísticas públicas do sistema
    """
    total_badges = await db.badges.count_documents({})
    active_badges = await db.badges.count_documents({"status": "active"})
    total_orgs = await db.organizations.count_documents({"is_active": True})
    
    return {
        "total_badges_issued": total_badges,
        "active_badges": active_badges,
        "total_organizations": total_orgs,
        "system_name": "Badge One",
        "system_description": "Autoridade Nacional de Validação Digital"
    }