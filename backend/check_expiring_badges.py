"""
Script de verificação de badges expirando

Execute este script periodicamente (ex: diariamente via cron) para enviar
emails de alerta sobre badges próximos do vencimento.

Uso:
    python check_expiring_badges.py

Configure no cron:
    0 9 * * * cd /app/backend && /root/.venv/bin/python check_expiring_badges.py
"""

import asyncio
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Adiciona o diretório backend ao path
sys.path.insert(0, str(Path(__file__).parent))

load_dotenv()

from database import db
from services.email import get_email_service
from models import BadgeStatus
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Dias de antecedência para alertar (7, 3, 1)
ALERT_DAYS = [7, 3, 1]

async def check_and_notify_expiring_badges():
    """
    Verifica badges expirando e envia emails de alerta
    """
    email_service = get_email_service()
    
    logger.info("Iniciando verificação de badges expirando...")
    
    total_checked = 0
    total_notified = 0
    
    for days in ALERT_DAYS:
        # Data alvo (daqui a X dias)
        target_date = datetime.utcnow() + timedelta(days=days)
        target_date_start = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
        target_date_end = target_date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        # Busca badges que expiram nesta data e ainda não foram alertados hoje
        query = {
            "status": BadgeStatus.ACTIVE,
            "expiration_date": {
                "$gte": target_date_start.isoformat(),
                "$lte": target_date_end.isoformat()
            },
            "holder_email": {"$exists": True, "$ne": None}
        }
        
        badges = await db.badges.find(query, {"_id": 0}).to_list(1000)
        
        logger.info(f"Encontrados {len(badges)} badges expirando em {days} dia(s)")
        
        for badge_doc in badges:
            total_checked += 1
            
            # Verifica se já foi enviado alerta para este badge hoje
            alert_key = f"expiry_alert_{days}d_{datetime.utcnow().strftime('%Y%m%d')}"
            
            # Checa se já enviou hoje (usando metadata do badge)
            metadata = badge_doc.get("metadata", {})
            if alert_key in metadata:
                logger.debug(f"Alerta já enviado hoje para badge {badge_doc['id']}")
                continue
            
            try:
                # Converte data de string para datetime se necessário
                expiration_date = badge_doc["expiration_date"]
                if isinstance(expiration_date, str):
                    expiration_date = datetime.fromisoformat(expiration_date)
                
                verification_url = f"https://badgeone.com.br/verify/{badge_doc['id']}"
                
                # Envia email
                success = await email_service.send_badge_expiring_soon_email(
                    recipient_email=badge_doc["holder_email"],
                    recipient_name=badge_doc["holder_name"],
                    badge_type=badge_doc["badge_type"],
                    expiration_date=expiration_date,
                    days_remaining=days,
                    verification_url=verification_url
                )
                
                if success:
                    total_notified += 1
                    
                    # Marca que o alerta foi enviado
                    metadata[alert_key] = datetime.utcnow().isoformat()
                    await db.badges.update_one(
                        {"id": badge_doc["id"]},
                        {"$set": {"metadata": metadata}}
                    )
                    
                    logger.info(
                        f"Email de expiração enviado: {badge_doc['id']} "
                        f"({badge_doc['holder_email']}) - {days} dia(s)"
                    )
                else:
                    logger.warning(f"Falha ao enviar email para badge {badge_doc['id']}")
                    
            except Exception as e:
                logger.error(f"Erro ao processar badge {badge_doc['id']}: {e}")
    
    logger.info(
        f"Verificação concluída: {total_checked} badges verificados, "
        f"{total_notified} notificações enviadas"
    )
    
    return total_notified

async def main():
    """Função principal"""
    try:
        notified = await check_and_notify_expiring_badges()
        logger.info(f"✅ Processo concluído com sucesso: {notified} emails enviados")
        sys.exit(0)
    except Exception as e:
        logger.error(f"❌ Erro no processo: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
