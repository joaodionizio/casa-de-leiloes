# Changelog

Alterações relevantes do ÁTRIO. Datas em BRT; o produto é demonstrativo e todos os valores são fictícios.

## 2.0.0 — 2026-12-28

Publicado no Render a partir de `3e0762c`, com PostgreSQL no Neon, revisão Alembic 0011.

### Adicionado
- Contratos HTTP OpenAPI versionados, tipos TypeScript gerados e gate de divergência na CI.
- Sessões revogáveis, proteções de identidade, quotas e recuperação de operações financeiras com idempotência.
- Registros financeiros persistentes no navegador e sincronização de sessão entre abas; recuperação explícita sem repetição automática.
- Design system editorial, temas claro/escuro, fontes locais, refinamento da névoa nas obras e estados responsivos.
- Testes de acessibilidade automatizada, concorrência sustentada, auditoria financeira e ensaios de recuperação.
- Observabilidade, auditorias de dependências e imagens e SBOMs.

### Alterado
- Separação de rotas, consultas, controladores e responsabilidades, mantendo as invariantes financeiras.
- Camada visual da vitrine, salas, carteiras, painéis, autenticação e documentos.
- Bases Docker Alpine fixadas por digest; redução da superfície do runtime.
- Banco publicado migrado de infraestrutura Render expirada para Neon; schema atualizado de 0007 para 0011 com preservação dos registros existentes no Neon.
- Backup PostgreSQL independente do provedor, com TLS explícito, checksum e procedimento de restauração.

### Corrigido
- Isolamento fail-closed dos testes PostgreSQL e servidor real-stack.
- Empacotamento do helper TypeScript excluído do contexto Docker.
- Advisories prioritários das dependências, regressões de layout, chaves React e warnings de testes.
- Exportações e código sem consumidores comprovados; limpeza sem remoção de testes.

### Validação e riscos
- Candidata: 3.250 testes únicos aprovados; CI remota da candidata e da main aprovadas.
- Runtime local auditado: zero HIGH/CRITICAL; build: 23 HIGH no npm embarcado. Sem certificação de segurança.
- Backup e restauração local representativa aprovados; publicação preservou as contagens existentes. Sala pública conectada e auditoria HMAC verificada.
- Permanecem riscos de build, cold start, limites de escala, dependências externas e verificações manuais de acessibilidade.

[Notas da versão](docs/atrio-2.0-rc/notas-versao-2.0.0.md) · [Registro da publicação](docs/atrio-2.0-rc/publicacao-2.0.0.md) · [PR #5](https://github.com/joaodionizio/casa-de-leiloes/pull/5).

## Histórico anterior

O projeto original do Desafio Elite Dev e as refatorações posteriores estão registrados em [FECHAMENTO-EPICO-6](docs/FECHAMENTO-EPICO-6.md), [PR #1](https://github.com/joaodionizio/casa-de-leiloes/pull/1) e no histórico Git. Não são atribuídas tags retroativas sem evidência.
