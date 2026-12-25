# ÁTRIO 2.0 — Encerramento local da Fase 7

Base: `af86b60`, branch `fix/atrio-test-isolation-2026-12`. A revisão humana da
Fase 6.4 foi aprovada pelo responsável. Este fechamento cobre a implementação
local da observabilidade e a frente visual complementar autorizada.

## Escopo e fontes

O [fechamento da Fase 3](FECHAMENTO-FASE-3.md) identifica métricas e tracing
como entregas da Fase 7. Foram consultados os documentos de arquitetura, o
cronograma e os fechamentos disponíveis no repositório. Não foi localizada uma
edição independente do roadmap original do ÁTRIO 2.0 com uma lista adicional de
critérios de aceite da Fase 7. A correspondência com critérios externos a esses
documentos permanece pendente de conferência pelo responsável.

## Frente A — observabilidade

- Instrumentação OpenTelemetry para HTTP, WebSocket, lance, depósito e
  liquidação; propagação de contexto W3C e identificação de traces nos logs.
- Contadores de requisições, conexões e ciclos de liquidação e histograma de
  duração HTTP, com dimensões limitadas e emissão periódica local.
- Testes de contexto válido e inválido, correlação, erros, métricas e ciclo de
  conexões. Os limites de operação e os sinais estão descritos em
  [Observabilidade local](OBSERVABILIDADE-FASE-7.md).
- As operações financeiras mantêm seus fluxos de confirmação e auditoria. Um
  span concluído não comprova um commit financeiro.

## Frente B — refinamento visual

- Composição da obra em destaque com máscara orgânica, maior área útil em
  desktop, fichas de obras e navegação responsiva.
- Ajustes de hierarquia e espaçamento na sala, carteira, formulários e estados
  operacionais. Foco visível, movimento reduzido e temas claro e escuro foram
  contemplados. A identidade e as fontes aprovadas foram preservadas.
- A inicialização do tema passou para um script local permitido pela CSP;
  a persistência após recarga foi verificada também com a pilha real.
- Capturas em Chromium, comparação com a Fase 6.4 e instruções de origem estão
  na galeria local `atrio-fase-7/index.html`. São 60 pares de 15 telas e estados
  em quatro combinações de dispositivo e tema. Há ainda 16 capturas com a
  pilha real e 16 de estados operacionais. As comparações usam fixtures locais
  para manter o conteúdo equivalente; a pasta `real-stack` usa FastAPI e
  PostgreSQL locais. O PDF compacto acompanha a galeria.

## Validação executada

| Verificação | Resultado |
| --- | --- |
| `VERIFY_E2E=1 CI=1 bash verify.sh` | Passou: Ruff, formatação, PostgreSQL, pytest, lint, tipos, testes Node, build frontend, Chromium e build Docker |
| pytest | 2.573 aprovados; 1 aviso de depreciação de Starlette/httpx |
| Node | 242 aprovados |
| Chromium convencional | 399 aprovados; 7 ignorados nesse gate por exigirem a pilha real |
| Chromium com FastAPI e PostgreSQL locais | 7 aprovados, em execução separada |
| Smoke Docker | Saúde, API, SPA, migrações e seed verificados |
| Contratos | Verificação OpenAPI e teste do script de contratos aprovados |
| Dependências | npm audit no frontend e nas ferramentas OpenAPI sem vulnerabilidades; pip-audit sem vulnerabilidades conhecidas |
| Imagens | Trivy: 58 achados HIGH no runtime; 34 HIGH e 1 CRITICAL no estágio de build. Nenhum achado novo frente à baseline versionada |
| Acessibilidade e responsividade | Axe em cenários selecionados WCAG 2.2 AA; testes de foco, largura e sobreposição em Chromium, incluindo 320, 375, 768 e 1440 px |

O total de casos aprovados nas três suítes e na pilha real é 3.221. Os sete
casos ignorados no gate são os mesmos executados separadamente. A inspeção
visual foi feita em Chromium e em páginas renderizadas do PDF. A revisão humana
da Fase 7 continua disponível para decisão do responsável.

## Commits locais

- `ad82d20` — instrumentação e testes de observabilidade.
- `df5e8ac` — refinamento visual e ferramentas de captura.
- `ddef2ab` — inicialização do tema sob a CSP.
- `a4aa0f0` — foco e verificações do layout refinado.

## Riscos e parecer

**GO para encerramento local do escopo documentado**, com a ressalva da ausência
de uma lista independente dos critérios originais. O gate passou. Permanecem a
revisão visual humana desta fase, a conferência com o roadmap original caso seja
disponibilizado e testes com leitores de tela e dispositivos físicos.

O Trivy não encontrou regressões frente à baseline, mas os achados existentes
continuam relevantes. O CRITICAL do estágio de build é `CVE-2023-45853` em
`zlib1g`; o relatório consultado não indicou versão corrigida. A observabilidade
é local por logs e métricas de processo; retenção, agregação e alertas dependem
de configuração operacional futura. Nenhuma publicação foi realizada e a
Fase 8 não foi iniciada.
