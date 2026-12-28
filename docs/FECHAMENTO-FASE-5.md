# ÁTRIO 2.0 — Fechamento local da Fase 5

## Resultado

**GO para revisão e encerramento local**, no código validado em
`30ecf2999a9b1374258a5f887af4ffaeea64213f`. A documentação de fechamento
é o único conteúdo acrescentado depois do gate. Não houve push, merge, deploy,
acesso à produção ou alteração de contratos e regras de negócio.

| Entrega | Resultado |
| --- | --- |
| 5.1 | Auditoria das fronteiras, efeitos, estados, estilos e testes em [Arquitetura frontend](ARQUITETURA-FRONTEND.md). |
| 5.2 | Ciclo de sessão extraído do shell; clientes e validadores mantidos. A sala e seu controller foram preservados. |
| 5.3 | Verificações de sessão canceláveis, sinal entre abas e montagem privada por identidade. |
| 5.4 | Registro financeiro persistente, reserva entre abas, consulta e reenvio explícito com a mesma chave; bloqueio em falha de armazenamento. |
| 5.5 | Inventário de rotas, componentes, tokens, dependências e estados para a futura fase visual. Nenhum redesign iniciado. |
| 5.6 | Gate integral, sete cenários real-stack em sequência, smoke, contratos e auditorias concluídos. |

## Achados e decisões

O armazenamento da aba perdia a referência ao fechar a aba e ignorava falhas
de gravação. Agora a chave e o valor são gravados antes do POST em localStorage,
com Web Locks para serializar a reserva. A conta, o tipo e o lote delimitam cada
entrada. O código não armazena credenciais. Uma resposta incerta mantém a chave;
a consulta autenticada valida o valor. Reenvio exige ação explícita e consulta
ausente. A confirmação do servidor permite limpar a entrada; não há cálculo
local de saldo ou retry automático.

A sessão anterior é desmontada quando a identidade muda. O cliente verifica
/api/me antes de enviar ou recuperar. A correção também distingue as chaves de
montagem de Meus lotes e Criação: a primeira execução do gate revelou uma
colisão entre elas, corrigida antes do gate final. Mantive a arbitragem de
snapshots e a reconexão da sala, os cancelamentos existentes e o fluxo de
criação com rascunho.

## Validação no código final

| Verificação | Resultado |
| --- | --- |
| Ruff check e format | Aprovados no gate |
| Pytest com PostgreSQL local | 2.564 aprovados; um aviso de depreciação do TestClient |
| ESLint, TypeScript e build Vite | Aprovados |
| Node test | 242 aprovados |
| Playwright convencional | 382 aprovados; sete real-stack ignorados no gate |
| Real-stack | Sete execuções individuais, um cenário aprovado em cada uma |
| Docker build e smoke | Aprovados; health, API, SPA, migrations e seed locais verificados |
| OpenAPI e tipos | Comparação byte a byte e teste de geração aprovados |
| npm audit | Zero vulnerabilidades no frontend completo, produção e gerador |
| pip-audit | Nenhuma vulnerabilidade conhecida no ambiente instalado |
| Trivy | Runtime 58 e build 35 pares altos/críticos, sem novos pares contra a baseline |
| Diff | Revisão cumulativa e git diff --check aprovados |

Total: **3.195 testes únicos**, preservando a baseline de 3.185. O Trivy 0.77.0
usou a base local atualizada em 24/12/2026 às 13:16 UTC; a comparação não elimina
os achados preexistentes. Playwright registrou avisos de cores e tentativas
de proxy WebSocket sem servidor nos testes com API simulada. Os testes passaram.

Comandos principais: `VERIFY_E2E=1 bash verify.sh`, sete execuções filtradas de
`real-stack.spec.ts`, `bash scripts/smoke-docker-local.sh casa-de-leiloes:verify`,
`python scripts/openapi-contracts.py --check` no ambiente Python do backend,
`python scripts/test-openapi-contracts.py`, auditorias npm e pip-audit, e
`python3 scripts/check-trivy-baseline.py` com os relatórios de ambas as imagens.
Os logs locais da execução estão em /private/tmp/atrio-phase5-*.

## Evidências de recuperação e limites

Os seis cenários novos de navegador cobrem reabertura da aba, concorrência
entre abas, falha de escrita sem POST, lance após reload com a mesma chave,
resposta perdida após commit e troca de conta. Os testes unitários cobrem
reserva concorrente, dados corrompidos, falta de armazenamento e registro
legado. As respostas de commit são simuladas nesses testes; a idempotência
transacional existente permanece coberta pelo backend com PostgreSQL real.

O navegador pode apagar o armazenamento, limitar sua disponibilidade ou
impedir Web Locks. Nessas condições novos envios são bloqueados quando a
indisponibilidade é detectável. Uma limpeza externa que apague a chave não é
detectável pelo cliente. Entradas antigas em sessionStorage só são visíveis na
aba original. A recuperação exige investigação quando a chave foi perdida.
A verificação de conta e o POST são requisições distintas: uma troca de cookie
entre elas ainda pode ocorrer. Uma garantia absoluta de vinculação à conta
esperada requer validação adicional no servidor, com decisão contratual futura.
Não alterei o backend nesta fase.

## Commits locais

- `9fda06860095319607e66efdb7fdcbc13594018c` — sessão e recuperação financeira.
- `b2c7f5d87afc8e76a7dc6fee1e3b5a888e33c0ab` — inventário e registro arquitetural.
- `30ecf2999a9b1374258a5f887af4ffaeea64213f` — correção das chaves de montagem.

Branch: `fix/atrio-test-isolation-2026-12`. A validação final ocorreu sobre o
terceiro commit. O commit de fechamento acrescenta apenas este relatório.
A revisão humana local permanece pendente.
