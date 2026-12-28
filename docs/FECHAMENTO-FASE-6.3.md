# ÁTRIO 2.0 — Fechamento local da Fase 6.3

## Resultado

Redesign implementado e gate local aprovado. A integração Figma atingiu o limite de leitura do plano. A composição foi desenvolvida a partir dos protótipos locais em `ux-designs/casa-de-leiloes`, da arquitetura frontend e da auditoria da Fase 6.1, com as diretrizes visuais fornecidas para a Fase 6.3. A equivalência visual exata com os nós do Figma permanece sem verificação.

## Entregas

- Tokens de cor, espaçamento e tipografia, temas claro e escuro, fontes Playfair Display e DM Sans servidas localmente com licenças OFL.
- Símbolo original preservado, cabeçalho, navegação por papel, rodapé, foco visível e atalho para o conteúdo.
- Vitrine editorial com destaque, transição suave nas bordas da imagem, busca e filtros responsivos.
- Sala com estado de conexão junto ao painel, ações de recuperação com alvos ampliados, histórico sob a galeria no desktop e controles antes da galeria no celular.
- Carteira com aviso e ações de recuperação de depósito agrupados. A tentativa mantém a chave existente e exige ação explícita.
- Hierarquia tipográfica e componentes compartilhados aplicados a Meus arremates, Meus lotes, criação, login, cadastro, comprovante, auditoria e erros.
- Link de comprovante do vencedor sem duplicação na sala. Nomes acessíveis dos cartões incluem seu texto visível.

## Validação da revisão final

| Verificação | Resultado |
| --- | --- |
| Ruff, ESLint, TypeScript e build Vite | Aprovados |
| Pytest com PostgreSQL local | 2.564 aprovados, um aviso de depreciação do TestClient |
| Node test | 242 aprovados |
| Playwright convencional | 395 aprovados, sete real-stack ignorados no gate |
| Real-stack separado | Sete aprovados, sem skips |
| Docker build e smoke local | Aprovados, incluindo health, API, SPA, migrations e seed no banco de teste |
| Axe | 13 testes aprovados, com verificações em temas claro e escuro, vitrine, sala, conta, gestão e suporte |
| Responsividade | Testes de layout e toque em 320, 375, 768 e 1440 px, conforme o cenário |

Total sem duplicação de execuções do gate e real-stack **3.208 testes**, 13 acima da baseline de 3.195. O axe usa as etiquetas WCAG 2.0, 2.1 e 2.2 aplicáveis. A verificação automatizada não certifica conformidade integral. A revisão com leitores de tela, dispositivos físicos e zoom ampliado permanece recomendada.

## Execução

O gate foi executado com `VERIFY_E2E=1 bash verify.sh`. Os cenários real-stack foram executados separadamente com `E2E_REAL_BASE_URL=http://127.0.0.1:8765` e as URLs locais explícitas de banco. O smoke usou `bash scripts/smoke-docker-local.sh casa-de-leiloes:verify`.

Logs locais em `/private/tmp/atrio-phase63-release-gate.log`, `/private/tmp/atrio-phase63-release-real-stack.log` e `/private/tmp/atrio-phase63-release-smoke.log`.

## Limites e segurança

O backend e os contratos permaneceram inalterados. Foram preservados os controladores de sessão, WebSocket, idempotência, liquidação e recuperação financeira. Os testes real-stack usaram o banco local de teste isolado. Não houve push, merge, deploy ou acesso à produção.

Os testes visuais usam Chromium e dados sintéticos. A inspeção de composição utilizou obras locais dos protótipos. Os logs de Playwright incluem avisos de cores e tentativas de proxy WebSocket sem servidor nos testes simulados. O gate terminou com sucesso.
