# ÁTRIO 2.0 — operação da candidata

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

## Backup e recuperação

O ensaio local usa `pg_dump -Fc`, SHA-256 e `pg_restore --exit-on-error` em banco isolado. Confere revisão e contagens de usuários, lotes e carteiras e exercita downgrade/upgrade de 0011. Não representa um ensaio com dados de produção. Para uma recuperação operacional futura, exigir backup protegido, verificação de checksum, restauração isolada, conferência de integridade financeira e disponibilidade das chaves históricas.

A revisão 0011 recusa downgrade quando há operações de lance persistidas. A 0010 recusa identificadores de chave não legados. Não remover registros nem reescrever assinaturas para forçar rollback. Preferir correção adiante; se for necessária recuperação, usar backup consistente em ambiente isolado e planejar reconciliação de operações posteriores ao snapshot. Uma reversão de aplicação precisa compreender o esquema e as chaves presentes.

## Checklist para publicação futura

- [ ] Revisar o relatório da candidata e aprovar formalmente os HIGH do npm no estágio de build.
- [ ] Repetir auditorias com bases atuais e verificar os digests e SBOM do artefato a publicar.
- [ ] Executar CI remota e verificar permissões do repositório e proteção da branch.
- [ ] Confirmar recursos, rede privada, TLS, origem, segredos e política de retenção com o responsável operacional.
- [ ] Confirmar backup recente, restauração isolada e disponibilidade das chaves históricas.
- [ ] Revisar migrations e plano de recuperação; verificar prontidão do banco e integridade financeira.
- [ ] Após autorização específica de publicação, validar health, leitura da API, SPA e WebSocket no ambiente de destino.

GO exige gates locais aprovados, riscos residuais aceitos e verificação dos itens operacionais aplicáveis. Falha de integridade, migration, restauração, isolamento ou achado novo sem análise implica NO-GO.
