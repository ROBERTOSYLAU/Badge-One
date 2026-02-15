# Badge One - Configuração de SendGrid

Este documento explica como configurar o sistema de notificações por email usando SendGrid.

## 1. Criar Conta SendGrid

1. Acesse: https://sendgrid.com/
2. Crie uma conta gratuita (100 emails/dia grátis)
3. Confirme seu email

## 2. Gerar API Key

1. No dashboard SendGrid, vá em **Settings > API Keys**
2. Clique em **Create API Key**
3. Nome: `Badge One Production`
4. Permissões: Selecione **Full Access** (ou mínimo: **Mail Send**)
5. Clique em **Create & View**
6. **COPIE A API KEY IMEDIATAMENTE** (não será exibida novamente)

## 3. Verificar Sender Email

Para enviar emails em produção, você precisa verificar o domínio ou email remetente:

### Opção A: Verificação de Email Único (Mais Rápido)
1. Vá em **Settings > Sender Authentication > Single Sender Verification**
2. Adicione o email: `noreply@seudominio.com.br`
3. Preencha as informações da organização
4. Confirme o email recebido

### Opção B: Verificação de Domínio Completo (Recomendado para Produção)
1. Vá em **Settings > Sender Authentication > Domain Authentication**
2. Adicione seu domínio: `badgeone.com.br`
3. Siga as instruções para adicionar registros DNS:
   - CNAME records para autenticação
   - SPF, DKIM e DMARC para deliverability
4. Aguarde propagação DNS (até 48h)

## 4. Configurar no Backend

Adicione as variáveis no arquivo `/app/backend/.env`:

```env
SENDGRID_API_KEY=SG.xxxxxxxxxxxxxxxxxxxxx
SENDER_EMAIL=noreply@badgeone.com.br
```

## 5. Testar Integração

Execute o backend e teste criando um badge com email:

```bash
# Reinicia backend para carregar novas variáveis
sudo supervisorctl restart backend

# Testa emissão de badge via API
curl -X POST "https://credencial-nacional.preview.emergentagent.com/api/badges/" \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "holder_name": "João Silva",
    "holder_email": "joao@example.com",
    "holder_document": "12345678900",
    "description": "Certificado de Conclusão",
    "badge_type": "Certificado",
    "metadata": {}
  }'
```

O usuário deve receber um email confirmando a emissão do badge.

## 6. Configurar Alertas de Expiração (Opcional)

Para enviar emails automáticos sobre badges expirando, configure um cron job:

```bash
# Editar crontab
crontab -e

# Adicionar linha (executa diariamente às 9h):
0 9 * * * cd /app/backend && /root/.venv/bin/python check_expiring_badges.py >> /var/log/badge_expiry_check.log 2>&1
```

Este script verifica badges que expiram em 7, 3 e 1 dia(s) e envia alertas automáticos.

## 7. Monitorar Envios

No dashboard SendGrid:
- **Activity Feed**: Ver emails enviados em tempo real
- **Stats**: Métricas de entrega, aberturas, cliques
- **Suppressions**: Emails bloqueados, bounces, spam reports

## 8. Templates de Email Disponíveis

O sistema inclui 3 tipos de emails institucionais em PT-BR:

### ✅ Badge Emitido
- Enviado automaticamente quando um badge é criado
- Inclui: tipo, organização, ID, validade
- CTA: "Verificar Credencial"

### ⚠️ Badge Expirando
- Enviado 7, 3 e 1 dia antes da expiração
- Inclui: dias restantes, data de expiração
- CTA: "Ver Credencial"

### 🚫 Badge Revogado
- Enviado quando um badge é revogado
- Inclui: motivo da revogação, organização
- Sem CTA (badge inválido)

## 9. Design dos Emails

Todos os emails seguem o design institucional Badge One:
- **Header**: Gradient navy (#0A1128 → #0D1B2A)
- **Destaque**: Dourado (#B8860B)
- **Tipografia**: IBM Plex Sans
- **Layout**: Responsivo, mobile-friendly
- **Rodapé**: Informações institucionais

## 10. Boas Práticas

### Produção
- ✅ Use verificação de domínio completo
- ✅ Configure SPF, DKIM e DMARC
- ✅ Monitore taxa de bounces (< 5%)
- ✅ Mantenha lista de suppressions limpa
- ✅ Use IP dedicado se enviar > 10k emails/mês

### Desenvolvimento
- ✅ Use sender verification simples
- ✅ Teste com emails reais do seu domínio
- ✅ Monitore Activity Feed para debugar
- ✅ Configure webhooks para tracking de eventos

### Segurança
- ✅ Nunca commite API keys no Git
- ✅ Rotacione keys periodicamente
- ✅ Use environment variables
- ✅ Restrinja permissões da API key ao mínimo necessário

## 11. Custos SendGrid

### Free Tier
- 100 emails/dia gratuitos
- Suficiente para: ~3.000 emails/mês
- Ideal para: MVP, testes, baixo volume

### Essentials ($19.95/mês)
- 50.000 emails/mês
- Remover branding SendGrid
- 1 IP dedicado
- Suporte por email

### Pro ($89.95/mês)
- 100.000 emails/mês
- Advanced analytics
- Multiple users
- Suporte prioritário

Para Badge One, recomendo:
- **Desenvolvimento**: Free tier
- **Produção (< 100 orgs)**: Essentials
- **Produção (> 100 orgs)**: Pro

## 12. Troubleshooting

### Email não chega
1. Verifique spam/lixo eletrônico
2. Confirme sender email verificado
3. Veja Activity Feed no SendGrid
4. Cheque logs do backend: `/var/log/supervisor/backend.err.log`

### Erro "Unauthorized sender"
- Sender email não está verificado
- Solução: Complete sender verification

### Erro "API key invalid"
- API key incorreta ou expirada
- Solução: Gere nova key e atualize .env

### Taxa de bounce alta
- Lista de emails desatualizada
- Solução: Limpe bounces, valide emails antes de enviar

## 13. Webhooks (Avançado)

Para rastrear eventos de email (aberturas, cliques, bounces):

```python
# Adicionar rota webhook em routes/
@router.post("/webhook/sendgrid")
async def sendgrid_webhook(request: Request):
    events = await request.json()
    for event in events:
        # Processar evento (opened, clicked, bounced, etc)
        logger.info(f"SendGrid event: {event['event']} - {event['email']}")
    return {"status": "ok"}
```

Configure webhook URL no SendGrid:
- Settings > Mail Settings > Event Webhooks
- URL: `https://seudominio.com/api/webhook/sendgrid`
- Eventos: delivered, opened, clicked, bounced

## Suporte

- Documentação: https://docs.sendgrid.com/
- Support: https://support.sendgrid.com/
- Status: https://status.sendgrid.com/
