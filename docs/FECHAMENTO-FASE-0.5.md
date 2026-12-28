# Encerramento local da Fase 0.5

## Baseline e escopo

A baseline funcional contém 2.509 testes backend, 234 testes unitários frontend,
376 cenários Playwright convencionais e 7 real-stack, totalizando 3.126 casos
únicos. O gate convencional ignora os sete real-stack, que são executados
separadamente sobre o mesmo banco descartável.

O isolamento de testes, os contratos da aplicação e a configuração efetiva do
ESLint foram preservados nas correções de dependências. O OpenAPI da baseline
foi comparado byte a byte após as atualizações.

## Validação local consolidada

Em 24/12/2026, `VERIFY_E2E=1 bash verify.sh` passou em 186,32 segundos.
Pytest aprovou 2.509 testes, os testes unitários frontend aprovaram 234 e o
Playwright convencional aprovou 376, com os 7 real-stack ignorados nesse
comando. Os sete cenários real-stack foram executados em seguida, sem
concorrência no banco, e passaram em 6,99 segundos. Resultado consolidado de
3.126 testes únicos, sem falhas.

O gate incluiu Ruff lint e format, ESLint, TypeScript, build frontend, build
Docker oficial e verificações de sintaxe. `actionlint` aprovou o workflow.
`npm audit` completo e de produção registraram zero vulnerabilidades.
`pip-audit` não encontrou vulnerabilidades no ambiente instalado. Os scans
Trivy 0.77.0 reconheceram 58 pares altos ou críticos no runtime e 35 no estágio
de build, todos presentes na baseline. O scanner mostrou 227 e 242 ocorrências
totais, respectivamente, na comparação histórica de 0.5.6.3.

O smoke test da imagem verificou PostgreSQL, migrations, seed, health, API e
SPA. Uma interrupção anterior do Docker deixou o arquivo de lock PostgreSQL
inválido. O contêiner foi recriado mantendo seu volume. O banco local voltou
saudável e confirmou 14 lotes no desenvolvimento e migration 0007 no banco
de testes.

O Docker Desktop também falhou com corrupção no banco bbolt do cache BuildKit.
O arquivo `docker/buildkit/cache.db` reproduziu o pânico de verificação no
bloco 1108. O cache foi removido e o BuildKit o recriou no build de validação.
Uma cópia APFS do disco virtual foi preservada durante a recuperação. O banco
de desenvolvimento e o banco de testes foram exportados e restaurados em
bancos isolados, com 14 lotes no primeiro e migration 0007 em ambos.

Warnings observados no Playwright convencional incluíram `ECONNREFUSED` para
o proxy local da API enquanto as suítes usam respostas simuladas. Os testes
passaram. A execução real-stack registrou conflito de `NO_COLOR` com
`FORCE_COLOR` e uma desconexão esperada de WebSocket ao encerrar o caso de
teste. Não houve falhas. A investigação desses avisos continua transferida
para a Fase 8. O banco Render e a execução remota do workflow continuam
pendentes de validação externa autorizada.

## Execução local

Instale Python 3.13, uv, Node 24, Docker com Compose e o Chromium do Playwright.
Na raiz, execute `uv sync --frozen --directory backend` e
`npm ci --prefix frontend`. Instale o Chromium com
`(cd frontend && npx playwright install chromium)`.

O gate `VERIFY_E2E=1 bash verify.sh` inicia o PostgreSQL local e fixa as
URLs de desenvolvimento e teste. Para executar real-stack depois do gate,
exporte as URLs locais descritas no README e execute
`(cd frontend && E2E_REAL_BASE_URL=http://localhost:8765 npm run test:e2e -- real-stack)`.
O launcher valida o destino, recria o schema de teste e aplica migrations e seed.
Não execute pytest e real-stack simultaneamente. O guard recusa destinos remotos,
nomes de banco inesperados e configuração libpq herdada por variáveis PG*.

Após o gate, `bash scripts/smoke-docker-local.sh casa-de-leiloes:verify`
inicia um contêiner temporário na rede Compose, verifica saúde, API, SPA,
migrations, seed e conexão ao banco de testes. O contêiner é removido ao sair.
O script requer a imagem já construída e o PostgreSQL do Compose ativo.

## CI

O workflow Quality checks preserva os gatilhos de push para main e PR para main,
permissão de leitura e cancelamento de execuções superadas. Um único job instala
dependências congeladas, audita npm e Python, instala Chromium e reutiliza
verify.sh com E2E habilitado. Em sequência executa real-stack e smoke Docker.
O gate já constrói a imagem oficial. O estágio frontend é construído com cache
para a análise específica de build.

O npm reprova em severidade alta ou crítica, tanto na árvore completa quanto
na de produção. O pip-audit reprova qualquer vulnerabilidade conhecida no
ambiente instalado. O Trivy compara pares de identificador, pacote e severidade
alta ou crítica com `scripts/security/trivy-baseline.json`, separadamente para
runtime e build. Uma descoberta nova reprova a CI e requer triagem. A baseline
registra riscos existentes, sem dispensar revisão de novas ocorrências.
O banco de advisories da CI é atualizado pelo scanner, portanto novos avisos
podem bloquear o gate mesmo sem mudança no código.

## Auditorias e riscos Docker

Após as atualizações direcionadas de Vite, cross-spawn, OpenTelemetry,
ESLint, TypeScript ESLint, minimatch e semver, npm audit completo e de produção
e pip-audit retornaram zero. A comparação Trivy 0.77.0 da entrega 0.5.6.3
usou o banco de esquema 2 atualizado em 23/12/2026 às 19:14:37 UTC.
Foram 227 ocorrências no runtime, com 58 altas e nenhuma crítica, e 242 no
build, com 34 altas e uma crítica. Ocorrências incluem múltiplos pacotes
binários para o mesmo CVE.

O CVE-2023-45853 afeta MiniZip. O estágio Node usa Debian bookworm e contém
zlib1g, sem binário ou biblioteca MiniZip encontrados na inspeção local.
O Debian registra que o código contrib/minizip não é compilado nesse pacote
bookworm. O zlib de trixie consta como corrigido. O achado permanece no
scanner do build e não foi reproduzido como caminho executável da aplicação.
[Debian Security Tracker](https://security-tracker.debian.org/tracker/CVE-2023-45853).

Os achados altos do runtime se agrupam em

- **util-linux** — CVE-2026-76642, 78408, 78409 e 78410 aparecem em vários
  binários. Envolvem operações privilegiadas de montagem. A aplicação roda
  como UID 10001 e não chama mount ou nsenter. O tracker indica trixie
  vulnerável e correções na linha mais nova. [Tracker](https://security-tracker.debian.org/tracker/CVE-2026-78408).
- **glibc e acl** — CVE-2026-146838 e CVE-2026-54369 envolvem condições
  específicas de locale ou operações privilegiadas de ACL. Não foi identificado
  caminho correspondente nos endpoints. Trixie permanece vulnerável segundo
  o tracker. [glibc](https://security-tracker.debian.org/tracker/CVE-2026-146838),
  [acl](https://security-tracker.debian.org/tracker/CVE-2026-54369).
- **SQLite** — CVE-2026-119373, 119374, 119379, 119586, 154739 e 154740.
  Os avisos envolvem operações específicas do SQLite. A aplicação usa
  PostgreSQL e não expõe consultas SQLite. O tracker mantém trixie vulnerável
  e indica correções em linhas posteriores. [Tracker](https://security-tracker.debian.org/tracker/CVE-2026-119373).
- **dpkg, ncurses, systemd e Perl** — CVE-2026-91094, CVE-2025-69720,
  CVE-2026-16742 e CVE-2026-9538. São componentes de sistema presentes na
  base. A exposição depende de uso local das funções afetadas. O tracker
  registra situações sem atualização de segurança imediata para trixie.
  [dpkg](https://security-tracker.debian.org/tracker/CVE-2026-91094),
  [ncurses](https://security-tracker.debian.org/tracker/CVE-2025-69720),
  [systemd](https://security-tracker.debian.org/tracker/CVE-2026-16742),
  [Perl](https://security-tracker.debian.org/tracker/CVE-2026-9538).
- **Ferramentas Python da base** — o Trivy identifica versões vendorizadas
  de msgpack, urllib3 e setuptools. A aplicação usa seu ambiente virtual
  e não executa pip no atendimento HTTP. A exposição dessas ferramentas
  requer uso adicional dos componentes afetados. O OpenTelemetry da aplicação
  foi atualizado para 1.45.2 e passou no pip-audit.

A triagem avalia os caminhos usados pela aplicação e as condições publicadas.
A avaliação não equivale a uma prova de ausência de exploração. Os digests
das bases observados permaneceram iguais aos da baseline anterior. A revisão
das bases, caches e ferramentas adicionais fica para a Fase 9.

## Pendências transferidas

Na **Fase 8**, investigar a depreciação do TestClient com httpx, chamadas que
escapam das interceptações Playwright e warnings de ambiente, além de ampliar
isolamento, cobertura e desempenho conforme os resultados.

Na **Fase 9**, revisar ferramentas e caches do runtime, reduzir a superfície
de ataque, avaliar atualizações compatíveis das bases e tratar os riscos
residuais classificados acima. Reavaliar os avisos quando os mantenedores
publicarem correções para as versões utilizadas.

O banco Render continua como pendência externa prioritária. Sua situação
depende de validação autorizada em ambiente próprio. A execução local desta
fase não acessou produção. A execução remota do workflow e a relação final
com a PR #1 dependem de publicação e revisão autorizadas.
