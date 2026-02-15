from fastapi import APIRouter, HTTPException, Depends, status, Response

from models import (
    Badge, BadgeCreate, BadgeUpdate, BadgeRevoke, BadgeStatus,
    User, UserRole, Organization, BadgeVerification, SubscriptionTier
)
from auth import get_current_active_user, require_role
from services.blockchain import get_blockchain_service
from services.ipfs import get_ipfs_service
from services.storage import get_storage_service
from services.utils import utils
from services.email import get_email_service
from datetime import datetime
from typing import List, Optional
import os
from database import db
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/badges", tags=["badges"])

# MongoDB

# Serviços
blockchain_service = get_blockchain_service()
ipfs_service = get_ipfs_service()
storage_service = get_storage_service()
email_service = get_email_service()

# Limites por plano de assinatura
SUBSCRIPTION_LIMITS = {
    SubscriptionTier.STARTER: 10,
    SubscriptionTier.PRO: 100,
    SubscriptionTier.ENTERPRISE: -1  # Ilimitado
}

@router.post("/", response_model=Badge, status_code=status.HTTP_201_CREATED)
async def issue_badge(
    badge_data: BadgeCreate,
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.ISSUER]))
):
    """
    Emite um novo badge digital com registro blockchain e IPFS
    """
    # Verifica organização
    org_doc = await db.organizations.find_one(
        {"id": current_user.organization_id},
        {"_id": 0}
    )
    
    if not org_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organização não encontrada"
        )
    
    # Convert dates
    for field in ['created_at', 'updated_at']:
        if field in org_doc and isinstance(org_doc[field], str):
            org_doc[field] = datetime.fromisoformat(org_doc[field])
    
    org = Organization(**org_doc)
    
    # Verifica limite de badges do plano
    limit = SUBSCRIPTION_LIMITS.get(org.subscription_tier, 10)
    if limit != -1 and org.badges_issued_this_month >= limit:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Limite de {limit} badges por mês atingido. Faça upgrade do plano."
        )
    
    # Valida CPF se fornecido
    if badge_data.holder_document and not utils.validate_cpf(badge_data.holder_document):
        logger.warning(f"CPF inválido fornecido: {badge_data.holder_document[:3]}***")
    
    # Cria hash do documento (nunca armazena documento original)
    document_hash = utils.create_document_hash(badge_data.holder_document)
    
    # Cria badge
    badge = Badge(
        organization_id=current_user.organization_id,
        department_id=badge_data.department_id,
        holder_name=badge_data.holder_name,
        holder_email=badge_data.holder_email,
        document_hash=document_hash,
        description=badge_data.description,
        badge_type=badge_data.badge_type,
        issue_date=datetime.utcnow(),
        expiration_date=badge_data.expiration_date,
        metadata=badge_data.metadata,
        issued_by_user_id=current_user.id,
        status=BadgeStatus.PENDING
    )
    
    # Cria hash blockchain do badge
    badge_hash = utils.create_badge_hash({
        "id": badge.id,
        "holder_name": badge.holder_name,
        "issue_date": badge.issue_date.isoformat()
    })
    
    badge.blockchain_hash = badge_hash
    
    # Prepara metadados para IPFS
    ipfs_metadata = {
        "name": f"Badge: {badge.badge_type}",
        "description": badge.description,
        "holder": badge.holder_name,
        "issued_by": org.name,
        "issue_date": badge.issue_date.isoformat(),
        "expiration_date": badge.expiration_date.isoformat() if badge.expiration_date else None,
        "badge_type": badge.badge_type,
        "badge_id": badge.id,
        "blockchain_hash": badge_hash,
        "attributes": badge.metadata
    }
    
    # Upload para IPFS
    try:
        ipfs_result = await ipfs_service.upload_json(
            ipfs_metadata,
            filename=f"badge_{badge.id}.json"
        )
        
        if ipfs_result:
            badge.ipfs_cid = ipfs_result.get("cid")
            badge.ipfs_url = ipfs_result.get("url")
            logger.info(f"Badge metadata enviado para IPFS: {badge.ipfs_cid}")
    except Exception as e:
        logger.error(f"Erro ao enviar para IPFS: {e}")
        # Continua mesmo sem IPFS
    
    # Registra no blockchain
    try:
        blockchain_result = await blockchain_service.register_badge_on_chain(
            badge_hash=badge_hash,
            badge_name=f"{badge.badge_type} - {badge.holder_name}",
            metadata_url=badge.ipfs_url or ""
        )
        
        if blockchain_result:
            badge.tx_hash = blockchain_result.get("tx_hash")
            badge.status = BadgeStatus.ACTIVE
            logger.info(f"Badge registrado no blockchain: {badge.tx_hash}")
    except Exception as e:
        logger.error(f"Erro ao registrar no blockchain: {e}")
        badge.status = BadgeStatus.ACTIVE  # Ativa mesmo sem blockchain por enquanto
    
    # Gera QR Code
    verification_url = f"https://badgeone.com.br/verify/{badge.id}"
    badge.verification_url = verification_url
    
    try:
        qr_code_bytes = await utils.generate_qr_code(verification_url)
        qr_path = storage_service.get_qr_code_path(badge.id)
        await storage_service.save_file(qr_path, qr_code_bytes)
        badge.qr_code_url = storage_service.get_public_url("qr_code", badge.id)
        logger.info(f"QR code gerado: {badge.qr_code_url}")
    except Exception as e:
        logger.error(f"Erro ao gerar QR code: {e}")
    
    # Gera PDF do certificado
    try:
        pdf_bytes = await utils.generate_certificate_pdf(
            badge=badge,
            organization=org,
            verification_url=verification_url
        )
        pdf_path = storage_service.get_pdf_path(badge.id)
        await storage_service.save_file(pdf_path, pdf_bytes)
        badge.pdf_url = storage_service.get_public_url("pdf", badge.id)
        logger.info(f"Certificado PDF gerado: {badge.pdf_url}")
    except Exception as e:
        logger.error(f"Erro ao gerar PDF: {e}")
    
    # Salva no MongoDB
    badge_dict = badge.model_dump()
    badge_dict['issue_date'] = badge_dict['issue_date'].isoformat()
    badge_dict['created_at'] = badge_dict['created_at'].isoformat()
    badge_dict['updated_at'] = badge_dict['updated_at'].isoformat()
    
    if badge_dict.get('expiration_date'):
        badge_dict['expiration_date'] = badge_dict['expiration_date'].isoformat()
    if badge_dict.get('revoked_at'):
        badge_dict['revoked_at'] = badge_dict['revoked_at'].isoformat()
    
    await db.badges.insert_one(badge_dict)
    
    # Incrementa contador da organização
    await db.organizations.update_one(
        {"id": org.id},
        {"$inc": {"badges_issued_this_month": 1}}
    )
    
    # Log de auditoria
    await db.audit_logs.insert_one({
        "id": badge.id + "_issue",
        "organization_id": org.id,
        "user_id": current_user.id,
        "action": "badge_issued",
        "resource_type": "badge",
        "resource_id": badge.id,
        "details": {
            "badge_type": badge.badge_type,
            "holder_name": badge.holder_name
        },
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    })
    
    logger.info(f"Badge {badge.id} emitido com sucesso por {current_user.email}")
    
    # Envia email de confirmação se holder tiver email
    if badge.holder_email:
        try:
            await email_service.send_badge_issued_email(
                recipient_email=badge.holder_email,
                recipient_name=badge.holder_name,
                badge_type=badge.badge_type,
                badge_id=badge.id,
                organization_name=org.name,
                verification_url=verification_url,
                expiration_date=badge.expiration_date
            )
            logger.info(f"Email de emissão enviado para {badge.holder_email}")
        except Exception as e:
            logger.error(f"Erro ao enviar email de emissão: {e}")
            # Não falha a emissão se email falhar
    
    return badge

@router.get("/", response_model=List[Badge])
async def list_badges(
    status: Optional[BadgeStatus] = None,
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_active_user)
):
    """
    Lista badges da organização
    """
    query = {"organization_id": current_user.organization_id}
    
    if status:
        query["status"] = status
    
    badges = await db.badges.find(query, {"_id": 0}).skip(skip).limit(limit).to_list(limit)
    
    # Convert dates
    for badge in badges:
        for field in ['issue_date', 'created_at', 'updated_at', 'expiration_date', 'revoked_at']:
            if field in badge and badge[field] and isinstance(badge[field], str):
                badge[field] = datetime.fromisoformat(badge[field])
    
    return badges

@router.get("/{badge_id}", response_model=Badge)
async def get_badge(
    badge_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Obtém detalhes de um badge específico
    """
    badge_doc = await db.badges.find_one({"id": badge_id}, {"_id": 0})
    
    if not badge_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Badge não encontrado"
        )
    
    # Verifica permissão
    if badge_doc["organization_id"] != current_user.organization_id and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão para acessar este badge"
        )
    
    # Convert dates
    for field in ['issue_date', 'created_at', 'updated_at', 'expiration_date', 'revoked_at']:
        if field in badge_doc and badge_doc[field] and isinstance(badge_doc[field], str):
            badge_doc[field] = datetime.fromisoformat(badge_doc[field])
    
    # Incrementa view_count
    await db.badges.update_one(
        {"id": badge_id},
        {"$inc": {"view_count": 1}}
    )
    
    return Badge(**badge_doc)

@router.post("/{badge_id}/revoke")
async def revoke_badge(
    badge_id: str,
    revoke_data: BadgeRevoke,
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.ISSUER]))
):
    """
    Revoga um badge (torna-o inválido)
    """
    badge_doc = await db.badges.find_one({"id": badge_id})
    
    if not badge_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Badge não encontrado"
        )
    
    if badge_doc["organization_id"] != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sem permissão"
        )
    
    if badge_doc["status"] == BadgeStatus.REVOKED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Badge já está revogado"
        )
    
    # Revoga no blockchain (se configurado)
    if badge_doc.get("blockchain_hash"):
        try:
            # TODO: Implementar revogação no smart contract
            logger.info(f"Revogação no blockchain pendente para badge {badge_id}")
        except Exception as e:
            logger.error(f"Erro ao revogar no blockchain: {e}")
    
    # Atualiza badge
    await db.badges.update_one(
        {"id": badge_id},
        {"$set": {
            "status": BadgeStatus.REVOKED,
            "revoked_at": datetime.utcnow().isoformat(),
            "revoked_by_user_id": current_user.id,
            "revocation_reason": revoke_data.revocation_reason,
            "updated_at": datetime.utcnow().isoformat()
        }}
    )
    
    # Log de auditoria
    await db.audit_logs.insert_one({
        "id": badge_id + "_revoke",
        "organization_id": current_user.organization_id,
        "user_id": current_user.id,
        "action": "badge_revoked",
        "resource_type": "badge",
        "resource_id": badge_id,
        "details": {
            "reason": revoke_data.revocation_reason
        },
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    })
    
    logger.info(f"Badge {badge_id} revogado por {current_user.email}")
    
    # Envia email de notificação se holder tiver email
    if badge_doc.get("holder_email"):
        try:
            # Busca organização
            org_doc = await db.organizations.find_one(
                {"id": badge_doc["organization_id"]},
                {"_id": 0, "name": 1}
            )
            org_name = org_doc.get("name") if org_doc else "Organização"
            
            await email_service.send_badge_revoked_email(
                recipient_email=badge_doc["holder_email"],
                recipient_name=badge_doc["holder_name"],
                badge_type=badge_doc["badge_type"],
                revocation_reason=revoke_data.revocation_reason,
                organization_name=org_name
            )
            logger.info(f"Email de revogação enviado para {badge_doc['holder_email']}")
        except Exception as e:
            logger.error(f"Erro ao enviar email de revogação: {e}")
    
    return {"message": "Badge revogado com sucesso", "badge_id": badge_id}

@router.get("/{badge_id}/qr-code")
async def get_badge_qr_code(badge_id: str):
    """
    Retorna QR code do badge
    """
    qr_path = storage_service.get_qr_code_path(badge_id)
    qr_bytes = await storage_service.read_file(qr_path)
    
    if not qr_bytes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="QR code não encontrado"
        )
    
    # Incrementa scan_count
    await db.badges.update_one(
        {"id": badge_id},
        {"$inc": {"scan_count": 1}}
    )
    
    return Response(content=qr_bytes, media_type="image/png")

@router.get("/{badge_id}/certificate")
async def get_badge_certificate(badge_id: str):
    """
    Retorna certificado PDF do badge
    """
    pdf_path = storage_service.get_pdf_path(badge_id)
    pdf_bytes = await storage_service.read_file(pdf_path)
    
    if not pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Certificado não encontrado"
        )
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=badge_{badge_id}.pdf"
        }
    )
