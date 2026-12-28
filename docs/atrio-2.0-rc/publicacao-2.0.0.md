# ÁTRIO 2.0.0 — registro de publicação

**28/12/2026 — GO para o escopo demonstrativo publicado.** Este registro complementa os relatórios históricos de pré-publicação. Não constitui certificação de segurança, acessibilidade ou capacidade comercial.

## Identidade e procedência

| Item | Evidência |
| --- | --- |
| Candidata | `c1dc3971137dd4b4716760f1908d86d8bea9b65a` |
| Merge | `3e0762cc28e4e91cb444643b0c40019ee689f6e0` |
| PR | [#5 integrada](https://github.com/joaodionizio/casa-de-leiloes/pull/5); [#1 integrada por ancestralidade](https://github.com/joaodionizio/casa-de-leiloes/pull/1) |
| CI da candidata | [52217383903 — SUCCESS](https://github.com/joaodionizio/casa-de-leiloes/actions/runs/52217383903) |
| CI da main | [52221586616 — SUCCESS](https://github.com/joaodionizio/casa-de-leiloes/actions/runs/52221586616) |
| Render | Deploy `dep-dcou0dec6qcc739f8nc0`, live em 28/12/2026 às 01:07:34 BRT |
| Site | [ÁTRIO](https://casa-de-leiloes-i1xr.onrender.com/) |
| Banco | Neon, `casa_de_leiloes`, branch `production`, revisão 0011 |

A árvore do merge é idêntica à da candidata validada. O deploy automático permanece desabilitado. Atualizações somente documentais posteriores não alteram o artefato em execução.

## Baseline de qualidade

A candidata reportou 2.593 testes backend, 242 frontend Node, 408 Playwright convencional e sete real-stack separados: **3.250 testes únicos aprovados**. A CI da main passou. Inclui lint, formatação, tipos, contratos, build, smoke Docker, auditorias e recuperação isolada. Consulte a [auditoria de código](auditoria-final.md), [relatório da Fase 9](relatorio.md), [segurança do build](seguranca-build.md) e os SBOMs versionados. Os resultados da candidata não são testes mutantes executados na produção.

## Banco e recuperação

O banco antigo do Render já não estava disponível; o objetivo foi estabelecer persistência independente da aplicação no Neon, sem promessa de recuperar os registros anteriores ao novo ambiente. O backup independente autorizado do Neon, descrito no relatório operacional do Codex, foi criado em formato custom (26.379 bytes), com SHA-256 verificado, permissões de diretório 0700 e arquivo 0600, fora do Git. A cópia não recebeu criptografia adicional e deve ser mantida em armazenamento privado criptografado. O backup foi restaurado em PostgreSQL 18.7 isolado, após incompatibilidade de metadados com 18.6, e as migrations reais Alembic 0007–0011 passaram, preservando valores das colunas preexistentes e integridade estrutural. A auditoria financeira e HMAC na cópia não acusou divergências. Esses ensaios precederam o deploy.

Após o deploy, consultas somente leitura confirmaram:

| Tabela | Antes | Depois |
| --- | ---: | ---: |
| users | 3 | 3 |
| wallets | 3 | 3 |
| lots | 1 | 1 |
| bids | 0 | 0 |
| lot_settlements | 0 | 0 |
| receipts | 0 | 0 |

Revisão Alembic final: **0011**. O seed permaneceu desativado; não houve rotação de segredos nem operação financeira de teste em produção. A auditoria pública do lote existente retornou integridade verificada antes e depois do deploy. Não se compararam valores efetivos das chaves de produção com os locais; não havia lances anteriores para recomputar pseudônimos. Não houve teste de locks sob tráfego concorrente real.

## Verificação após publicação

- [x] PRs integradas e CI da main aprovada.
- [x] Backup independente reportado, checksum, restauração e ensaio real das migrations.
- [x] Deploy live; logs de startup, health HTTP 200, API de lotes HTTP 200 e scheduler sem falhas no recorte observado.
- [x] Revisão 0011 e contagens dos registros preservadas no Neon.
- [x] Vitrine renderizada, detalhe do lote e sala conectada com atualizações ao vivo; controle de tema claro/escuro operante.
- [x] Auditoria pública com resultado de integridade verificada.
- [ ] Validação manual abrangente de leitores de tela, dispositivos reais e carga representativa.
- [ ] Fluxos autenticados e financeiros de produção, sob procedimento específico; não foram exercitados nesta publicação.
- [ ] Avaliação de quotas, retenção, RPO/RTO, proteção da branch e armazenamento criptografado permanente do backup.
- [ ] Acompanhamento dos 23 HIGH do estágio de build; não houve novo scan da imagem efetivamente publicada nesta verificação.

A imagem runtime local auditada da candidata reportou zero HIGH/CRITICAL. O risco de build persiste; não se registra aceite formal separado de cada achado. TLS, proxy, reconexão e limites de produção não receberam testes exaustivos. A autorização de deploy não equivale a certificação nem comprova ausência de vulnerabilidades.

## Encerramento das questões anteriores

- [#2 — OpenAPI](https://github.com/joaodionizio/casa-de-leiloes/issues/2): implementado com gerador isolado e lockfile, artefatos versionados, clientes tipados, validadores de runtime e verificação de drift na CI.
- [#3 — Visual e acessibilidade](https://github.com/joaodionizio/casa-de-leiloes/issues/3): auditoria, redesign, refinamento e testes automatizados entregues, com limites de acessibilidade manual registrados. [Auditoria visual](../AUDITORIA-VISUAL-FASE-6.1.md) e [refinamento](../FECHAMENTO-FASE-6.4.md).
- [#4 — Banco Render](https://github.com/joaodionizio/casa-de-leiloes/issues/4): plano original de preservar o banco Render antes do vencimento ficou superado pela migração ao Neon; não atribuir recuperação do banco expirado. O backup do Neon, restauração e upgrade representativo são a evidência operacional disponível.

Para próximas versões, use o [roteiro operacional](operacao.md). As evidências históricas não devem ser reescritas para aparentar que verificações não executadas foram concluídas.
