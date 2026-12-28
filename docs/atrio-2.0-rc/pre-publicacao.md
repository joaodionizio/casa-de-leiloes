# ÁTRIO 2.0 — checklist histórico de pré-publicação

> **Entrega publicada em 28/12/2026.** Este documento registra o plano anterior ao deploy; o [registro de execução](publicacao-2.0.0.md) distingue itens aprovados e pendências. Os checkboxes originais permanecem como roteiro histórico, não como status atual.

## Parecer técnico

A revisão cumulativa está registrada em [auditoria-final.md](auditoria-final.md)
e [relatorio.md](relatorio.md). Os gates locais e a CI da candidata cobrem
backend PostgreSQL, frontend, contratos, Docker, recuperação, Playwright,
pilha real, acessibilidade e regras financeiras. A revisão final repetiu o
fluxo demonstrativo em PostgreSQL descartável, com login das três contas,
carteiras, vitrine e WebSocket. A reexecução do seed local preservou IDs,
e-mails, hashes e papéis existentes. A aplicação publicada não foi acessada.

As capturas locais verificam vitrine e sala em desktop e mobile, nos dois
temas. O efeito de névoa da arte em destaque foi preservado. As capturas usam
dados simulados e não comprovam o comportamento em dispositivos físicos.
Não houve alteração visual nesta revisão.

O ensaio de atualização do npm e os riscos restantes estão em
[seguranca-build.md](seguranca-build.md). Não foram identificadas correções
funcionais adicionais justificadas nesta revisão. A autorização de publicação
e a aceitação formal dos HIGH permanecem com os responsáveis operacionais.

## Antes do merge

- [ ] Confirmar o SHA aprovado da PR #5, ancestralidade de main, ausência de
  conflitos e sucesso de todos os checks obrigatórios no mesmo SHA.
- [ ] Revisar a diferença cumulativa, os SBOMs e os resultados de segurança.
  Confirmar que não há segredos, dumps ou evidências privadas no conteúdo
  publicado. Registrar a aceitação dos 23 HIGH de build e manter os controles
  do executor efêmero, sem credenciais de produção.
- [ ] Confirmar com o responsável que o merge não disparará uma publicação
  automática. Se houver automação, obter autorização operacional e tratar
  sua configuração antes do merge.
- [ ] Aprovar as notas de versão e registrar o artefato exato a publicar.
  A PR #1 permanece aberta conforme o processo de estabilização.
- [ ] Obter autorização explícita de merge. O parecer técnico não autoriza
  merge ou deploy.

## Preparação operacional Neon e Render

- [ ] Confirmar por procedimento autorizado a revisão de origem 0007, espaço,
  limites de conexões e retenção do snapshot. Confirmar RPO e RTO com o
  responsável e registrar os tempos do ensaio representativo.
- [ ] Gerar backup independente com cliente PostgreSQL 18 compatível e
  `BACKUP_DATABASE_URL` direta com `sslmode=require` ou `verify-full`,
  fornecida pelo gerenciador de segredos. Seguir
  [operacao.md](operacao.md) para `scripts/backup-postgres.sh`, checksum,
  armazenamento privado criptografado e retenção. O script lê o banco escolhido.
  Executá-lo no ambiente publicado exige autorização específica.
- [ ] Restaurar o backup autorizado em instância isolada e descartável.
  Validar checksum, revisão, contagens e integridade financeira e HMAC com
  `python -m app.financial_audit --verify-crypto` na cópia local, usando
  `ATRIO_DIAGNOSTIC_DATABASE_URL` em loopback. Preservar a cópia de origem.
- [ ] Ensaiar 0007 → 0008 → 0009 → 0010 → 0011 na cópia isolada. Conferir
  sessões e quotas, operações de depósito, versão canônica de lances,
  identificadores de chaves anuláveis e índices de operações de lance.
  Verificar saldos, reservas, liquidações, assinaturas e acesso às contas
  existentes antes e depois. A criação de índices em 0011 pode bloquear
  escritas. Dimensionar a janela com os dados representativos.
- [ ] Verificar a disponibilidade de `AUDIT_HMAC_SECRET`,
  `PSEUDONYM_SECRET` e dos mapas históricos `AUDIT_HMAC_KEYS` e
  `PSEUDONYM_KEYS`, com os IDs ativos correspondentes. Não registrar valores
  nem alterar chaves. Manter as chaves legadas para verificar registros antigos.
- [ ] Confirmar `APP_ORIGIN` HTTPS exata, TLS do Neon, URL correta no Render,
  cookies seguros e `ENABLE_DEMO_SEED` ausente. Verificar limites e custos de
  conexões do pool com a capacidade contratada.
- [ ] Confirmar a topologia de proxy. A aplicação usa o peer ASGI e ignora
  cabeçalhos encaminhados. Se clientes compartilharem o peer, a quota de
  login de 30 por 5 minutos e a de catálogo de 60 por minuto podem ser
  compartilhadas. Validar carga e política de borda com o operador antes
  da publicação. Não habilitar confiança em cabeçalhos sem revisão.
- [ ] Validar encaminhamento WSS e origem no ambiente autorizado. A sala
  limita conexões e handshakes por origem. Confirmar comportamento com
  reconexão e múltiplas instâncias, pois esses limites são por processo.
  Verificar alertas de erros, latência, conexões e quotas.

## Publicação autorizada e verificação

- [ ] Confirmar autorização específica de deploy e digest do artefato.
  O startup executa `alembic upgrade head` antes de aceitar tráfego.
  Acompanhar os logs sanitizados e confirmar a revisão 0011.
- [ ] Verificar `/health`, leitura autenticada da API e vitrine. O health
  sozinho não comprova conectividade PostgreSQL. Validar login e carteira
  das contas existentes por procedimento autorizado, sem executar seed.
- [ ] Verificar sala ao vivo, WSS, reconexão e atualização de lances.
  Validar fluxos financeiros somente com autorização e procedimento de
  reconciliação. Em timeout, consultar a operação pela chave de
  idempotência antes de qualquer nova tentativa.
- [ ] Monitorar erros, latência, quotas, conexões e auditoria financeira
  durante a janela acordada. Registrar resultado e responsável.

## Recuperação

- [ ] Em incidente, conter escritas com autorização operacional, preservar
  o estado atual e identificar a última operação confirmada.
- [ ] Avaliar reversão apenas da aplicação se a versão anterior for
  compatível com o schema e as chaves atuais. As migrations têm proteções
  contra downgrade com dados novos. Não apagar operações nem reescrever
  assinaturas para forçar reversão.
- [ ] Se houver necessidade de recuperar dados, restaurar backup ou
  snapshot em destino isolado, verificar integridade e reconciliar as
  operações posteriores ao ponto de recuperação. A troca do destino requer
  autorização específica. Preferir correção adiante quando viável.
- [ ] Retomar tráfego após validação do schema, chaves, saldos, sessões,
  vitrine e WebSocket. Registrar perda efetiva de dados e tempo de recuperação.

Os ensaios sintéticos reproduzíveis estão em
`scripts/rehearse-candidate-migrations.sh` e
`scripts/rehearse-recovery-local.sh`. Eles não substituem a restauração de uma
cópia representativa autorizada. Nenhuma ação neste checklist foi executada
em produção durante a revisão.
