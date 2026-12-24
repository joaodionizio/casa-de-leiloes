# ÁTRIO 2.0 — Auditoria visual e funcional da Fase 6.1

## Escopo e resultado

Auditoria local da interface existente, sobre a referência `64cadae7c742d90a82cf8bc71a3c8efcd0e78172`, na branch `fix/atrio-test-isolation-2026-12`. A Fase 5 estava encerrada. A autorização cobre somente a auditoria 6.1. A referência informada inclui a migration 0011 e 3.195 testes únicos aprovados na fase anterior. Essa contagem é herdada da referência e não foi reexecutada nesta entrega.

**Parecer de encerramento da 6.1** — GO. O inventário, as capturas e as recomendações estão disponíveis para revisão humana.

**Resultado** — GO para apresentar o material à direção criativa e iniciar a discussão de protótipos. A direção e os protótipos ainda dependem de aprovação humana. **NO-GO para implementar o redesign ou avançar à Fase 6.2** sem essa aprovação. A auditoria não altera regras de negócio, contratos, estilos ou código funcional.

Não foi identificado bloqueio crítico ou alto no recorte observado. Há quatro achados de severidade média e quatro de severidade baixa, detalhados abaixo. A avaliação de acessibilidade é inicial e não certifica conformidade WCAG.

## Evidências e método

O pacote externo ao Git está em

`/Users/joaodionizio/.codex/visualizations/2026/12/24/01a2a966-4f01-7f13-be04-1ccc05063d9e/atrio-fase-6.1`

A galeria navegável está em [index.html](/Users/joaodionizio/.codex/visualizations/2026/12/24/01a2a966-4f01-7f13-be04-1ccc05063d9e/atrio-fase-6.1/index.html). O arquivo `manifesto.json` relaciona cada imagem, rota, dimensão, tema e medições. `teclado.json` registra a sequência de foco na tela de login.

| Diretório | Capturas | Conteúdo |
| --- | ---: | --- |
| `01-desktop` | 12 | Telas principais em 1440 × 900, tema claro |
| `02-mobile` | 12 | As mesmas telas em 390 × 844, tema claro |
| `03-responsividade` | 15 | Vitrine, sala, carteira, catálogo e administração em 1280 × 800, 768 × 1024 e 360 × 800 |
| `04-tema-escuro` | 8 | Vitrine, sala, carteira e meus lotes em desktop e mobile |
| `05-estados` | 56 | Interações, estados vazios, carregamento, erros e resultados em desktop e mobile |
| **Total** | **103** | Imagens PNG da aplicação |

O servidor Vite Preview foi executado em `127.0.0.1:4173` com o build local existente. Playwright/Chromium abriu a aplicação e interceptou chamadas HTTP e WebSocket com respostas sintéticas, aproveitando o simulador de testes do projeto. As imagens de obras vieram dos arquivos locais de referência. Foram percorridos papéis anônimo, licitante e leiloeiro. Os valores, pseudônimos e identificadores são fictícios. A identificação da conta e o nome pessoal do rodapé foram ocultados apenas nas capturas. Não foram usados serviços de produção, credenciais privadas ou dados pessoais reais.

As imagens são capturas de página inteira, com a dimensão indicada referindo-se ao viewport. A galeria abre os PNGs completos. O relatório distingue observações visuais de hipóteses de melhoria. Respostas simuladas permitem observar estados de interface e transições, inclusive falhas, sem validar liquidação real, integridade criptográfica no servidor ou concorrência. Os hashes apresentados são exemplos sintéticos. Não houve instalação de dependências nem execução do gate completo.

## Inventário de telas e navegação

| Tela | Rota ou local | Estado e avaliação |
| --- | --- | --- |
| Vitrine e página inicial | `/` | A mesma tela reúne busca local, filtro por fase, destaque, ao vivo, próximos e encerrados. A obra e o título oferecem entrada clara. Em mobile as faixas horizontais mostram parte do próximo item. |
| Detalhe e sala | `/lots/{id}` | Uma página reúne imagem, ficha, cronômetro, termos, sala, histórico e ações conforme o papel. Estados agendado, ao vivo, encerrado e resultado em apuração usam a mesma rota. |
| Login | `/login` | Campos rotulados, ação principal e atalhos de contas públicas de demonstração. O retorno à rota solicitada é controlado pela aplicação. |
| Cadastro | `/register` | Escolha de papel, e-mail, senha e confirmação, requisitos e alternância de visibilidade. A ação fica indisponível até os dados serem válidos. |
| Carteira | `/bidder/wallet` | Saldo disponível em destaque, total e comprometido, ajuda contextual, depósito simulado e recuperação. |
| Meus arremates | `/bidder/wins` | Participações com resultado, pendência e links pertinentes para sala, auditoria e comprovante. |
| Criar lote | `/auctioneer/lots/new` | Busca no catálogo, detalhe, formulário, revisão, edição do rascunho e confirmação da criação. |
| Meus lotes | `/auctioneer/lots` | Lista administrativa por estado, total recebido, resultado e confirmação de cancelamento na própria linha. |
| Comprovante | `/lots/{id}/receipt` | Obra, valor, pseudônimo, data, hash e acesso à auditoria. |
| Auditoria pública | `/lots/{id}/audit` | Estado de integridade, resultado, histórico e detalhes técnicos expansíveis. |
| Página não encontrada | Demais caminhos | Mensagem e retorno à vitrine. Falhas de leitura e ausência de lote têm estados próprios nas respectivas telas. |

São dez padrões de rota e uma página de fallback. O catálogo de obras integra a criação do leiloeiro. A busca pública filtra a vitrine. Não há rota independente para sala, meus lances, liquidação ou edição de lote publicado. O histórico e a posição aparecem na sala. A liquidação aparece nos resultados e nas telas de comprovante e auditoria. A edição observada modifica o rascunho antes da publicação. A confirmação de cancelamento é um grupo inline.

### Mapa de navegação

- Marca e Vitrine levam a `/`. Busca e filtro atualizam a listagem local; abrir um lote leva a `/lots/{id}`. Voltar à vitrine restaura o contexto de navegação mantido pelo aplicativo.
- Entrar leva a `/login`, com ligação ao cadastro. Áreas privadas exigem sessão e papel correspondente. O acesso com papel diferente apresenta a área restrita.
- O licitante acessa Carteira e Meus arremates no cabeçalho. Na sala, o lance depende do estado e da sessão. O resultado oferece acesso ao comprovante quando aplicável.
- O leiloeiro acessa Criar lote e Meus lotes. A criação percorre busca, detalhe, formulário, revisão e publicação. A revisão permite voltar ao rascunho.
- Comprovante e sala levam à auditoria pública. A auditoria permite retornar à sala. O rodapé contém links externos institucionais, que não foram abertos.

## Jornadas atuais

| Jornada | Sequência e feedback | Fricção observada |
| --- | --- | --- |
| Visitante | Vitrine, busca/filtro, detalhe, consulta de histórico público, login ou cadastro | No celular o campo de busca fica estreito ao lado do filtro. A faixa horizontal depende da descoberta de que há mais obras. |
| Licitante | Login, carteira, depósito simulado, vitrine, sala, valor mínimo, envio, posição e histórico, meus arremates, comprovante | Saldo, lance e conexão ocupam regiões distintas. A obra precede os controles no celular. Um resultado incerto exige ler a orientação e escolher a ação de recuperação. |
| Licitante com resposta incerta | Aviso, consultar o resultado ou reenviar a mesma tentativa, acompanhar a atualização | O aviso de lance aparece antes da obra e os detalhes de falha também aparecem no painel. A recuperação do depósito fica acima do formulário com o envio bloqueado. |
| Leiloeiro | Login, busca no catálogo, detalhe, formulário, revisão, publicar, confirmação e meus lotes | A pesquisa precisa ser iniciada antes de selecionar a obra. A revisão retorna ao formulário para editar o rascunho. A confirmação de cancelamento desloca o conteúdo da lista. |
| Leiloeiro acompanhando | Meus lotes, abrir sala, consultar disputa, resultado e auditoria, cancelar quando permitido | O resumo administrativo e o detalhe da disputa ficam em páginas diferentes. O cancelamento exige confirmação inline e explica a liberação do saldo comprometido. |

## Estados examinados

- **Vitrine** — preenchida, busca com resultado, busca sem resultado, vazia, carregamento e erro com nova tentativa.
- **Sala** — visitante, leiloeiro, licitante liderando e superado, sala conectada e reconectando, encerramento com resultado e apuração pendente, envio incerto e recuperação.
- **Sessão** — login e validação, cadastro, validação de confirmação e acesso com papel restrito.
- **Carteira** — saldo disponível, ajuda contextual, depósito confirmado, pendente e resultado desconhecido com opções de consulta e reenvio.
- **Leiloeiro** — catálogo inicial, detalhe, formulário, revisão, criação confirmada, lista vazia e confirmação de cancelamento.
- **Resultados** — arremates preenchidos e vazios, comprovante, auditoria verificada e integridade adulterada.
- **Apresentação** — tema claro e escuro, cinco dimensões de viewport, foco por teclado no login e página não encontrada.

## Inventário visual e componentes

Os valores abaixo vêm de `frontend/src/index.css`, `App.css`, `styles/auction-experience.css` e `styles/account-and-support.css`. São referência para o Figma e permanecem inalterados.

### Cores

| Token | Claro | Escuro |
| --- | --- | --- |
| `--color-action` | `#7330da` | `#bca0ef` |
| `--color-action-hover` | `#6021c0` | `#c9adff` |
| `--color-on-action` | `#ffffff` | `#21132f` |
| `--color-brand` | `#863bff` | `#bca0ef` |
| `--color-brand-strong` | `#7e14ff` | `#c9adff` |
| `--color-brand-soft` | `#ede6ff` | `#30243f` |
| `--color-brand-blue` | `#47bfff` | `#78cafa` |
| `--color-ink` | `#18131f` | `#f0ebf4` |
| `--color-text` | `#29242f` | `#ddd6e4` |
| `--color-muted` | `#716a78` | `#b2a8bd` |
| `--color-canvas` | `#f8f7f5` | `#18151c` |
| `--color-surface` | `#ffffff` | `#211d26` |
| `--color-surface-subtle` | `#f4f1f8` | `#2b2532` |
| `--color-border` | `#ddd7e2` | `#514659` |
| `--color-success` | `#2d7552` | `#90cbaa` |
| `--color-warning` | `#8b6418` | `#e3c078` |
| `--color-danger` | `#9b2c2c` | `#f0a3a3` |

### Tipografia, espaçamento e forma

- `--font-ui` usa a fonte do sistema, com alternativas sans-serif. `--font-display` usa Georgia e alternativas serifadas para títulos e valores de destaque. A interface combina texto de 0,75 a 1 rem com títulos maiores e tamanhos fluidos em alguns componentes.
- Espaçamentos são definidos nas regras locais em rem, com recorrência de 0,25, 0,5, 0,75, 1, 1,25, 1,5 e 2 rem. Não existe uma escala global de tokens de espaçamento. A composição privilegia divisores finos e superfícies discretas.
- Campos e botões usam frequentemente raio de 2 px. Avisos e painéis usam também raios maiores, como 0,75 rem. Não foi encontrada sombra de caixa ou texto nas folhas CSS examinadas. Foco usa contorno visível, em geral de 2 px com afastamento.
- A marca usa SVG próprio. Tema, setas, indicadores e ajuda empregam símbolos e elementos gráficos simples. Estado acompanha texto, por exemplo Ao vivo, Encerrado e mensagens de erro.

### Layout e componentes reutilizáveis

| Família | Implementação atual | Referência para componentes |
| --- | --- | --- |
| Navegação e estrutura | `SiteHeader`, `SiteFooter`, `AppLink`, `ThemeToggle` | Cabeçalho por papel, link ativo, tema, conta e rodapé |
| Marca | `AtrioMark`, `brand` | Símbolo e assinatura tipográfica |
| Vitrine | `FeaturedLot`, `LotRail`, `LiveLotItem`, `UpcomingLotItem`, `ClosedLots` | Destaque, cartão de lote e linha de encerrado |
| Obra | `ArtworkImage`, `LotArtwork`, `LotArtworkDetails`, `ArtworkDetailPanel` | Imagem com fallback, ficha e detalhe de catálogo |
| Campos | `MoneyField`, `DateTimeField`, formulários de acesso e cadastro | Rótulo, ajuda, erro, campo monetário, data e senha |
| Sala e valores | `LotBidPanel`, `BidForm`, `BidHistory`, `CountdownTimer`, `LotState` | Lance atual, mínimo, posição, cronômetro e estado |
| Financeiro | `WalletPage`, `BidderSettlementNotice`, `MyWinsPage`, `ReceiptPage` | Saldo, comprometimento, aviso, resultado e comprovante |
| Administração | `CatalogSearch`, `LotForm`, `LotReview`, `LotCreated`, `MyLots` | Busca, rascunho, revisão, confirmação e linha administrativa |
| Auditoria e apoio | `AuditPage`, `ContextHelp`, `NotFoundPage` | Lista de eventos expansíveis, ajuda, erro e recuperação |

Botões primários roxos e secundários contornados aparecem em várias telas. Há controles de recuperação de lance sem a classe visual comum. As listas de lances, auditoria e lotes são composições de linhas, listas e grades responsivas. A confirmação de cancelamento e as ajudas são expansões inline. Os estados incluem hover, foco, desabilitado, ocupado, erro, sucesso e incerteza. A apresentação de progresso aparece no envio, carregamento e etapas de criação. O cronômetro depende do estado temporal recebido e da confirmação do servidor.

Os pontos de quebra recorrentes são 30 rem, 40 rem, 48 rem e 64 rem, com ajustes locais em 22 rem, 29,99 rem, 63,99 rem e 75 rem. O contêiner principal tem largura máxima de 72 rem e margens internas de 1 ou 2 rem. Abaixo de 64 rem a vitrine troca os filtros de fase por seleção e reorganiza o destaque. A navegação quebra linhas em telas estreitas. Componentes financeiros passam de colunas a empilhamento conforme o espaço.

## Achados e priorização

Severidade considera impacto na tarefa e frequência provável. Crítica impede uma tarefa essencial sem recuperação, alta cria risco substancial, média aumenta a chance de erro ou esforço, baixa afeta clareza ou acabamento. A ausência de achados críticos e altos se limita aos cenários observados.

| ID | Severidade | Natureza e evidência | Impacto e recomendação preliminar |
| --- | --- | --- | --- |
| V01 | Média | Na sala mobile a imagem e a ficha antecedem o formulário de lance. Ver `02-mobile/sala-ao-vivo.png`. | Mais rolagem para acompanhar e agir. Explorar uma composição que mantenha contexto da obra e acesso ao lance próximos. |
| V02 | Média | A situação da conexão aparece abaixo da ação de lance. Ver `05-estados/390/reconexao.png`. | O usuário pode agir antes de perceber a reconexão. Avaliar tornar a condição visível junto aos valores e à ação. |
| V03 | Média | A recuperação de lance incerto usa botões nativos pequenos e próximos. Ver `05-estados/390/lance-incerto.png` e `LotPage.tsx`. | Ações financeiras importantes têm pouco espaço de toque e hierarquia fraca. Prototipar controles consistentes, com área de toque confortável e distinção entre consultar e reenviar. |
| V04 | Média | Na carteira, o depósito incerto mostra ações de recuperação acima do formulário e um aviso adicional abaixo da ação desabilitada. Ver `05-estados/390/deposito-incerto.png`. | A sequência exige relacionar mensagens separadas. Avaliar um agrupamento único com valor, estado e próximos passos. |
| V05 | Baixa | No desktop, a sala reserva uma grande coluna de imagem com espaço vazio abaixo enquanto o histórico começa depois do painel. Ver `01-desktop/sala-ao-vivo.png`. | Reduz a visibilidade inicial do histórico. Explorar distribuição de espaço sem reduzir legibilidade. |
| V06 | Baixa | Em 390 e 360 px o campo de busca divide largura com o seletor, truncando visualmente o exemplo. Ver `02-mobile/vitrine.png` e `03-responsividade/360/vitrine.png`. | A dica fica parcialmente visível. Testar empilhamento ou texto de exemplo mais curto. O rótulo permanece disponível. |
| V07 | Baixa | A sala encerrada com vitória oferece dois links para o comprovante. Ver `01-desktop/sala-encerrada.png`. | A ação repetida acrescenta ruído. Avaliar uma hierarquia única preservando o acesso ao comprovante público. |
| V08 | Baixa | Títulos de tela alternam serifada e sans-serif, e o cabeçalho autenticado ocupa linhas adicionais no mobile. Ver `02-mobile/carteira.png`, `02-mobile/cadastro.png` e `02-mobile/meus-lotes.png`. | A linguagem visual varia entre áreas. Definir critérios de hierarquia e avaliar a organização da navegação por papel. A escolha tipográfica é uma decisão estética. |

V01, V05 e parte de V08 são oportunidades de composição. V02, V03, V04, V06 e V07 descrevem condições observáveis da interface. As recomendações exigem protótipos e validação humana antes de qualquer implementação.

## Acessibilidade — avaliação inicial WCAG 2.2 AA

A verificação automatizada local usou DOM e estilos computados nas capturas. Não havia axe-core instalado no projeto e nenhuma dependência foi adicionada. Foram procurados controles visíveis sem nome estimado, largura de documento superior ao viewport, alvos menores que 24 × 24 px e contraste de texto sobre fundos sólidos. A estimativa de nomes considera rótulos e atributos comuns. O cálculo de contraste considera cores computadas e fundos sólidos ancestrais, excluindo imagens, gradientes e opacidade parcial. Foram usados os limiares de 4,5:1 para texto comum e 3:1 para texto grande.

Nas 103 capturas não houve largura de documento acima do viewport, nome ausente pela heurística ou contraste insuficiente nas combinações de texto avaliadas pela heurística. Esses resultados não cobrem todos os critérios nem todas as combinações de estados. Os elementos menores que 24 px incluem controles nativos de rádio e links textuais. O rótulo clicável e as exceções de espaçamento precisam ser considerados antes de classificar uma falha de 2.5.8. Os botões de recuperação de lance merecem revisão específica, conforme V03.

Na inspeção por teclado do login, 12 pressões de Tab percorreram marca, vitrine, tema, campos, ações e links do rodapé. O estilo computado do contorno foi sólido, com 2 px nos elementos registrados. As ajudas contextuais foram abertas e a implementação oferece fechamento por Escape. A confirmação de cancelamento mantém o contexto da linha e disponibiliza retorno. A sala usa regiões de status e alerta para feedback e a auditoria expõe detalhes por elementos expansíveis.

| Critérios relacionados | Observação e verificação futura |
| --- | --- |
| 1.3.1, 4.1.2 | Rótulos, títulos e grupos estão presentes. A validação de nomes foi heurística. Verificar a árvore de acessibilidade e leitores de tela em todos os fluxos. |
| 1.4.3, 1.4.11 | Contraste textual amostrado sem falha detectada. Falta avaliar bordas de campos, ícones, indicadores e todos os estados de foco e interação. |
| 1.4.10 | Sem rolagem horizontal do documento nas dimensões verificadas. As faixas da vitrine têm rolagem interna. Validar também zoom de 400% e reflow com conteúdo extremo. |
| 2.1.1, 2.4.3, 2.4.7, 2.4.11 | Foco visível no percurso amostrado. Verificar ordem completa, foco após navegação, recuperação e eventual ocultação em zoom. |
| 2.5.3, 2.5.8 | Rótulos visíveis acompanham os controles. Avaliar área efetiva e espaçamento de alvos pequenos, especialmente V03. |
| 3.3.1, 3.3.2, 3.3.4 | Formulários apresentam instruções e validação, revisão antes da publicação e recuperação financeira. Validar com tecnologia assistiva a identificação de erros e a prevenção de erros financeiros. |
| 4.1.3 | Há regiões de status e alerta. A frequência dos anúncios do cronômetro e das atualizações ao vivo precisa ser avaliada com leitor de tela. |

Não houve teste com leitor de tela, dispositivos físicos, ampliação de texto do sistema ou navegação completa por teclado em todas as rotas. A revisão humana e testes especializados permanecem necessários.

## Restrições técnicas e funcionalidades a preservar

- React, TypeScript e Vite com navegação pela History API e rotas internas tipadas. Preservar links diretos, retorno após login, histórico do navegador e foco de navegação.
- Os contratos OpenAPI e validadores de respostas delimitam os dados aceitos. Fase, valores, resultados e integridade são decisões do servidor. Preservar leitura de estados ausentes, indisponíveis e inconsistentes.
- O WebSocket entrega atualizações e snapshots da sala. Preservar heartbeat, reconexão, indicação de dados desatualizados, atualização manual e confirmação do encerramento.
- Valores são tratados em centavos. Preservar mínimo, incremento, saldo comprometido, estados de envio e bloqueio de operações incertas. A recuperação de depósito e lance deve manter a identidade da tentativa e evitar reenvio automático.
- Papéis e sessão controlam ações. Preservar acesso público à sala, auditoria e comprovante quando disponível, e restrições de licitante e leiloeiro.
- A auditoria apresenta cadeia e âncora de integridade. Preservar pseudônimos por lote, hashes, detalhes técnicos e retenção de dados quando a integridade não puder ser confirmada.
- Imagens passam pelo proxy de mesma origem e têm fallback local. Preservar proporção, texto alternativo e estados de imagem indisponível.
- Tema claro e escuro, preferência persistida, foco visível, rótulos, mensagens textuais de estado e redução de movimento devem continuar disponíveis.

## Preparação para a direção criativa

1. Revisar a galeria por jornada e selecionar as telas de referência para desktop e mobile.
2. Discutir hierarquia da sala e da recuperação financeira com prioridade para V01 a V04.
3. Prototipar a navegação por papel, os componentes existentes e os estados de erro, reconexão e liquidação. Incluir as variantes clara e escura.
4. Validar protótipos com teclado, leitor de tela, zoom, contraste e alvos de toque. Registrar decisões e critérios de aceite antes de implementar.
5. Submeter direção criativa e protótipos à aprovação humana. A implementação da próxima entrega permanece fora do escopo desta auditoria.
