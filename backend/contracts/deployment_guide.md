# Guia de Deploy do Smart Contract BadgeRegistry

## Pré-requisitos

1. **Carteira Polygon**
   - Instale MetaMask: https://metamask.io/
   - Adicione rede Polygon Amoy Testnet:
     - Network Name: Polygon Amoy Testnet
     - RPC URL: https://rpc-amoy.polygon.technology/
     - Chain ID: 80002
     - Currency Symbol: POL
     - Block Explorer: https://amoy.polygonscan.com/

2. **POL Tokens para Gas**
   - Obtenha POL gratuito no faucet: https://faucet.polygon.technology/
   - Ou: https://www.alchemy.com/faucets/polygon-amoy
   - Necessário: ~0.5 POL para deploy

## Método 1: Deploy via Remix IDE (Recomendado para iniciantes)

### Passo 1: Prepare o Contrato
1. Acesse: https://remix.ethereum.org/
2. Crie novo arquivo: `BadgeRegistry.sol`
3. Cole o código do contrato

### Passo 2: Compile
1. Vá para aba "Solidity Compiler"
2. Selecione versão: `0.8.20` ou superior
3. Clique em "Compile BadgeRegistry.sol"
4. Verifique se não há erros

### Passo 3: Deploy
1. Vá para aba "Deploy & Run Transactions"
2. Em "Environment", selecione "Injected Provider - MetaMask"
3. Conecte sua carteira MetaMask
4. Confirme que está na rede Polygon Amoy
5. Selecione "BadgeRegistry" no dropdown de contratos
6. Clique em "Deploy"
7. Confirme a transação no MetaMask

### Passo 4: Copie o Endereço do Contrato
1. Após deploy bem-sucedido, copie o endereço do contrato
2. Adicione ao arquivo `.env` do backend:
   ```
   CONTRACT_ADDRESS=0x...
   ```

### Passo 5: Verifique o Contrato (Opcional mas Recomendado)
1. Vá para https://amoy.polygonscan.com/
2. Cole o endereço do contrato
3. Clique em "Contract" > "Verify and Publish"
4. Selecione:
   - Compiler Type: Solidity (Single file)
   - Compiler Version: v0.8.20
   - License: MIT
5. Cole o código do contrato
6. Clique em "Verify and Publish"

## Método 2: Deploy via Hardhat (Avançado)

### Instalação
```bash
npm install --save-dev hardhat @nomicfoundation/hardhat-toolbox
npx hardhat init
```

### Configuração (hardhat.config.js)
```javascript
require("@nomicfoundation/hardhat-toolbox");

module.exports = {
  solidity: "0.8.20",
  networks: {
    amoy: {
      url: "https://rpc-amoy.polygon.technology/",
      accounts: [process.env.POLYGON_PRIVATE_KEY]
    },
    polygon: {
      url: "https://polygon-rpc.com/",
      accounts: [process.env.POLYGON_PRIVATE_KEY]
    }
  },
  etherscan: {
    apiKey: process.env.POLYGONSCAN_API_KEY
  }
};
```

### Script de Deploy (scripts/deploy.js)
```javascript
async function main() {
  const BadgeRegistry = await ethers.getContractFactory("BadgeRegistry");
  const badge = await BadgeRegistry.deploy();
  await badge.deployed();
  
  console.log("BadgeRegistry deployado em:", badge.address);
  console.log("\nAdicione ao .env:");
  console.log(`CONTRACT_ADDRESS=${badge.address}`);
}

main()
  .then(() => process.exit(0))
  .catch((error) => {
    console.error(error);
    process.exit(1);
  });
```

### Execute o Deploy
```bash
npx hardhat run scripts/deploy.js --network amoy
```

### Verifique o Contrato
```bash
npx hardhat verify --network amoy ENDERECO_DO_CONTRATO
```

## Configuração no Backend

Após o deploy, configure o backend:

### 1. Variáveis de Ambiente (.env)
```env
# Polygon Blockchain
POLYGON_PRIVATE_KEY=sua_chave_privada_sem_0x
POLYGON_WALLET_ADDRESS=0x...
CONTRACT_ADDRESS=0x...
POLYGON_RPC_URL=https://polygon.drpc.org
POLYGON_RPC_TESTNET_URL=https://polygon-amoy.drpc.org
```

### 2. ABI do Contrato
Após compilação, copie o ABI de `artifacts/contracts/BadgeRegistry.sol/BadgeRegistry.json`
e salve em `/app/backend/contracts/BadgeRegistry.abi.json`

## Gestão da Chave Privada

### ⚠️ SEGURANÇA CRÍTICA

1. **NUNCA** commite a chave privada no Git
2. Use `.env` para desenvolvimento local
3. Para produção, use serviços de gerenciamento de secrets:
   - AWS Secrets Manager
   - Google Cloud Secret Manager
   - HashiCorp Vault
   - Azure Key Vault

### Boas Práticas

1. **Carteira Dedicada**: Use uma carteira exclusiva para o sistema
2. **Multi-sig**: Para produção, considere usar carteira multi-assinatura
3. **Monitoramento**: Configure alertas para saldo baixo de POL
4. **Backup**: Guarde backup da seed phrase em local seguro físico
5. **Rotação**: Planeje rotação periódica de carteiras

## Custos Estimados

### Polygon Amoy (Testnet)
- Deploy: ~0.02 POL (GRÁTIS via faucet)
- Registro de badge: ~0.001 POL por transação

### Polygon Mainnet
- Deploy: ~0.05-0.1 POL (~$0.05-0.10 USD)
- Registro de badge: ~0.002-0.005 POL por transação

## Autorização de Organizações

Após deploy, você precisa autorizar organizações para emitirem badges:

```javascript
// Via Remix ou script
const contract = await ethers.getContractAt("BadgeRegistry", contractAddress);
await contract.authorizeOrganization("0xENDERECO_DA_ORGANIZACAO");
```

## Troubleshooting

### Erro: "Insufficient funds"
- Solução: Adicione mais POL à sua carteira via faucet

### Erro: "Nonce too high"
- Solução: Reset da conta no MetaMask (Settings > Advanced > Reset Account)

### Erro: "Gas estimation failed"
- Solução: Aumente o gas limit manualmente

### Contrato não verifica
- Solução: Certifique-se de usar exatamente o mesmo código e versão do compilador

## Próximos Passos

1. Deploy do contrato
2. Autorize sua primeira organização
3. Teste registro de badge via API
4. Verifique transação no block explorer
5. Para produção: repita processo na mainnet

## Suporte

- Documentação Polygon: https://docs.polygon.technology/
- Polygon Discord: https://discord.gg/polygon
- Remix Documentation: https://remix-ide.readthedocs.io/
