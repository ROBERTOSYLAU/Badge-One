from fastapi import APIRouter, HTTPException, Depends, Request
from emergentintegrations.payments.stripe.checkout import (
    StripeCheckout,
    CheckoutSessionRequest,
    CheckoutSessionResponse
)
from motor.motor_asyncio import AsyncIOMotorClient
from models import User, Payment, PaymentStatus, SubscriptionTier
from auth import get_current_active_user
from config import get_settings
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/payments", tags=["pagamentos"])

settings = get_settings()

# MongoDB
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Planos de assinatura
SUBSCRIPTION_PLANS = {
    SubscriptionTier.STARTER: {
        "name": "Starter",
        "price": 49.90,
        "badges_per_month": 10
    },
    SubscriptionTier.PRO: {
        "name": "Profissional",
        "price": 199.90,
        "badges_per_month": 100
    },
    SubscriptionTier.ENTERPRISE: {
        "name": "Enterprise",
        "price": 999.90,
        "badges_per_month": -1  # Ilimitado
    }
}

@router.post("/checkout/session")
async def create_checkout_session(
    subscription_tier: SubscriptionTier,
    request: Request,
    current_user: User = Depends(get_current_active_user)
):
    """
    Cria sessão de checkout Stripe para upgrade de plano
    """
    if not current_user.organization_id:
        raise HTTPException(
            status_code=400,
            detail="Usuário não vinculado a organização"
        )
    
    # Obtém host do frontend
    origin = request.headers.get("origin") or request.headers.get("referer", "http://localhost:3000")
    if origin.endswith("/"):
        origin = origin[:-1]
    
    plan = SUBSCRIPTION_PLANS.get(subscription_tier)
    if not plan:
        raise HTTPException(status_code=400, detail="Plano inválido")
    
    # Inicializa Stripe
    host_url = str(request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/payments/webhook/stripe"
    stripe_checkout = StripeCheckout(
        api_key=settings.stripe_api_key,
        webhook_url=webhook_url
    )
    
    # URLs de sucesso/cancelamento
    success_url = f"{origin}/dashboard?session_id={{{{CHECKOUT_SESSION_ID}}}}"
    cancel_url = f"{origin}/dashboard/subscription"
    
    # Cria sessão de checkout
    checkout_request = CheckoutSessionRequest(
        amount=plan["price"],
        currency="brl",
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "organization_id": current_user.organization_id,
            "user_id": current_user.id,
            "subscription_tier": subscription_tier
        }
    )
    
    session = await stripe_checkout.create_checkout_session(checkout_request)
    
    # Cria registro de pagamento
    payment = Payment(
        organization_id=current_user.organization_id,
        amount=plan["price"],
        currency="BRL",
        status=PaymentStatus.PENDING,
        stripe_session_id=session.session_id,
        subscription_tier=subscription_tier,
        metadata={
            "plan_name": plan["name"],
            "user_id": current_user.id
        }
    )
    
    payment_dict = payment.model_dump()
    payment_dict['created_at'] = payment_dict['created_at'].isoformat()
    payment_dict['updated_at'] = payment_dict['updated_at'].isoformat()
    
    await db.payments.insert_one(payment_dict)
    
    logger.info(f"Checkout criado para {current_user.organization_id}: {session.session_id}")
    
    return {"checkout_url": session.url, "session_id": session.session_id}

@router.get("/checkout/status/{session_id}")
async def get_checkout_status(
    session_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Verifica status de uma sessão de checkout
    """
    stripe_checkout = StripeCheckout(
        api_key=settings.stripe_api_key,
        webhook_url=""
    )
    
    status_response = await stripe_checkout.get_checkout_status(session_id)
    
    # Atualiza payment no banco se completo
    if status_response.payment_status == "paid":
        payment_doc = await db.payments.find_one(
            {"stripe_session_id": session_id}
        )
        
        if payment_doc and payment_doc["status"] != PaymentStatus.COMPLETED:
            # Atualiza pagamento
            await db.payments.update_one(
                {"stripe_session_id": session_id},
                {"$set": {
                    "status": PaymentStatus.COMPLETED,
                    "updated_at": datetime.utcnow().isoformat()
                }}
            )
            
            # Atualiza plano da organização
            subscription_tier = status_response.metadata.get("subscription_tier")
            if subscription_tier:
                await db.organizations.update_one(
                    {"id": current_user.organization_id},
                    {"$set": {
                        "subscription_tier": subscription_tier,
                        "badges_issued_this_month": 0,  # Reset contador
                        "updated_at": datetime.utcnow().isoformat()
                    }}
                )
                
                logger.info(f"Organização {current_user.organization_id} atualizada para {subscription_tier}")
    
    return status_response

@router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    """
    Webhook para eventos do Stripe
    """
    stripe_checkout = StripeCheckout(
        api_key=settings.stripe_api_key,
        webhook_url=""
    )
    
    body = await request.body()
    signature = request.headers.get("Stripe-Signature")
    
    try:
        webhook_response = await stripe_checkout.handle_webhook(body, signature)
        
        logger.info(f"Webhook recebido: {webhook_response.event_type}")
        
        # Processa evento
        if webhook_response.event_type == "checkout.session.completed":
            session_id = webhook_response.session_id
            
            # Atualiza pagamento
            await db.payments.update_one(
                {"stripe_session_id": session_id},
                {"$set": {
                    "status": PaymentStatus.COMPLETED,
                    "updated_at": datetime.utcnow().isoformat()
                }}
            )
            
            logger.info(f"Pagamento {session_id} marcado como completo")
        
        return {"status": "success"}
        
    except Exception as e:
        logger.error(f"Erro ao processar webhook: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/plans")
async def get_subscription_plans():
    """
    Retorna planos de assinatura disponíveis
    """
    return {
        "plans": [
            {
                "tier": tier,
                "name": data["name"],
                "price": data["price"],
                "badges_per_month": data["badges_per_month"],
                "features": [
                    f"Até {data['badges_per_month']} badges/mês" if data['badges_per_month'] != -1 else "Badges ilimitados",
                    "Registro blockchain",
                    "Armazenamento IPFS",
                    "Certificados PDF",
                    "QR Codes",
                    "Dashboard completo",
                    "API de verificação",
                    "Suporte por email" if tier != SubscriptionTier.ENTERPRISE else "Suporte prioritário"
                ]
            }
            for tier, data in SUBSCRIPTION_PLANS.items()
        ]
    }