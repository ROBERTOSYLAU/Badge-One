import os
import logging
from typing import Optional
from pathlib import Path
from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

class StorageService:
    """Serviço de armazenamento local ou S3"""
    
    def __init__(self):
        self.storage_type = settings.storage_type
        self.storage_path = Path(settings.storage_path)
        
        # Criar diretórios necessários para storage local
        if self.storage_type == "local":
            self._init_local_storage()
        
        # TODO: Implementar S3 quando credentials estiverem disponíveis
        self.s3_configured = bool(
            settings.aws_access_key_id and 
            settings.aws_secret_access_key and 
            settings.aws_s3_bucket
        )
    
    def _init_local_storage(self):
        """Inicializa estrutura de diretórios local"""
        dirs = [
            self.storage_path,
            self.storage_path / "badges",
            self.storage_path / "badges" / "qr_codes",
            self.storage_path / "badges" / "pdfs",
            self.storage_path / "organizations",
            self.storage_path / "temp"
        ]
        
        for dir_path in dirs:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Storage local inicializado em: {self.storage_path}")
    
    def get_qr_code_path(self, badge_id: str) -> Path:
        """Retorna caminho para QR code"""
        return self.storage_path / "badges" / "qr_codes" / f"{badge_id}.png"
    
    def get_pdf_path(self, badge_id: str) -> Path:
        """Retorna caminho para PDF"""
        return self.storage_path / "badges" / "pdfs" / f"{badge_id}.pdf"
    
    def get_org_logo_path(self, org_id: str, filename: str) -> Path:
        """Retorna caminho para logo da organização"""
        return self.storage_path / "organizations" / org_id / filename
    
    def get_public_url(self, file_type: str, badge_id: str) -> str:
        """
        Retorna URL pública para acesso ao arquivo
        Por enquanto retorna caminho local, mas pode ser adaptado para CDN/S3
        """
        if file_type == "qr_code":
            return f"/api/badges/{badge_id}/qr-code"
        elif file_type == "pdf":
            return f"/api/badges/{badge_id}/certificate"
        return ""
    
    async def save_file(self, file_path: Path, content: bytes) -> bool:
        """Salva arquivo no storage"""
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "wb") as f:
                f.write(content)
            logger.info(f"Arquivo salvo: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar arquivo: {e}")
            return False
    
    async def read_file(self, file_path: Path) -> Optional[bytes]:
        """Lê arquivo do storage"""
        try:
            if not file_path.exists():
                logger.warning(f"Arquivo não encontrado: {file_path}")
                return None
            
            with open(file_path, "rb") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Erro ao ler arquivo: {e}")
            return None
    
    async def delete_file(self, file_path: Path) -> bool:
        """Remove arquivo do storage"""
        try:
            if file_path.exists():
                file_path.unlink()
                logger.info(f"Arquivo removido: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Erro ao remover arquivo: {e}")
            return False

# Singleton instance
_storage_service: Optional[StorageService] = None

def get_storage_service() -> StorageService:
    global _storage_service
    if _storage_service is None:
        _storage_service = StorageService()
    return _storage_service