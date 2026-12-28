# ÁTRIO 2.0 — Segurança do Bloco A

## Escopo e referências

As entregas 3.2, 3.3 e 3.4 tratam identidade, acesso e limites HTTP.
A matriz de riscos da [auditoria 3.1](AUDITORIA-FASE-3.1.md) registra a origem
dos achados. Os controles financeiros, a cadeia de lances e o transporte
WebSocket permanecem sob as decisões existentes. As referências são OWASP
ASVS 5.0.0, Top 10 2025 e API Security Top 10 2023, conforme a auditoria 3.1.

## Contas de demonstração

O startup normal executa as migrations e inicia a aplicação sem criar contas.
Para demonstração local, use `ENABLE_DEMO_SEED=1` com
`python -m app.seed` em backend, ou habilite a variável no container local.
O comando exige opt-in e um banco `casa_de_leiloes_dev` ou
`casa_de_leiloes_test` em loopback. Em container, aceita o serviço Compose
`postgres` quando `/.dockerenv` existe. URLs com opções de conexão são recusadas.
O nome de ambiente não habilita o seed. O seed mantém IDs fixos, hashes e
saldos existentes e pode criar um novo lote demo quando necessário.

Para ambientes anteriormente inicializados, faça inventário autorizado antes
de qualquer ação. Os IDs e e-mails esperados estão em
`app/seed.py:SEED_USERS`. Uma consulta somente de leitura pode localizar
candidatos sem expor hashes.

```sql
SELECT id, email, role FROM users
WHERE email IN ('auctioneer@example.com', 'bidder1@example.com', 'bidder2@example.com');
```

Confira também os IDs fixos, vínculos financeiros e lotes associados com o
responsável pelo ambiente. E-mail ou ID isolado não comprova que a conta seja
descartável. Desabilite o opt-in e coordene a troca das credenciais conhecidas
ou a desativação por procedimento administrativo aprovado. O sistema atual
não oferece desativação de conta na API. Preserve o histórico financeiro e
não execute exclusões automáticas. Revogue sessões afetadas por procedimento
administrativo autorizado ou rotacione a chave JWT com impacto em todas as
sessões. Nenhuma dessas ações é executada pelo seed.

## Sessões

No login, após a verificação Argon2id, a API cria um UUID aleatório em
`auth_sessions` com vencimento de oito horas segundo o PostgreSQL. O JWT
HS256 contém `sub`, `role`, `iat`, `exp` e `jti`. O banco guarda o UUID e
os dados de controle, sem o token bruto. A API valida assinatura, algoritmo,
claims, validade, sessão ativa, usuário e papel atual. O cookie mantém
HttpOnly, SameSite=Lax, Path=/ e Secure com prefixo __Host- em HTTPS.
As verificações de origem e JSON continuam protegendo as escritas.

Logout revoga a sessão apresentada e confirma a alteração antes de apagar
o cookie. Outra sessão do mesmo usuário continua válida. Tokens sem `jti`,
sem registro, revogados, expirados ou com papel divergente são recusados.
Tokens anteriores à migration exigem novo login. A revogação persiste entre
reinicializações. Requisições já autorizadas antes do logout podem terminar.
A limpeza remove até 100 sessões expiradas por login, com skip locked.
A indisponibilidade do banco impede a validação de sessões protegidas.

## Autorização por endpoint

Público significa que a projeção retornada é pública. A identidade usada em
operações privadas vem do cookie validado e do banco. IDs enviados pelo
cliente nunca escolhem o dono da carteira ou dos lances privados.

| Método e caminho | Anônimo | BIDDER | AUCTIONEER | Escopo |
| --- | --- | --- | --- | --- |
| GET /health | sim | sim | sim | saúde básica |
| POST /api/auth/register | sim | sim | sim | cadastro dos dois papéis públicos |
| POST /api/auth/login | sim | sim | sim | credenciais apresentadas |
| POST /api/auth/logout | sim | sim | sim | revoga apenas o cookie apresentado |
| GET /api/me | 401 | próprio | próprio | identidade atual |
| GET /api/me/wins | 401 | próprio | 403 | participação e resultados próprios |
| GET /api/catalog/artworks | 401 | 403 | sim | busca externa |
| GET /api/catalog/artworks/{external_id} | 401 | 403 | sim | detalhe externo |
| GET /api/catalog/images/{image_id} | sim | sim | sim | imagem pública validada |
| GET /api/lots | sim | sim | sim | vitrine pública |
| POST /api/lots | 401 | 403 | sim | dono obtido da sessão |
| GET /api/lots/mine | 401 | 403 | próprio | filtro pelo leiloeiro |
| GET /api/lots/{lot_id} | sim | sim | sim | projeção pública |
| GET /api/lots/{lot_id}/bids | sim | sim | sim | pseudônimos públicos |
| GET /api/lots/{lot_id}/bids/mine | 401 | próprio | 403 | filtro pelo licitante |
| POST /api/lots/{lot_id}/bids | 401 | sim | 403 | lance do licitante autenticado |
| POST /api/lots/{lot_id}/cancel | 401 | 403 | dono | outro leiloeiro recebe 403 |
| GET /api/lots/{lot_id}/audit | sim | sim | sim | auditoria pública |
| GET /api/lots/{lot_id}/receipt | sim | sim | sim | comprovante público |
| GET /api/wallet | 401 | próprio | 403 | carteira da sessão |
| POST /api/wallet/deposit | 401 | próprio | 403 | depósito na carteira da sessão |
| WS /ws/lots/{lot_id} | sim | sim | sim | eventos públicos, política de origem existente |

O cadastro público de leiloeiros é uma decisão de produto vigente.
Uma política de aprovação exigiria mudança de produto. Consultas privadas
filtram pelo ID autenticado. Cancelamento verifica a propriedade antes de
inspecionar a integridade do lote. Testes de acesso cruzado e vertical estão
em `test_bid_reads.py`, `test_lot_cancellation.py`,
`test_wallet_routes.py`, `test_roles.py` e `test_access_policy.py`.

## Limites

Contadores de janela fixa são compartilhados entre processos no PostgreSQL.
O incremento usa upsert condicional e o relógio do banco. As reservas são
confirmadas antes do trabalho caro e fora das transações financeiras.
Identificadores são HMAC com separação de domínio usando o segredo JWT.
O limite excedido retorna 429 com `Retry-After` e `Cache-Control: no-store`.
Falha do armazenamento retorna 503. A limpeza oportunista remove até 200
contadores expirados em uma tentativa aleatória de aproximadamente 1%.
Os limites globais restringem a criação de chaves anônimas.

| Operação | Limite |
| --- | --- |
| Login | 600/min global, 30/5 min por origem, 8/5 min por origem e e-mail |
| Cadastro | 200/min global, 10/10 min por origem, 5/10 min por origem e e-mail |
| Catálogo | 600/min global, 60/min por origem |
| Imagens | 1200/min global, 180/min por origem |
| Lance | 120/min por usuário |
| Depósito | 30/min por usuário |
| Criação e cancelamento de lote | 30/min por usuário e operação |

A origem é o peer ASGI. O startup desabilita proxy headers no Uvicorn.
Um proxy reverso fará seus clientes compartilharem a quota de origem até que
uma configuração de proxies confiáveis seja revisada e implantada. Cabeçalhos
`X-Forwarded-For` arbitrários não alteram a chave. Janelas fixas permitem
rajadas nas fronteiras. Limites globais podem afetar usuários legítimos sob
abuso distribuído e as linhas expiradas podem permanecer até a próxima limpeza.
Monitore latência, 429 e crescimento da tabela antes de ajustar valores.

Escritas HTTP sob /api aceitam até 64 KiB, inclusive corpos em chunks.
Respostas JSON da AIC têm teto de 2 MiB e imagens mantêm 5 MiB.
A integração solicita conteúdo sem compressão e recusa codificação inesperada.
O destino, os timeouts e a proibição de redirects permanecem fixos.

## Cadastro e enumeração

Login mantém mensagem genérica e verificação Argon2id de referência quando
a conta não existe. Cadastro duplicado continua retornando 409 com código
específico, conforme contrato público. As quotas reduzem tentativas repetidas.
Eliminar completamente a distinção exigiria um fluxo de confirmação e uma
decisão de produto sobre a resposta ao cadastro.

## Migração e rollback

A migration 0008 adiciona `auth_sessions` e `request_limits` e seus índices.
O upgrade não altera usuários, lotes ou registros financeiros. Faça upgrade
somente no banco local autorizado durante esta entrega. O downgrade para
0007 remove os registros de sessão e contadores criados pela migration.
Para rollback de aplicação, interrompa tráfego, planeje a invalidação de
sessões e rotacione `JWT_SECRET` antes de voltar ao código antigo, que
aceitava tokens copiados até expirar. Preserve os segredos HMAC e de pseudônimo.
Valide o procedimento em banco descartável. Nenhuma migration é executada em
produção nesta entrega.

## Riscos residuais

A proteção não substitui controles de borda contra saturação de conexões.
O bloqueio por origem pode atingir usuários atrás do mesmo NAT. A janela
fixa e o contador global compartilham contenção em cargas altas. O cookie
roubado permanece utilizável até logout ou expiração. O cadastro revela
duplicidade por compatibilidade. Idempotência financeira, cadeia criptográfica,
limites de WebSocket e hardening operacional seguem no escopo das próximas
entregas.
