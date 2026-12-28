# ÁTRIO 2.0 — operação e manutenção

Versão 2.0.0 publicada em 28/12/2026. Veja o [registro da publicação](publicacao-2.0.0.md). Os procedimentos abaixo destinam-se a futuras atualizações autorizadas.

## Preparação local

1. Instalar Docker com Compose, Python 3.13 com uv e Node 24. Instalar as dependências com `uv sync --frozen --directory backend`, `npm ci --prefix frontend` e `npm ci --prefix tools/openapi`.
2. Subir o PostgreSQL descartável com `docker compose up -d --wait postgres`. O Compose publica a porta somente em loopback. Usar os bancos locais distintos documentados no README. A suíte recria o esquema do banco de testes.
3. Executar `VERIFY_E2E=1 CI=1 bash verify.sh` com as URLs locais configuradas. Instalar Chromium com `npx --prefix frontend playwright install chromium` se necessário. Executar a pilha real separadamente com as duas URLs locais explícitas e `E2E_REAL_BASE_URL=http://127.0.0.1:8765`.
4. Construir a imagem com `docker build -t atrio:rc9 .`. Para uma atualização de segurança, usar `--no-cache` e repetir a varredura: as instruções `apk upgrade` podem ser reutilizadas pelo cache. Os digests fixam as bases; os repositórios APK continuam recebendo atualizações.
5. Executar `bash scripts/smoke-docker-local.sh atrio:rc9` após subir o Compose. O smoke usa e altera apenas o banco local de testes. Executar `bash scripts/rehearse-recovery-local.sh atrio:rc9` para ensaiar backup, restauração e migrations em uma rede interna e um PostgreSQL descartável.

## Configuração e diagnóstico

- A imagem serve API e SPA na mesma origem. Configurar `DATABASE_URL`, `APP_ORIGIN` HTTPS exata e segredos independentes `JWT_SECRET`, `AUDIT_HMAC_SECRET` e `PSEUDONYM_SECRET` por meio do gerenciador de segredos. Não registrar seus valores. `PORT` é opcional e `SPA_DIST_DIR` vem da imagem. Manter `ENABLE_DEMO_SEED` ausente em publicação.
- As chaves de auditoria e pseudônimos usadas historicamente devem permanecer disponíveis nos mapas de rotação. Consultar [segurança do bloco C](../SEGURANCA-BLOCO-C.md) antes de alterar IDs ativos.
- `/health` comprova que o processo responde. Ele não consulta o banco. Para prontidão operacional, verificar também uma leitura autorizada da API, a revisão Alembic e conectividade PostgreSQL. Falhas no startup de migration impedem o servidor de iniciar.
- Logs incluem rota, status, duração, categorias de erro e métricas com dimensões limitadas. Correlacionar pelo trace ID. Verificar erros do scheduler, conexões do pool e saturação de quotas antes de repetir operações financeiras. Em timeout de lance ou depósito, recuperar a operação pela chave de idempotência; evitar repetir com uma chave nova.
- A origem de quota é o peer ASGI. O servidor ignora cabeçalhos de proxy. Antes de publicar, confirmar TLS, encaminhamento WebSocket, isolamento do backend e efeito da concentração de clientes na quota. Qualquer política de proxies confiáveis exige revisão e teste próprios.

## Infraestrutura publicada e migrations

O Render hospeda a aplicação e o Neon hospeda o PostgreSQL. O banco
`casa_de_leiloes`, na branch `production`, foi confirmado na revisão 0011 após
a publicação. A origem 0007 foi ensaiada em cópia restaurada com PostgreSQL
18.7. Nenhum segredo foi rotacionado. Antes de futuras atualizações, confirmar
snapshot/retenção, revisão efetiva e backup recente.

O startup da imagem executa `alembic upgrade head` antes de aceitar tráfego.
A sequência da candidata é 0008 (sessões e contadores), 0009 (operações de
depósito e versão canônica de lance), 0010 (identificadores opcionais das
chaves históricas) e 0011 (operações de lance e índices). As colunas de chave
são anuláveis e as migrations não reescrevem assinaturas existentes.
Os índices de 0011 são criados de forma convencional e podem bloquear
escritas durante a criação. Avaliar tamanho, duração e janela em uma cópia
isolada representativa antes de publicar.

Para ensaiar a transição com dados sintéticos e PostgreSQL descartável, executar
`bash scripts/rehearse-candidate-migrations.sh <imagem-local>`. O script cria
uma rede interna e um banco próprios, aplica 0007, insere dados sintéticos,
atualiza para 0011 e confere valores anteriores, tabelas e índices. O ensaio de
recuperação usa outro banco descartável e verifica a auditoria criptográfica.
Nenhum dos dois usa a URL do Neon.

## Backup e recuperação

1. Antes de uma publicação autorizada, confirmar a retenção do snapshot Neon e
   obter backup recente conforme a política operacional. Verificar acesso às
   chaves históricas de auditoria e pseudônimos pelo gerenciador de segredos.
2. Para uma exportação independente autorizada, usar clientes PostgreSQL 18
   ou compatíveis com o servidor e a URL **direta** do Neon, com `sslmode=require` ou `sslmode=verify-full`, em
   `BACKUP_DATABASE_URL`, fornecida pelo gerenciador de segredos. Executar
   `bash scripts/backup-postgres.sh` em máquina confiável. O script exige um sslmode explícito seguro e desativa GSS para exigir TLS,
   cria dump custom, manifesto e SHA-256 em `backups/` com permissões restritas.
   A URL é passada ao processo pg_dump e pode ser visível a outros processos
   com acesso ao host. Não usar máquinas compartilhadas. Não registrar a URL
   nem enviar arquivos ao Git. Transferir o backup para armazenamento privado
   criptografado e aplicar a política de retenção.
3. Verificar o SHA-256 e restaurar com `pg_restore --exit-on-error --no-owner
   --no-acl` somente em uma instância isolada e descartável. Confirmar revisão,
   contagens, saldos, reservas, liquidações e integridade HMAC com as chaves
   históricas disponíveis. O comando `python -m app.financial_audit
   --verify-crypto` exige `ATRIO_DIAGNOSTIC_DATABASE_URL` em loopback e deve ser
   executado na cópia local isolada, com os segredos fornecidos de forma segura.
4. A revisão 0011 recusa downgrade com operações de lance persistidas. A 0010
   recusa identificadores de chave não legados e a 0009 protege operações de
   depósito e histórico canônico. Não remover registros nem reescrever
   assinaturas para forçar rollback. Preferir correção adiante.
5. Em incidente, conter escritas mediante autorização operacional, preservar
   o estado atual e restaurar uma cópia isolada. Reconciliar operações após o
   snapshot e obter aprovação explícita para qualquer troca de destino.
   Validar integridade e compatibilidade antes de retomar tráfego. Uma reversão
   da aplicação exige suporte ao schema e às chaves presentes.

O ensaio local `bash scripts/rehearse-recovery-local.sh <imagem-local>`
confere checksum, restauração, contagens, auditoria e o ciclo permitido de
0011. Os dados sintéticos não comprovam a duração nem a recuperabilidade
do banco publicado.

## Roteiro de publicação autorizada

1. Conferir o commit e digest exatos, CI verde, SBOM, riscos residuais aceitos,
   snapshot e ensaio em cópia isolada representativa. Registrar a revisão atual
   e confirmar a janela de manutenção e o plano de recuperação.
2. Conferir no Render a configuração segura de origem, URL do Neon e chaves
   históricas, sem expor seus valores. Confirmar TLS, proxy, quotas e WebSocket.
3. Com autorização específica, publicar o artefato aprovado. O startup aplica
   as migrations. Acompanhar logs sanitizados e confirmar a revisão 0011.
4. Validar SPA, leitura da vitrine, autenticação, carteira e WebSocket.
   Confirmar operações financeiras por procedimento autorizado e monitorar erros,
   latência e conexões. Em falha, interromper a publicação e seguir o plano
   de recuperação. O registro histórico da publicação 2.0.0 está em [publicacao-2.0.0.md](publicacao-2.0.0.md).

## Checklist para publicação futura

- [ ] Revisar o relatório da candidata e aprovar formalmente os HIGH do npm no estágio de build.
- [ ] Repetir auditorias com bases atuais e verificar os digests e SBOM do artefato a publicar.
- [ ] Executar CI remota e verificar permissões do repositório e proteção da branch.
- [ ] Confirmar recursos, rede privada, TLS, origem, segredos e política de retenção com o responsável operacional.
- [ ] Confirmar backup recente, restauração isolada e disponibilidade das chaves históricas.
- [ ] Revisar migrations e plano de recuperação; verificar prontidão do banco e integridade financeira.
- [ ] Após autorização específica de publicação, validar health, leitura da API, SPA e WebSocket no ambiente de destino.

GO exige gates locais aprovados, riscos residuais aceitos e verificação dos itens operacionais aplicáveis. Falha de integridade, migration, restauração, isolamento ou achado novo sem análise implica NO-GO.
