import qrcode
import hashlib
import io
import logging
from typing import Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from datetime import datetime
from models import Badge, Organization
from PIL import Image

logger = logging.getLogger(__name__)

class UtilsService:
    """Serviço de utilitários: hashing, QR codes, PDFs"""
    
    @staticmethod
    def create_document_hash(document: str) -> str:
        """
        Cria hash SHA256 de um documento (CPF, etc)
        Nunca armazena o documento original
        """
        return hashlib.sha256(document.encode()).hexdigest()
    
    @staticmethod
    def create_badge_hash(badge_data: dict) -> str:
        """
        Cria hash único do badge para blockchain
        """
        # Combina dados importantes do badge
        data_str = f"{badge_data.get('id')}:{badge_data.get('holder_name')}:{badge_data.get('issue_date')}"
        return hashlib.sha256(data_str.encode()).hexdigest()
    
    @staticmethod
    async def generate_qr_code(
        data: str,
        size: int = 300,
        border: int = 2
    ) -> bytes:
        """
        Gera QR code como imagem PNG
        """
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=10,
                border=border,
            )
            qr.add_data(data)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Redimensiona
            img = img.resize((size, size), Image.Resampling.LANCZOS)
            
            # Converte para bytes
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)
            
            logger.info("QR code gerado com sucesso")
            return img_byte_arr.getvalue()
            
        except Exception as e:
            logger.error(f"Erro ao gerar QR code: {e}")
            raise
    
    @staticmethod
    async def generate_certificate_pdf(
        badge: Badge,
        organization: Organization,
        verification_url: str
    ) -> bytes:
        """
        Gera certificado PDF para o badge
        """
        try:
            buffer = io.BytesIO()
            
            # Cria canvas PDF
            c = canvas.Canvas(buffer, pagesize=A4)
            width, height = A4
            
            # Cores institucionais
            navy = colors.HexColor("#0D1B2A")
            blue = colors.HexColor("#1B4F72")
            gold = colors.HexColor("#B8860B")
            
            # Background
            c.setFillColor(colors.white)
            c.rect(0, 0, width, height, fill=1)
            
            # Header com borda dourada
            c.setStrokeColor(gold)
            c.setLineWidth(3)
            c.rect(2*cm, height - 6*cm, width - 4*cm, 4*cm, stroke=1, fill=0)
            
            # Título
            c.setFillColor(navy)
            c.setFont("Helvetica-Bold", 28)
            c.drawCentredString(width/2, height - 3.5*cm, "CREDENCIAL DIGITAL")
            
            c.setFillColor(blue)
            c.setFont("Helvetica", 14)
            c.drawCentredString(width/2, height - 4.5*cm, "Autoridade Nacional de Validação Digital")
            
            # Nome da organização
            c.setFillColor(colors.black)
            c.setFont("Helvetica-Bold", 12)
            c.drawCentredString(width/2, height - 5.5*cm, organization.name)
            
            # Linha separadora
            c.setStrokeColor(gold)
            c.setLineWidth(1)
            c.line(3*cm, height - 7*cm, width - 3*cm, height - 7*cm)
            
            # Corpo do certificado
            y_position = height - 9*cm
            
            c.setFillColor(navy)
            c.setFont("Helvetica", 11)
            c.drawString(4*cm, y_position, "Certificamos que")
            
            y_position -= 1.5*cm
            c.setFont("Helvetica-Bold", 16)
            c.drawCentredString(width/2, y_position, badge.holder_name)
            
            y_position -= 1.5*cm
            c.setFont("Helvetica", 11)
            text = c.beginText(4*cm, y_position)
            text.setFont("Helvetica", 11)
            text.textLines(f"""
{badge.description}

Tipo: {badge.badge_type}
Data de Emissão: {badge.issue_date.strftime('%d/%m/%Y')}
            """)
            c.drawText(text)
            
            y_position -= 4*cm
            
            # Validade
            if badge.expiration_date:
                c.setFillColor(colors.red)
                c.setFont("Helvetica-Bold", 10)
                c.drawString(4*cm, y_position, f"Validade: {badge.expiration_date.strftime('%d/%m/%Y')}")
                y_position -= 0.8*cm
            
            # ID do Badge
            c.setFillColor(colors.grey)
            c.setFont("Helvetica", 8)
            c.drawString(4*cm, y_position, f"ID: {badge.id}")
            
            # QR Code placeholder (se necessário, pode adicionar imagem real)
            y_position -= 2*cm
            c.setFillColor(blue)
            c.setFont("Helvetica-Bold", 10)
            c.drawCentredString(width/2, y_position, "Verifique a autenticidade em:")
            
            y_position -= 0.6*cm
            c.setFont("Helvetica", 9)
            c.drawCentredString(width/2, y_position, verification_url)
            
            # Rodapé
            c.setFillColor(colors.grey)
            c.setFont("Helvetica", 7)
            footer_text = f"Documento gerado em {datetime.utcnow().strftime('%d/%m/%Y às %H:%M:%S UTC')}"
            c.drawCentredString(width/2, 2*cm, footer_text)
            
            if badge.blockchain_hash:
                c.drawCentredString(width/2, 1.5*cm, f"Hash Blockchain: {badge.blockchain_hash[:32]}...")
            
            # Finaliza PDF
            c.showPage()
            c.save()
            
            buffer.seek(0)
            logger.info(f"Certificado PDF gerado para badge {badge.id}")
            return buffer.getvalue()
            
        except Exception as e:
            logger.error(f"Erro ao gerar PDF: {e}")
            raise
    
    @staticmethod
    def validate_cpf(cpf: str) -> bool:
        """
        Valida CPF brasileiro (apenas formato, não consulta bases oficiais)
        """
        # Remove caracteres não numéricos
        cpf = ''.join(filter(str.isdigit, cpf))
        
        # Verifica se tem 11 dígitos
        if len(cpf) != 11:
            return False
        
        # Verifica se todos os dígitos são iguais
        if cpf == cpf[0] * 11:
            return False
        
        # Validação dos dígitos verificadores
        def calculate_digit(cpf_slice):
            sum_val = sum((len(cpf_slice) + 1 - i) * int(d) for i, d in enumerate(cpf_slice))
            remainder = sum_val % 11
            return 0 if remainder < 2 else 11 - remainder
        
        first_digit = calculate_digit(cpf[:9])
        if first_digit != int(cpf[9]):
            return False
        
        second_digit = calculate_digit(cpf[:10])
        if second_digit != int(cpf[10]):
            return False
        
        return True
    
    @staticmethod
    def validate_cnpj(cnpj: str) -> bool:
        """
        Valida CNPJ brasileiro (apenas formato)
        """
        cnpj = ''.join(filter(str.isdigit, cnpj))
        
        if len(cnpj) != 14:
            return False
        
        if cnpj == cnpj[0] * 14:
            return False
        
        # Simplificação - validar dígitos seria mais complexo
        return True

# Funções de conveniência
utils = UtilsService()