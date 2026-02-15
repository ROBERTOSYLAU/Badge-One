import requests
import json
import logging
from typing import Optional, Dict, Any
from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

class IPFSService:
    """Serviço para armazenamento em IPFS via Pinata"""
    
    def __init__(self):
        self.pinata_jwt = settings.pinata_jwt
        self.pinata_api_key = settings.pinata_api_key
        self.pinata_api_secret = settings.pinata_api_secret
        self.gateway = settings.pinata_gateway
        
        # Verifica se credenciais estão configuradas
        self.configured = bool(self.pinata_jwt or (self.pinata_api_key and self.pinata_api_secret))
        
        if not self.configured:
            logger.warning("Credenciais Pinata não configuradas. IPFS estará desabilitado.")
        
        # Headers para autenticação
        if self.pinata_jwt:
            self.headers = {
                "Authorization": f"Bearer {self.pinata_jwt}"
            }
        else:
            self.headers = {}
    
    def is_configured(self) -> bool:
        """Verifica se o serviço está configurado"""
        return self.configured
    
    async def upload_json(
        self,
        json_data: Dict[str, Any],
        filename: str = "metadata.json"
    ) -> Optional[Dict[str, Any]]:
        """
        Faz upload de JSON para IPFS via Pinata
        """
        if not self.configured:
            logger.warning("IPFS não configurado. Retornando simulação.")
            return {
                "cid": "QmSimulated" + filename[:20],
                "size": len(json.dumps(json_data)),
                "url": f"ipfs://QmSimulated{filename[:20]}",
                "gateway_url": f"https://{self.gateway}/ipfs/QmSimulated{filename[:20]}",
                "status": "simulated",
                "message": "Configure credenciais Pinata para upload real"
            }
        
        try:
            url = "https://api.pinata.cloud/pinning/pinJSONToIPFS"
            
            payload = {
                "pinataContent": json_data,
                "pinataMetadata": {
                    "name": filename
                }
            }
            
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                cid = result.get("IpfsHash")
                
                logger.info(f"JSON enviado para IPFS: {cid}")
                
                return {
                    "cid": cid,
                    "size": result.get("PinSize", 0),
                    "url": f"ipfs://{cid}",
                    "gateway_url": f"https://{self.gateway}/ipfs/{cid}",
                    "status": "pinned"
                }
            else:
                logger.error(f"Erro ao fazer upload para IPFS: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Erro ao enviar para IPFS: {e}")
            return None
    
    async def upload_file(
        self,
        file_path: str,
        filename: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Faz upload de arquivo para IPFS via Pinata
        """
        if not self.configured:
            logger.warning("IPFS não configurado")
            return None
        
        try:
            url = "https://uploads.pinata.cloud/v3/files"
            
            with open(file_path, "rb") as file:
                files = {"file": (filename or "file", file)}
                
                response = requests.post(
                    url,
                    headers=self.headers,
                    files=files,
                    timeout=60
                )
                
                if response.status_code == 200:
                    result = response.json()
                    cid = result.get("data", {}).get("cid")
                    
                    logger.info(f"Arquivo enviado para IPFS: {cid}")
                    
                    return {
                        "cid": cid,
                        "url": f"ipfs://{cid}",
                        "gateway_url": f"https://{self.gateway}/ipfs/{cid}",
                        "status": "pinned"
                    }
                else:
                    logger.error(f"Erro no upload: {response.status_code}")
                    return None
                    
        except Exception as e:
            logger.error(f"Erro ao enviar arquivo para IPFS: {e}")
            return None
    
    def get_gateway_url(self, cid: str) -> str:
        """Retorna URL do gateway para um CID"""
        return f"https://{self.gateway}/ipfs/{cid}"
    
    def get_ipfs_uri(self, cid: str) -> str:
        """Retorna URI IPFS padrão"""
        return f"ipfs://{cid}"

# Singleton instance
_ipfs_service: Optional[IPFSService] = None

def get_ipfs_service() -> IPFSService:
    global _ipfs_service
    if _ipfs_service is None:
        _ipfs_service = IPFSService()
    return _ipfs_service