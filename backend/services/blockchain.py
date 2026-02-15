from web3 import Web3
from eth_account import Account
from typing import Optional, Dict, Any
import logging
from config import get_settings
import os

logger = logging.getLogger(__name__)
settings = get_settings()

class BlockchainService:
    """Serviço para interação com blockchain Polygon"""
    
    def __init__(self, testnet: bool = True):
        self.testnet = testnet
        rpc_url = settings.polygon_rpc_testnet_url if testnet else settings.polygon_rpc_url
        
        try:
            self.w3 = Web3(Web3.HTTPProvider(rpc_url))
            
            if not self.w3.is_connected():
                logger.warning(f"Não foi possível conectar ao Polygon RPC: {rpc_url}")
                self.connected = False
            else:
                logger.info(f"Conectado ao Polygon {'testnet' if testnet else 'mainnet'}")
                self.connected = True
            
            # Carrega conta se as credenciais estiverem disponíveis
            if settings.polygon_private_key:
                try:
                    # Remove 0x prefix if present
                    private_key = settings.polygon_private_key
                    if private_key.startswith('0x'):
                        private_key = private_key[2:]
                    
                    self.account = Account.from_key(private_key)
                    self.wallet_address = self.account.address
                    logger.info(f"Carteira carregada: {self.wallet_address}")
                except Exception as e:
                    logger.error(f"Erro ao carregar carteira: {e}")
                    self.account = None
                    self.wallet_address = None
            else:
                self.account = None
                self.wallet_address = None
                logger.warning("Chave privada do Polygon não configurada")
                
        except Exception as e:
            logger.error(f"Erro ao inicializar blockchain service: {e}")
            self.connected = False
            self.account = None
            self.wallet_address = None
    
    def is_ready(self) -> bool:
        """Verifica se o serviço está pronto para uso"""
        return self.connected and self.account is not None
    
    def create_badge_hash(self, badge_data: str) -> str:
        """Cria hash Keccak-256 dos dados do badge"""
        if not self.connected:
            logger.warning("Blockchain não conectado, gerando hash local")
            import hashlib
            return hashlib.sha256(badge_data.encode()).hexdigest()
        
        badge_hash = self.w3.keccak(text=badge_data)
        return badge_hash.hex()
    
    async def register_badge_on_chain(
        self,
        badge_hash: str,
        badge_name: str,
        metadata_url: str
    ) -> Optional[Dict[str, Any]]:
        """
        Registra badge no smart contract (quando disponível)
        Por enquanto retorna simulação
        """
        if not self.is_ready():
            logger.warning("Blockchain service não está pronto. Retornando hash simulado.")
            return {
                "tx_hash": f"0x{badge_hash[:64]}",
                "status": "simulated",
                "block_number": 0,
                "gas_used": 0,
                "message": "Simulação - Configure carteira Polygon para registro real"
            }
        
        # TODO: Implementar registro real no smart contract quando deployado
        # contract = self.load_contract(settings.contract_address, contract_abi)
        # tx = await self._send_transaction(...)
        
        logger.info(f"Badge hash criado: {badge_hash}")
        return {
            "tx_hash": f"0x{badge_hash[:64]}",
            "status": "pending_contract",
            "block_number": 0,
            "gas_used": 0,
            "message": "Smart contract ainda não deployado. Hash gerado com sucesso."
        }
    
    async def verify_badge_on_chain(self, badge_hash: str) -> bool:
        """
        Verifica se badge existe no blockchain
        Por enquanto verifica apenas formato
        """
        if not badge_hash:
            return False
        
        # Verifica formato básico do hash
        if badge_hash.startswith('0x') and len(badge_hash) >= 64:
            return True
        
        return len(badge_hash) >= 64
    
    def get_balance(self, address: Optional[str] = None) -> Dict[str, Any]:
        """Obtém saldo POL de um endereço"""
        if not self.connected:
            return {"balance_wei": 0, "balance_matic": 0.0, "error": "Não conectado"}
        
        target_address = address or self.wallet_address
        if not target_address:
            return {"balance_wei": 0, "balance_matic": 0.0, "error": "Endereço não fornecido"}
        
        try:
            balance_wei = self.w3.eth.get_balance(target_address)
            balance_matic = self.w3.from_wei(balance_wei, 'ether')
            
            return {
                "address": target_address,
                "balance_wei": balance_wei,
                "balance_matic": float(balance_matic),
                "network": "testnet" if self.testnet else "mainnet"
            }
        except Exception as e:
            logger.error(f"Erro ao obter saldo: {e}")
            return {"balance_wei": 0, "balance_matic": 0.0, "error": str(e)}
    
    def get_explorer_url(self, tx_hash: str) -> str:
        """Retorna URL do block explorer"""
        if self.testnet:
            return f"https://amoy.polygonscan.com/tx/{tx_hash}"
        return f"https://polygonscan.com/tx/{tx_hash}"

# Singleton instance
_blockchain_service: Optional[BlockchainService] = None

def get_blockchain_service() -> BlockchainService:
    global _blockchain_service
    if _blockchain_service is None:
        _blockchain_service = BlockchainService(
            testnet=settings.environment == "development"
        )
    return _blockchain_service