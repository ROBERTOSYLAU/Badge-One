from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, Email, To, Content
from typing import Optional
import logging
from config import get_settings
from datetime import datetime

logger = logging.getLogger(__name__)
settings = get_settings()

class EmailService:
    """Serviço de envio de emails via SendGrid"""
    
    def __init__(self):
        self.api_key = settings.sendgrid_api_key if hasattr(settings, 'sendgrid_api_key') else None
        self.sender_email = settings.sender_email if hasattr(settings, 'sender_email') else "noreply@badgeone.com.br"
        self.sender_name = "Badge One - Validação Digital"
        
        if not self.api_key:
            logger.warning("SendGrid API key não configurada. Emails serão simulados.")
            self.configured = False
        else:
            self.configured = True
            self.client = SendGridAPIClient(self.api_key)
    
    def _create_email_html(self, title: str, content: str, cta_text: Optional[str] = None, cta_url: Optional[str] = None) -> str:
        """
        Cria template HTML institucional para emails
        """
        cta_button = ""
        if cta_text and cta_url:
            cta_button = f'''
            <div style="text-align: center; margin: 30px 0;">
                <a href="{cta_url}" style="background-color: #1B4F72; color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; font-weight: 600; display: inline-block;">                    {cta_text}
                </a>
            </div>
            '''
        
        html = f'''
        <!DOCTYPE html>
        <html lang="pt-BR">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'IBM Plex Sans', Arial, sans-serif; background-color: #f4f4f4;">
            <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f4f4f4; padding: 20px;">
                <tr>
                    <td align="center">
                        <table width="600" cellpadding="0" cellspacing="0" style="background-color: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                            <!-- Header -->
                            <tr>
                                <td style="background: linear-gradient(135deg, #0A1128 0%, #0D1B2A 100%); padding: 40px 30px; text-align: center;">
                                    <h1 style="color: #B8860B; margin: 0; font-size: 28px; font-weight: 700;">Badge One</h1>
                                    <p style="color: #ffffff; margin: 10px 0 0 0; font-size: 14px;">Autoridade Nacional de Validação Digital</p>
                                </td>
                            </tr>
                            
                            <!-- Title -->
                            <tr>
                                <td style="padding: 40px 30px 20px 30px;">
                                    <h2 style="color: #0D1B2A; margin: 0; font-size: 24px; font-weight: 600;">{title}</h2>
                                </td>
                            </tr>
                            
                            <!-- Content -->
                            <tr>
                                <td style="padding: 0 30px 40px 30px; color: #333333; font-size: 16px; line-height: 1.6;">
                                    {content}
                                </td>
                            </tr>
                            
                            <!-- CTA Button -->
                            {cta_button}
                            
                            <!-- Footer -->
                            <tr>
                                <td style="background-color: #f8f9fa; padding: 30px; text-align: center; border-top: 3px solid #B8860B;">
                                    <p style="color: #666666; font-size: 14px; margin: 0 0 10px 0;">
                                        Este é um email automático do sistema Badge One
                                    </p>
                                    <p style="color: #999999; font-size: 12px; margin: 0;">
                                        © {datetime.utcnow().year} Badge One - Todos os direitos reservados
                                    </p>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
        </body>
        </html>
        '''
        return html
    
    async def send_badge_issued_email(
        self,
        recipient_email: str,
        recipient_name: str,
        badge_type: str,
        badge_id: str,
        organization_name: str,
        verification_url: str,
        expiration_date: Optional[datetime] = None
    ) -> bool:
        """
        Envia email de confirmação de emissão de badge
        """
        if not self.configured:
            logger.info(f"[SIMULADO] Email de emissão enviado para {recipient_email}")
            return True
        
        expiry_text = ""
        if expiration_date:
            expiry_text = f"<p style='color: #d32f2f;'><strong>Validade:</strong> {expiration_date.strftime('%d/%m/%Y')}</p>"
        
        content = f'''
        <p>Olá <strong>{recipient_name}</strong>,</p>
        
        <p>Temos o prazer de informar que sua credencial digital foi emitida com sucesso!</p>
        
        <div style="background-color: #f0f7ff; border-left: 4px solid #1B4F72; padding: 20px; margin: 20px 0;">
            <p style="margin: 0 0 10px 0;"><strong>Tipo de Credencial:</strong> {badge_type}</p>
            <p style="margin: 0 0 10px 0;"><strong>Organização Emissora:</strong> {organization_name}</p>
            <p style="margin: 0 0 10px 0;"><strong>ID da Credencial:</strong> {badge_id}</p>
            {expiry_text}
        </div>
        
        <p>Sua credencial está registrada de forma <strong>imutável</strong> no blockchain Polygon e seus metadados estão armazenados de forma descentralizada no IPFS.</p>
        
        <p>Você pode verificar a autenticidade e baixar seu certificado digital a qualquer momento.</p>
        '''
        
        html = self._create_email_html(
            title="✅ Credencial Digital Emitida",
            content=content,
            cta_text="Verificar Credencial",
            cta_url=verification_url
        )
        
        try:
            message = Mail(
                from_email=Email(self.sender_email, self.sender_name),
                to_emails=To(recipient_email),
                subject=f"Sua Credencial Digital foi Emitida - {badge_type}",
                html_content=Content("text/html", html)
            )
            
            response = self.client.send(message)
            logger.info(f"Email de emissão enviado para {recipient_email}: {response.status_code}")
            return response.status_code == 202
            
        except Exception as e:
            logger.error(f"Erro ao enviar email de emissão: {e}")
            return False
    
    async def send_badge_expiring_soon_email(
        self,
        recipient_email: str,
        recipient_name: str,
        badge_type: str,
        expiration_date: datetime,
        days_remaining: int,
        verification_url: str
    ) -> bool:
        """
        Envia email de alerta de expiração próxima
        """
        if not self.configured:
            logger.info(f"[SIMULADO] Email de expiração enviado para {recipient_email}")
            return True
        
        content = f'''
        <p>Olá <strong>{recipient_name}</strong>,</p>
        
        <p>Este é um lembrete importante sobre sua credencial digital.</p>
        
        <div style="background-color: #fff3cd; border-left: 4px solid #ff9800; padding: 20px; margin: 20px 0;">
            <p style="margin: 0 0 10px 0;"><strong>⚠️ Sua credencial está próxima do vencimento!</strong></p>
            <p style="margin: 0 0 10px 0;"><strong>Tipo:</strong> {badge_type}</p>
            <p style="margin: 0 0 10px 0;"><strong>Expira em:</strong> {expiration_date.strftime('%d/%m/%Y')}</p>
            <p style="margin: 0; color: #d32f2f;"><strong>Dias restantes:</strong> {days_remaining} dia(s)</p>
        </div>
        
        <p>Entre em contato com a organização emissora para renovar sua credencial se necessário.</p>
        
        <p>Após a data de expiração, a credencial não será mais considerada válida nas verificações públicas.</p>
        '''
        
        html = self._create_email_html(
            title="⚠️ Credencial Expirando em Breve",
            content=content,
            cta_text="Ver Credencial",
            cta_url=verification_url
        )
        
        try:
            message = Mail(
                from_email=Email(self.sender_email, self.sender_name),
                to_emails=To(recipient_email),
                subject=f"⚠️ Sua Credencial Expira em {days_remaining} Dia(s)",
                html_content=Content("text/html", html)
            )
            
            response = self.client.send(message)
            logger.info(f"Email de expiração enviado para {recipient_email}")
            return response.status_code == 202
            
        except Exception as e:
            logger.error(f"Erro ao enviar email de expiração: {e}")
            return False
    
    async def send_badge_revoked_email(
        self,
        recipient_email: str,
        recipient_name: str,
        badge_type: str,
        revocation_reason: str,
        organization_name: str
    ) -> bool:
        """
        Envia email de notificação de revogação
        """
        if not self.configured:
            logger.info(f"[SIMULADO] Email de revogação enviado para {recipient_email}")
            return True
        
        content = f'''
        <p>Olá <strong>{recipient_name}</strong>,</p>
        
        <p>Informamos que sua credencial digital foi <strong>revogada</strong>.</p>
        
        <div style="background-color: #ffebee; border-left: 4px solid #d32f2f; padding: 20px; margin: 20px 0;">
            <p style="margin: 0 0 10px 0;"><strong>Tipo de Credencial:</strong> {badge_type}</p>
            <p style="margin: 0 0 10px 0;"><strong>Organização:</strong> {organization_name}</p>
            <p style="margin: 0 0 10px 0;"><strong>Motivo da Revogação:</strong></p>
            <p style="margin: 0; padding: 10px; background-color: white; border-radius: 4px;">{revocation_reason}</p>
        </div>
        
        <p>A credencial não é mais válida e não poderá ser utilizada para verificação.</p>
        
        <p>O registro da revogação foi permanentemente registrado no blockchain para fins de auditoria.</p>
        
        <p>Se você tiver dúvidas sobre esta revogação, entre em contato com a organização emissora.</p>
        '''
        
        html = self._create_email_html(
            title="🚫 Credencial Revogada",
            content=content
        )
        
        try:
            message = Mail(
                from_email=Email(self.sender_email, self.sender_name),
                to_emails=To(recipient_email),
                subject=f"Notificação: Credencial Digital Revogada",
                html_content=Content("text/html", html)
            )
            
            response = self.client.send(message)
            logger.info(f"Email de revogação enviado para {recipient_email}")
            return response.status_code == 202
            
        except Exception as e:
            logger.error(f"Erro ao enviar email de revogação: {e}")
            return False

# Singleton instance
_email_service: Optional[EmailService] = None

def get_email_service() -> EmailService:
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service