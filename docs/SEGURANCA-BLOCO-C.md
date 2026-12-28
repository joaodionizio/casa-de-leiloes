# ÁTRIO 2.0 — Segurança do Bloco C

As entregas 3.7 e 3.8 complementam as políticas dos [blocos A](SEGURANCA-BLOCO-A.md) e [B](SEGURANCA-BLOCO-B.md). A configuração hospedada, os proxies e as imagens de infraestrutura continuam sujeitos à revisão da Fase 9. As referências da auditoria são OWASP ASVS 5.0.0, OWASP Top 10 2025 e OWASP API Security Top 10 2023, conforme a [auditoria 3.1](AUDITORIA-FASE-3.1.md).

Referências oficiais consultadas para a revisão final são [ASVS 5.0.0](https://asvs.owasp.org/downloads/), [Top 10 2025](https://top10.owasp.org/2025/0x00_2025-Introduction/) e [API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/). A revisão é orientada por risco e não constitui certificação integral ASVS.

## Navegador e fronteiras

O middleware HTTP aplica CSP com `default-src 'none'`, scripts, estilos, fontes e imagens de mesma origem, bloqueio de objetos e de framing, e conexão à origem WebSocket derivada de `APP_ORIGIN`. A SPA usa fontes do sistema e imagens do catálogo através do proxy de mesma origem. Links externos de navegação continuam permitidos. A página Swagger em `/api/docs` tem política separada para os recursos do jsDelivr e o ícone do FastAPI. O script de inicialização inline é autorizado pelo hash SHA-256 do conteúdo gerado pela versão instalada. A política especial não se aplica à SPA. A disponibilidade e a confiança no CDN da documentação devem ser avaliadas antes da publicação.

A política inclui `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` e bloqueio de câmera, microfone e geolocalização. Respostas da API usam `Cache-Control: no-store`, com exceção das imagens públicas bem-sucedidas do catálogo, que conservam sua política de cache. O servidor não anuncia seu cabeçalho Server. HSTS é emitido para `APP_ORIGIN` HTTPS com `max-age=31536000`, sem `includeSubDomains` ou preload. HTTP é aceito apenas nas origens locais permitidas pela configuração.

O cookie de sessão é HttpOnly, SameSite=Lax, Path=/ e expira em até oito horas. Em HTTPS usa Secure e o prefixo `__Host-`, sem Domain. No HTTP local usa o nome sem prefixo e sem Secure. Logout revoga a sessão persistida e remove o cookie correspondente. Não há cookie CSRF separado. Escritas HTTP da API exigem JSON e Origin exato, ou Referer da mesma origem quando Origin está ausente. Cabeçalhos duplicados ou origens malformadas são recusados. O servidor não habilita CORS permissivo. Clientes não navegador ainda precisam autenticação e autorização nas rotas privadas. WebSockets públicos validam Origin quando presente, com os limites do Bloco B.

O peer ASGI é a origem das quotas. O Uvicorn inicia com `--no-proxy-headers` e a aplicação compara a origem com a configuração, sem confiar em Host ou cabeçalhos encaminhados. Atrás de proxy, a Fase 9 deve terminar TLS, configurar a origem pública HTTPS, impedir acesso direto ao backend e validar o encaminhamento de WebSocket. A concentração de clientes no IP do proxy afeta as quotas. Se for necessária identificação individual, definir e testar uma cadeia explícita de proxies confiáveis e remoção dos cabeçalhos recebidos do cliente. A configuração hospedada não foi exercitada nesta entrega.

## Segredos e domínios

| Configuração | Uso e efeito da troca |
| --- | --- |
| `JWT_SECRET` | Assinatura HS256 de sessões e HMAC das chaves de quota com domínio `atrio-rate-v1`. A troca invalida tokens existentes e inicia novos buckets de quota. Coordenar todas as instâncias. |
| `AUDIT_HMAC_SECRET` | Chave histórica `legacy` para âncoras HMAC e compromissos de identidade v2 com domínio `atrio.bid.identity.v2`. A substituição direta quebra verificações históricas. |
| `AUDIT_HMAC_KEYS` e `AUDIT_ACTIVE_KEY_ID` | Mapa JSON de IDs para chaves adicionais e ID ativo, por padrão `legacy`. Novos lances e âncoras persistem o ID. O ID não é material secreto. |
| `PSEUDONYM_SECRET` | Chave histórica dos aliases HMAC por lote e usuário. Preservar enquanto houver aliases históricos necessários. |
| `PSEUDONYM_KEYS` e `PSEUDONYM_ACTIVE_KEY_ID` | Mapa JSON e ID ativo para novos aliases. Participantes existentes conservam o alias anterior no lote, e a leitura privada procura aliases de todas as chaves retidas. |
| `DATABASE_URL` | Credencial do PostgreSQL. A troca exige coordenação com o banco e recriação dos pools de conexão. O servidor não a imprime. |

As chaves adicionais são validadas no startup, têm ao menos 32 bytes UTF-8 e IDs de 1 a 32 caracteres ASCII no formato `[a-z][a-z0-9_-]*`. Cada finalidade aceita até sete chaves adicionais. IDs duplicados, IDs ativos desconhecidos, valores inválidos e reutilização de material entre segredos criptográficos são recusados. A configuração original permanece obrigatória para a chave `legacy`. Use valores aleatórios independentes e não os registre em arquivos versionados. O ID ativo é uma configuração operacional, sem alteração dos bytes canônicos. A separação entre compromisso de identidade e âncora usa os formatos existentes e chaves de auditoria compartilhadas.

## Rotação e recuperação

1. Inventariar versões, instâncias, backups e consumidores. Garantir recuperação protegida do material histórico e testar restauração isolada com chaves sintéticas. Não incluir valores em logs, tickets ou documentação.
2. Adicionar a nova chave com um ID nunca utilizado ao mapa de todas as instâncias, mantendo o ID ativo anterior. Validar inicialização e leitura de lotes e comprovantes antigos em ambiente autorizado.
3. Alterar o ID ativo de forma coordenada. Novas assinaturas usam a nova chave. Lotes ativos são autenticados com os IDs anteriores antes de receber a próxima assinatura. Lances antigos conservam seus IDs e bytes. Uma âncora de lote já liquidado continua usando a chave registrada no lote.
4. Verificar histórico misto, comprovantes, aliases e liquidação. Para rollback de configuração, reativar a chave anterior e manter todas as chaves já usadas. Uma instância sem a chave requerida falha na verificação e bloqueia a operação afetada.
5. Reter as chaves de auditoria e pseudônimos enquanto registros, backups ou lotes dependerem delas. Armazenar cópias protegidas com acesso restrito e processo de recuperação testado. Em perda ou suspeita de comprometimento, isolar a operação afetada, preservar evidências e executar resposta a incidente autorizada. A recuperação não pode recriar uma chave perdida. Não re-assinar históricos para contornar a perda.

Para JWT, planejar nova autenticação e a mudança simultânea entre réplicas. Para credenciais de banco, validar a nova conexão e drenar pools antigos sob procedimento operacional autorizado. Nenhuma rotação de segredo real foi executada.

## Migration 0010 e rollback

A migration aditiva acrescenta `bids.audit_key_id` e `lots.anchor_key_id`, com validação de formato. Valores nulos de registros anteriores designam `legacy`. Nenhum hash, compromisso, comprovante ou valor financeiro é reescrito. O downgrade a 0009 recusa dados que referenciem IDs não legados. Quando só há IDs legados, remove apenas a metainformação. Após uso de novas chaves, manter o esquema e reverter a aplicação somente para versão que compreenda os IDs. Fazer backup consistente e testar restauração em banco descartável antes de operações futuras.

## Logs e operação

A camada HTTP registra método permitido, template de rota, status e duração. Falhas inesperadas retornam erro genérico e registram a classe da exceção. O startup separa migração e seed e evita imprimir detalhes de exceções. O SQLAlchemy oculta parâmetros e o servidor desabilita access logs de URL. O filtro de logging remove detalhes de exceções e argumentos de eventos WebSocket do Uvicorn. Os logs preservam categorias operacionais, IDs públicos de lote e contadores quando necessários. Não registrar corpos, cookies, tokens, senhas, credenciais ou valores privados. A retenção, o acesso aos logs, a redação no proxy e a observabilidade abrangente permanecem tarefas operacionais das fases seguintes.

## Cadeia de fornecimento

O workflow de qualidade fixa ações por SHA, usa permissão de leitura de conteúdo e desabilita a persistência de credenciais do checkout. Instalações congeladas e o gerador OpenAPI isolado permanecem no gate. A comparação Trivy detecta desvios da baseline para os estágios de build e runtime. Vulnerabilidades já presentes nas imagens continuam registradas na baseline e exigem avaliação na Fase 9. A execução remota da CI e a configuração efetiva de permissões do repositório precisam de validação antes da publicação.
