# ÁTRIO 2.0 — Arquitetura frontend

## Escopo e auditoria (5.1 e 5.2)

Auditei a aplicação React, os clientes HTTP, os validadores, os efeitos, a navegação,
os estilos e as suítes de teste. Mantive a organização incremental existente: os
arquivos de apresentação ficam em `frontend/src`, os clientes em `api/` e os
contratos gerados em `generated/`. A divisão por responsabilidade já é suficiente
para esta escala. Descartei uma migração geral de diretórios e bibliotecas de estado:
ela aumentaria a superfície de mudança sem resolver os problemas observados.

| Área | Responsabilidade e classificação |
| --- | --- |
| `App`, `route`, `navigation`, `AppLink` | Adequados para navegação pela History API, retorno seguro, título e composição do shell. A sessão saiu de App para `useSessionController`. Não há roteador ou provider global adicional. |
| `api/http`, `api/*.ts`, `generated/openapi.d.ts` | Adequados: transporte único com cookies de mesma origem; cada cliente valida respostas desconhecidas e classifica erros do domínio. Tipos gerados não substituem validação em execução. Health também usa apiFetch. |
| Sessão | Melhorado: verificação cancelável, invalidação de leituras anteriores, sinal entre abas sem credenciais e nova verificação ao voltar à janela. A identidade faz parte da chave de montagem das áreas privadas. |
| Vitrine | Adequados `VitrinePage`, `vitrine`, `FeaturedLot`, `LiveLotItem`, `UpcomingLotItem`, `ClosedLots`, `ClosedLotRow` e `LotRail`: composição, filtros locais, foco e restauração de navegação. A lista vem da API. |
| Lotes | `LotCreation` coordena catálogo, formulário, revisão e confirmação. `lotDraft` concentra validação e conversão. `CatalogSearch` cancela buscas e detalhes anteriores; `MyLots` serializa leituras e invalida a lista durante cancelamento. Mantidos. |
| Sala | `useLotRoomController` coordena leituras, gerações, snapshots, posição privada e envio; `LotPage`, `LotBidPanel`, `BidForm` e `BidHistory` apresentam. `lotConnection` controla tentativas, heartbeat e encerramento. Mantive a autoridade e a separação existentes. O tamanho do controller é candidato a acompanhamento; dividir sua arbitragem agora aumentaria o risco de regressão. |
| Carteira e lances | Melhorados: o registro anterior usava apenas a sessão da aba e ignorava falhas de armazenamento. `financialJournal`, `walletDeposit` e `bidSubmission` preservam a identidade e coordenam recuperação explícita. |
| Liquidação | `MyWinsPage`, `ReceiptPage`, `AuditPage` e `BidderSettlementNotice` exibem resultados validados. Dados públicos usam pseudônimos; dados privados dependem da sessão. Mantidos. |
| Interface | `SiteHeader`, `SiteFooter`, `ContextHelp`, `ThemeToggle`, `MoneyField`, `DateTimeField`, `ArtworkImage` e marca são pontos de composição existentes. Sem criar biblioteca genérica de componentes. |
| Fora do escopo | Backend, regras financeiras, migrações, contratos públicos, hospedagem, identidade visual e protótipos. |

Não identifiquei ciclo arquitetural entre os módulos examinados: páginas dependem
de clientes e funções de domínio; clientes dependem de `http` e dos contratos.
O controller da sala usa os módulos de transporte e envio sem depender da página.
Os testes puros importam funções sem montar React. O CSS global ainda tem regras
compartilhadas por classe e depende da ordem da cascata; sua divisão visual fica
para a próxima fase.

## Estado e ciclo de vida (5.3)

- Estado de entrada e foco é local. Filtros e fases visíveis são derivados de
  snapshots e da navegação. `history.state` guarda apenas retorno e restauração.
- O servidor é a autoridade de sessão, saldo, fase, mínimo, participação e
  liquidação. `useSessionController` consulta /api/me, cancela verificações
  superadas e descarta estado privado ao receber sinal de troca entre abas.
  Focus, pageshow e visibilidade revalidam a sessão. Login e logout anunciam
  mudança sem transmitir identidade. A chave de montagem inclui conta e papel.
- Leituras de páginas usam AbortController no cleanup. A sala usa ainda gerações
  por canal e ignora respostas superadas. A carteira invalida leituras anteriores
  ao receber um saldo de operação. `MyLots` invalida leituras antes de cancelar.
- POST financeiro pode ter sido confirmado mesmo se o cliente perder a resposta.
  A navegação não cancela a operação no servidor. A interface não soma saldos e
  não faz atualização otimista. Resultados de uma montagem antiga não são aplicados
  à conta nova.

## Recuperação e resiliência (5.4)

Antes de um POST, o registro grava chave UUID, valor e, para lance, texto do
campo, sob um identificador de conta, tipo e lote quando necessário. A chave de
armazenamento usa o e-mail da sessão como identificador local. Não guarda cookie,
JWT, senha ou segredo. O registro usa localStorage para sobreviver a reload,
fechamento da aba e reinício do navegador. Web Locks serializa a reserva e a
remoção entre abas; eventos de storage atualizam outras vistas. O registro antigo
em sessionStorage continua legível na aba que o possui.

Sem armazenamento ou Web Locks, com dados corrompidos ou falha de escrita, o
cliente bloqueia novos envios. Não apaga dados inválidos para gerar outra chave.
A confirmação do servidor ou uma recusa conhecida do envio inicial permite remover
a entrada correspondente. Uma resposta ambígua mantém a entrada. A consulta
autenticada verifica o valor antes de confirmar; o reenvio explícito só ocorre
após consulta ausente e usa a mesma chave. Falha de consulta, resposta inválida ou
recusa durante a recuperação mantém a incerteza. Não há repetição automática de
POST. A resposta de saldo da operação pode ser histórica; a carteira relê o saldo.

Antes de enviar ou recuperar, o cliente confere a conta atual em /api/me. A API
continua vinculando a chave ao usuário autenticado e ao lote. Há uma janela entre
essa verificação e o envio em que outro contexto pode trocar o cookie: a garantia
absoluta de vinculação da identidade esperada exigiria um contrato adicional
validado pelo servidor. A alteração de contrato fica registrada para decisão futura.

O navegador pode apagar dados por política, limpeza manual, navegação privada ou
pressão de espaço. A presença de localStorage e Web Locks não garante retenção
permanente. Abas antigas com intenção somente em sessionStorage não a compartilham
até recuperá-la; uma aba nova não pode ler esse armazenamento. Se a chave for
perdida, a interface não consegue descobrir a operação pelo valor: interrompa
novas tentativas e investigar pelo suporte autorizado. Não há reconstrução de
histórico nem correção automática de saldo.

HTTP 401 encerra a visão privada e conduz ao login; 403 informa falta de acesso;
409 de integridade preserva a recusa e conflito de chave preserva a tentativa;
429 é recusa do servidor e não dispara retry. Rede, timeout, 500, 503 e respostas
financeiras de sucesso inválidas mantêm resultado desconhecido. As leituras
preservam dados anteriores quando apropriado e sinalizam falha. CSRF, CSP,
origem, revogação e rate limiting permanecem sob autoridade do servidor.

## WebSocket

`lotConnection` possui uma tentativa por vez, temporizadores com identidade,
heartbeat e espera crescente com variação. O cleanup fecha o socket e cancela
temporizadores e listeners. A reconexão exige snapshot; a API revalida sala e
dados privados. Eventos terminais encerram o transporte. O controller arbitra
snapshots por versão e instante e descarta leituras superadas. Nenhum lance é
enviado pelo socket. A conexão pública não transporta identidade privada.

## Inventário de páginas e dependências (5.5)

| Rota | Composição principal | Fluxos e estados a preservar |
| --- | --- | --- |
| / | VitrinePage → cards, trilhos, ClosedLots | carregamento, erro, vazio, filtros, carregar encerrados, retorno com foco e rolagem |
| /lots/:id | LotPage → detalhes, LotBidPanel, BidForm, BidHistory | visitante, papéis, agendado, ao vivo, cancelado, apuração, resultado; reconexão e recuperação |
| /lots/:id/audit | AuditPage → detalhes de integridade | histórico público, adulteração, detalhes técnicos, erro e tentativa |
| /lots/:id/receipt | ReceiptPage → imagem e ficha | comprovante público, ausência e falha de integridade |
| /login e /register | LoginPage/LoginForm, RegisterPage/RegisterForm | validação, envio, erro, retorno seguro e foco |
| /auctioneer/lots/new | LotCreation → CatalogSearch, ArtworkDetailPanel, LotForm, LotReview, LotCreated | busca, detalhe, rascunho, revisão, criação e erros |
| /auctioneer/lots | MyLots → linhas e confirmação | leitura, atualização, cancelamento e recuperação de falha |
| /bidder/wallet | WalletPage → MoneyField, ContextHelp | saldos, depósito, resultado incerto e consulta/reenvio |
| /bidder/wins | MyWinsPage → itens e links de comprovante | participação, arremate, vazio e erro |
| demais | NotFoundPage | retorno à vitrine; áreas de papel incorreto mostram aviso |

O shell usa SiteHeader e SiteFooter; AppLink preserva links nativos para cliques
modificados. As páginas usam os clientes de domínio, que usam apiFetch. Formulários
mantêm validação local de formato; regras de negócio e permissões vêm da API.
O fluxo de criação permanece montado e oculto ao navegar, preservando rascunho
somente enquanto a sessão e a aplicação existem.

### Componentes e estilos existentes

| Padrão | Implementação / ponto de extensão |
| --- | --- |
| Ações | `.button`, `.button-primary`, `.button-secondary`; links de navegação em AppLink |
| Campos | `.field`, MoneyField, DateTimeField, formulários de login, cadastro, lote e lance |
| Cards e imagens | FeaturedLot, LiveLotItem, UpcomingLotItem, ClosedLotRow, ArtworkImage e LotArtwork |
| Diálogos e ajuda | confirmação de cancelamento em MyLots; ContextHelp para ajuda contextual; preservar foco e Escape |
| Listas e dados | listas semânticas de lances, auditoria e arremates; `dl/dt/dd` para saldos e comprovantes |
| Navegação | SiteHeader, trilhos de LotRail, links de retorno, foco de título e estado de página atual |
| Estados | `.muted`, `.form-error`, `.catalog-failure`, avisos de lance e carteira; regiões status e alert |
| Cascata | index.css define tokens e base; App.css contém shell e regras comuns; styles/auction-experience.css e styles/account-and-support.css completam a composição nessa ordem |
| Tokens | `--color-action`, `--color-action-hover`, `--color-on-action`, `--color-brand*`, `--color-ink`, `--color-text`, `--color-muted`, `--color-canvas`, `--color-surface`, `--color-surface-subtle`, `--color-border`, `--color-success`, `--color-warning`, `--color-danger`, `--font-ui`, `--font-display`; tema escuro em data-theme |
| Espaçamento e responsividade | medidas rem locais, gaps e media queries de 22, 30, 40, 48, 64 e 75 rem, com regras de movimento reduzido e impressão; ainda não há escala global de espaçamento |

A estrutura usa títulos, main, nav, listas, rótulos, status e alertas, foco visível
e indicações textuais além de cor. Para a Fase 6, mapear variantes de ações e
campos, nomes de tokens de espaçamento e estados de foco; estudar densidade dos
cards, hierarquia de saldos e leitura da sala em telas estreitas. Revisar a cascata
antes de extrair primitivas. Manter contratos de foco, ordem de leitura, mensagens
de erro, contraste nos dois temas, alvos de toque, preferência de movimento
reduzido e a identidade atual. Não foram aplicadas mudanças visuais ou protótipos.
