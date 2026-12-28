# ÁTRIO 2.0 — auditoria cumulativa e integração da candidata

## Escopo e parecer

A revisão cobre o intervalo de `main` até a candidata na branch
`fix/atrio-test-isolation-2026-12`. A base recebida foi `088d153` e a main
observada no remoto foi `c9bb845`. O head da PR #1, `c189575`, é ancestral
da candidata. A PR #1 permanece aberta em rascunho.

A limpeza preserva a arquitetura, as rotas, os contratos OpenAPI, a identidade
visual, as regras financeiras e todas as migrations. O parecer de segurança
mantém 23 achados HIGH no estágio de build sob controles compensatórios.
A aceitação operacional desses riscos e a autorização de publicação continuam
pendentes. Nenhum acesso ao banco publicado, alteração de segredos, merge ou
deploy foi realizado nesta auditoria.

## Investigação cumulativa

O diff desde a main foi examinado por área, com referências estáticas,
inspeção de pontos de registro e validação por execução. O histórico reúne
a separação de rotas e serviços, a proteção de sessões, concorrência e
idempotência, a evolução de auditoria financeira, o redesenho, a observabilidade,
a infraestrutura e os gates. Os commits e o diff da PR preservam a sequência
completa de mudanças.

| Área | Evidência e decisão |
| --- | --- |
| Backend e API | Registro explícito em `app/main.py`, políticas em `access.py`, middlewares, scheduler e callbacks. Preservados os handlers, modelos ORM e funções chamadas por decoradores ou injeção. |
| Financeiro | Transações, travas, chaves de idempotência, cadeia HMAC, recuperação de operações e liquidação cobertos pela suíte PostgreSQL. Nenhuma regra financeira foi removida. |
| Frontend | TypeScript, ESLint, Knip e testes de navegador. Revisados os efeitos de sessão, sala e recuperação. Listeners e timers de sala têm limpeza e as conexões são encerradas pelos controladores. |
| CSS e assets | Revisados imports globais, classes condicionais, temas e estados responsivos. Estilos de estados e acessibilidade foram preservados por uso dinâmico. O bundle não mudou de tamanho na comparação local. |
| SQL e HTTP | Revisados modelos de leitura, índices de 0011 e caminhos de reconciliação. As releituras após respostas incertas preservam a recuperação financeira. Nenhuma redução de consultas foi alegada sem medição. |
| Infraestrutura | Backup antigo do Render substituído por nome e variável independentes do provedor. Mantido o histórico documental. Adicionados ensaio isolado de 0007 a 0011 e exclusões de arquivos privados. |
| Dependências | Lockfiles preservados. Auditorias npm e Python executadas. O npm embarcado na base de build mantém achados descritos em [segurança do build](seguranca-build.md). |

### Classificação dos achados

| Classe | Resultado |
| --- | --- |
| Código morto comprovado | Removido `ACCEPTED_SYNC_FAILED_TEXT`, sem consumidores. Removidos os aliases de tipo `RoomPhase` e `MyLotPhase`, sem uso. |
| Código redundante | Exportações usadas apenas dentro dos respectivos módulos foram tornadas privadas. Validadores continuam executados localmente. |
| Código obsoleto | Script de backup renomeado para `backup-postgres.sh` e documentação operacional atualizada para Neon e Render. Referências históricas identificadas como tais. |
| Dependência não utilizada | Nenhuma remoção comprovada. Ferramentas de teste, geração e build permanecem nas respectivas árvores. |
| Problema de desempenho | Nenhum ganho comprovado nesta limpeza. Medições locais estão abaixo. Índices existentes de 0011 preservados. |
| Complexidade desnecessária | Superfície de exportação reduzida. Fluxos de reconciliação e proteção contra concorrência foram mantidos. |
| Possível falso positivo | Vulture sinalizou parâmetros `cls` de validadores e fixtures, argumentos de eventos SQLAlchemy e fixtures de limpeza. São consumidos por convenção ou produzem efeitos de preparação. Preservados. |
| Compatibilidade, execução dinâmica ou infraestrutura | Migrations, tipos OpenAPI gerados, rotas, modelos, CSS condicional, scripts de diagnóstico e testes de navegador preservados. |

O Knip após a limpeza aponta somente tipos exportados pelo arquivo OpenAPI
gerado. Esses tipos fazem parte da saída do gerador e são preservados.
O Vulture isolado do app apontou dez parâmetros `cls` de validadores. Na suíte,
116 sinalizações foram preservadas por corresponderem a fixtures, argumentos
de callbacks e preparação ou restauração de estado.
Nenhum teste foi removido.

### Arquivos alterados nesta limpeza

- `frontend/src/bidFeedback.ts`, `frontend/src/api/bids.ts` e
  `frontend/src/api/lots.ts` removem a constante e os tipos sem uso.
- `frontend/src/LotArtwork.tsx`, `frontend/src/api/{audit,auth,publicLots,receipt,wallet}.ts`,
  `frontend/src/{lotCancellation,lotDraft,lotRoomSocket}.ts` e
  `frontend/e2e/support/mockApi.ts` limitam exportações internas.
- `scripts/backup-postgres.sh` substitui `scripts/backup-render-postgres.sh`.
  `scripts/rehearse-candidate-migrations.sh` cria uma rede e um banco
  descartáveis para testar a transição da revisão publicada.
- `Dockerfile` e `.github/workflows/quality.yml` desabilitam scripts de
  instalação npm e incluem o ensaio de migrations na CI.
  `.gitignore` e `.dockerignore` protegem backups e credenciais locais.
- `scripts/compare-runtime-local.py` inclui leituras autenticadas de sessão e
  carteira na medição isolada.
- `README.md`, `docs/PRESERVACAO-BANCO-RENDER.md` e
  [operação](operacao.md) distinguem o histórico do procedimento atual.
  Os SBOMs de runtime e build foram regenerados para as imagens locais.
  [Segurança do build](seguranca-build.md) registra os 23 HIGH individualmente.

## Integridade e privacidade

O `git fsck` não reportou objetos inválidos. Os commits revisados não têm
assinaturas verificadas pelo Git local. A varredura Gitleaks do histórico
não encontrou vazamentos. A pasta `.review/` e os backups são ignorados e
não são incluídos no commit. Os manifestos públicos contêm caminhos relativos
e hashes, sem anexar as evidências privadas. Os 24 hashes do manifesto anterior
foram conferidos contra os arquivos locais disponíveis. Isso comprova
correspondência dos arquivos, não a autenticidade de quem os produziu.

Os SBOMs CycloneDX foram verificados quanto a referências pendentes.
Os SBOMs de runtime e build identificam imagens locais arm64. O SBOM do uv
continua sendo o inventário anterior da base fixada por digest. Os lockfiles
foram mantidos e as instalações congeladas foram verificadas.

## Migração da revisão publicada

0008 cria sessões e contadores de requisição. 0009 cria operações de depósito
e permite a versão canônica 2. 0010 adiciona identificadores anuláveis de
chave sem reescrever assinaturas. 0011 cria operações de lance e índices de
leitura. O ensaio com PostgreSQL 18 descartável partiu de 0007, inseriu usuários,
carteira e lote sintéticos e confirmou a preservação dos valores e do estado
de hash selecionados. O ensaio de recuperação também verificou auditoria
criptográfica e o downgrade permitido de 0011. Dados sintéticos não reproduzem
volume, locks ou duração do banco publicado.

O startup aplica as migrations antes do tráfego. Os índices convencionais de
0011 podem bloquear escritas. A janela, o tamanho das tabelas e uma cópia
representativa precisam de avaliação operacional. As restrições de downgrade
protegem operações financeiras e identificadores de chave. O
[roteiro de publicação e recuperação](operacao.md) descreve os passos autorizados.

## Métricas e validação

As contagens comparam `088d153` com a árvore candidata. Linhas físicas incluem
comentários e linhas em branco. A aplicação frontend inclui CSS. Tipos gerados,
scripts e configurações entram em “outros”. Arquivos são os versionados, com
novos arquivos da candidata incluídos.

| Medida | Antes | Depois |
| --- | ---: | ---: |
| Arquivos | 691 | 694 |
| Backend, aplicação, linhas | 8.750 | 8.750 |
| Frontend, aplicação, linhas | 12.284 | 12.279 |
| Migrations, linhas | 790 | 790 |
| Testes backend, linhas | 28.308 | 28.308 |
| Testes frontend, linhas | 10.543 | 10.543 |
| Outros arquivos de código, linhas | 7.917 | 7.989 |
| Python, dependências diretas runtime / dev | 12 / 3 | 12 / 3 |
| Python, entradas transitivas no lock | 34 | 34 |
| Frontend, diretas / transitivas no lock | 16 / 180 | 16 / 180 |
| Gerador OpenAPI, diretas / transitivas no lock | 2 / 31 | 2 / 31 |
| Bundle JS, bytes | 379.136 | 379.136 |
| Bundle CSS, bytes | 68.759 | 68.759 |
| Imagem Docker, bytes | 305.222.429 | 305.222.429 |
| Testes únicos aprovados | 3.236 | 3.236 |

As entradas transitivas incluem variantes opcionais e de plataforma presentes
nos lockfiles. O JS e o CSS mantiveram os mesmos nomes de conteúdo no build.
A contagem de testes reúne 2.579 backend, 242 Node, 408 Playwright convencional
e 7 real-stack. Nenhum teste foi removido.

A cobertura Node dos módulos exercitados foi 91,83% de linhas, 92,98% de
ramificações e 91,03% de funções. Uma execução direcionada de 48 testes
financeiros e de integridade mediu 63% de linhas do backend completo.
Esse valor não representa a cobertura da suíte integral. Axe é exercitado nos
cenários Playwright de acessibilidade.

A auditoria de dependências npm e pip-audit não reportou vulnerabilidades
conhecidas nas árvores de aplicação verificadas. Trivy 0.77.0 encontrou
0 HIGH/CRITICAL no runtime e 23 HIGH, 6 MEDIUM no build. A base do scanner
registrou atualização em 27/12/2026 às 19:05 UTC. O verificador de baseline
passou sem novos HIGH/CRITICAL.

### Medições de execução

O script `scripts/compare-runtime-local.py` usou PostgreSQL 18 descartável,
rede interna, seed sintético, 10 aquecimentos e 100 requisições por rota.
Foram feitas duas rodadas em ordem inversa. Cada rodada reutiliza o mesmo
banco entre as imagens, o que favorece a segunda no startup. Os valores são
amostras locais sem controle de CPU ou carga do host.

| Medida | Antes, rodada 1 / 2 | Depois, rodada 1 / 2 |
| --- | ---: | ---: |
| Startup até health, s | 3,274 / 2,468 | 2,481 / 3,228 |
| /health, mediana / p95, ms | 0,408 / 0,435 · 0,407 / 0,438 | 0,399 / 0,448 · 0,401 / 0,455 |
| /api/lots, mediana / p95, ms | 1,165 / 1,366 · 1,153 / 1,383 | 1,156 / 1,327 · 1,161 / 1,349 |
| /api/me, mediana / p95, ms | 1,227 / 1,287 · 1,256 / 1,358 | 1,226 / 1,331 · 1,224 / 1,276 |
| /api/wallet, mediana / p95, ms | 1,448 / 1,567 · 1,504 / 1,601 | 1,469 / 1,599 · 1,471 / 1,614 |

As variações não sustentam uma afirmação de ganho de desempenho. Uma
execução anterior sob carga de testes de navegador apresentou latências
maiores, reforçando a limitação da medição local.

### Validações

- Ruff, ESLint, TypeScript, build Vite e contratos OpenAPI verificados.
- PostgreSQL local, concorrência, idempotência, auditoria HMAC e migrations
  verificados pela suíte e pelos ensaios isolados.
- Playwright convencional, real-stack e cenários Axe aprovados. Os sete
  cenários real-stack ficam reservados na execução convencional.
- Build Docker, smoke da imagem, backup TLS sintético, checksum e restauração
  isolada aprovados. O ensaio de recuperação verificou a auditoria financeira.
- O primeiro Playwright local foi bloqueado pela sandbox do macOS. A execução
  autorizada com acesso ao Chromium passou. O gate integral foi repetido
  com a mesma permissão.

## Riscos e limites

- O npm do build ainda extrai arquivos com tar afetado. Lockfiles,
  `--ignore-scripts` e executores isolados reduzem a exposição e não corrigem
  a biblioteca. Revisar novos advisories e aceitar formalmente o risco antes
  da publicação.
- A análise de referências não prova ausência de uso externo. Contratos HTTP,
  registros dinâmicos e tipos gerados foram preservados.
- O ambiente local usa arm64. A CI executa em outra arquitetura e deve
  revalidar imagens e vulnerabilidades. O cache de APK e as bases do scanner
  podem alterar resultados entre execuções.
- O teste de backup com TLS usou dados sintéticos. O script passa a URL ao
  processo pg_dump e exige máquina confiável. Não foi executado contra Neon.
- A auditoria não substitui teste de carga, pentest externo ou confirmação
  operacional do snapshot e das chaves históricas.

## Entrega remota

A [PR #5](https://github.com/joaodionizio/casa-de-leiloes/pull/5) consolida
a candidata em rascunho e referencia a PR #1, que permanece aberta.
A primeira execução da CI revelou ausência de configuração de autenticação
na importação usada pelo gerador de contratos. O passo passou a gerar chaves
sintéticas efêmeras, restritas à execução de contratos. A reprodução local
sem chaves herdadas passou. O resultado remoto atualizado consta nos checks
da PR #5. A publicação exige a autorização operacional descrita no roteiro.
