# ÁTRIO 2.0 — Fase 9: relatório da candidata

## Parecer

**GO técnico para a candidata local.** O gate local passou. **NO-GO para publicação neste ciclo:** a aprovação operacional, a aceitação dos riscos de build e as verificações do ambiente de destino permanecem pendentes. Nenhum push, merge, deploy ou acesso a produção ou Render foi realizado.

Baseline: branch `fix/atrio-test-isolation-2026-12`, commit `82ecac5`, 3.236 testes únicos aprovados na Fase 8. O redesign aprovado foi preservado.

## Alterações

- Bases Node, Python e uv fixadas por digest de índice OCI. Node e Python passaram a Alpine; atualizações disponíveis de APK são aplicadas no build. O uv é montado durante a instalação e não integra o runtime. O pip e o ensurepip foram removidos do ambiente final.
- O contexto Docker exclui diretórios de revisão e configuração local. O runtime continua usando usuário sem privilégios e o lock Python permanece congelado.
- No mobile, o papel e a saída permanecem no cabeçalho compacto. O botão da conta expande o e-mail completo por toque ou teclado; Escape fecha a expansão. A navegação mantém sua linha e deixa de existir a terceira linha da conta. Desktop conserva a identificação existente.
- Capturas locais da sala com dados simulados: [320 px](../../.review/atrio-fase-9/validacao/mobile-320-conta.png), [320 px com e-mail](../../.review/atrio-fase-9/validacao/mobile-320-email.png), [390 px](../../.review/atrio-fase-9/validacao/mobile-390-conta.png) e [390 px com e-mail](../../.review/atrio-fase-9/validacao/mobile-390-email.png).
- O workflow passou a ensaiar recuperação em PostgreSQL descartável. Foram acrescentados scripts locais para recuperação e comparação de imagens.

## Segurança das imagens

Trivy 0.77.0 baixou a base em 28/12/2026 às 01:56 UTC. O arquivo de metadados informou `UpdatedAt=2026-12-27T19:05:59Z` e `DownloadedAt=2026-12-28T01:56:19Z`. As varreduras finais usaram essa mesma base, sem filtros de severidade na coleta. Arquitetura local: linux/arm64.

| Escopo | Antes, nova varredura da base anterior | Candidata |
| --- | --- | --- |
| Runtime | 58 HIGH, 0 CRITICAL | 0 HIGH, 0 CRITICAL |
| Build | 34 HIGH, 1 CRITICAL | 23 HIGH, 0 CRITICAL |

A fase anterior registrou os mesmos totais da coluna anterior. A comparação usa achados por pacote e alvo, não quantidade de CVEs únicos. O build final ainda tem 6 MEDIUM. A ausência de achados no runtime é o resultado do scanner para esta imagem e base; não comprova ausência de falhas.

### Aplicabilidade e remediação

Os [achados iniciais removidos](achados-iniciais-remediados.json) registram individualmente o CVE de MiniZip e os cinco achados do pip embarcado, com versões e links dos fornecedores.

- **CVE-2023-45853:** o [registro CVE](https://www.cve.org/CVERecord?id=CVE-2023-45853) descreve overflow em MiniZip ao criar ZIP. O [Debian Security Tracker](https://security-tracker.debian.org/tracker/CVE-2023-45853) registra a correção na origem zlib a partir de `1:1.3.dfsg-2` e observa que a compilação de bookworm não produz o binário MiniZip afetado. A base antiga reportava `zlib1g` no build. O aplicativo não usa MiniZip; a troca da base removeu o achado da candidata. A análise não presume que qualquer uso de zlib invoque MiniZip.
- **Runtime Debian avaliado:** 53 HIGH em `acl`, `dpkg`, `glibc`, `ncurses`, `perl`, `sqlite3`, `systemd` e `util-linux`. Os registros individuais e o estado Debian estão em [avaliacao-debian.json](avaliacao-debian.json). A distribuição os marcava abertos sem versão corrigida na saída Trivy. Ferramentas administrativas não são chamadas pela aplicação; bibliotecas de sistema podem participar indiretamente da execução. SQLite não é o banco da aplicação. A alternativa Alpine reduziu essa superfície e foi validada localmente.
- **Dependências Python embarcadas no pip:** a primeira varredura apontou cinco HIGH em msgpack, setuptools e urllib3, presentes no pip da imagem base. A retirada de pip/ensurepip do runtime eliminou esses achados; a aplicação usa o ambiente instalado por uv.
- **Correções Alpine:** antes de atualizar os pacotes, a alternativa de runtime apontou `CVE-2026-124747` em busybox, busybox-binsh e ssl_client e `CVE-2026-119586` em sqlite-libs. O [índice de segurança Alpine 3.25](https://secdb.alpinelinux.org/v3.25/main.json) registra as correções em busybox `1.38.0-r12` e sqlite `3.54.1-r1`. A atualização APK removeu os quatro achados na varredura final. Arquivos removidos do pip podem permanecer em camadas anteriores da imagem base; não estão disponíveis no sistema de arquivos final.
- **Build residual:** 22 HIGH de `tar` 7.5.22 no npm embarcado e um de `promzard` 3.0.1. O [registro individual](achados-imagens.json) inclui links de advisories, intervalos e primeiras versões corrigidas. Para tar, 20 exigem 8.0.0, um exige 8.0.2 e um indica 7.5.24. O advisory de promzard não informa versão corrigida. A atualização do npm consultada ainda usa tar 7.5.22; trocar manualmente a dependência interna por uma versão maior pode quebrar o npm. O build instala o lockfile com `npm ci`, fora do runtime. Promzard é usado na inicialização interativa de pacotes, fluxo não executado aqui. A extração de dependências pelo npm continua sendo uma superfície de build. Restringir acesso e segredos do executor, preservar integridades do lockfile e acompanhar atualizações do npm.
- A baseline de Trivy não foi alterada. O verificador original passou com 0 achados HIGH/CRITICAL no runtime e 23 no build. O registro mantém todos os achados visíveis. Reavaliar cada atualização do scanner, da base ou do npm.

Os SBOMs CycloneDX estão em [runtime](sbom/runtime.cdx.json) e [build](sbom/build.cdx.json). Os IDs das imagens locais são `sha256:1dd2db7488594e8b13cb00460fbea7b315b805c6718ba0e4ee43f7ea6c2a870b` (runtime) e `sha256:16dd4831c4be8d147acfb998fedb7b9b4ddf5c659c3246ac9789b8feb442b2be` (build). São identificadores locais da varredura, não digests de uma publicação em registry.

A imagem de origem do uv também foi inventariada pelo [SBOM](sbom/uv.cdx.json). O Trivy não reportou HIGH ou CRITICAL nos binários uv e uvx; somente `/uv` é montado no build.

## Revisão da aplicação

- Autenticação e autorização: JWT HS256 com claims obrigatórias, sessão persistida e revogável, papel confirmado no banco e políticas explícitas por rota. Senhas com Argon2id. Cookie HttpOnly, SameSite=Lax e Secure com prefixo `__Host-` em HTTPS.
- CSRF: escritas JSON exigem Origin exata ou Referer válido; CORS permissivo não está habilitado. CSP de mesma origem, cabeçalhos de proteção e política específica para Swagger. O CDN do Swagger continua sendo uma dependência externa.
- Quotas persistidas no PostgreSQL, com falha fechada; a identidade usa o peer, sem confiar em headers encaminhados. WebSocket valida origem quando presente, limita conexões, fila e tamanho. O limite de corpo HTTP é aplicado antes do JSON.
- Configuração valida segredos e separa chaves de integridade. Logs usam templates de rota e categorias; SQLAlchemy oculta parâmetros, e tracing não registra corpos ou credenciais.
- Operações financeiras usam transações, travas, chaves de idempotência e verificações HMAC com comparação de tempo constante. A revisão e os testes incluem concorrência, adulteração e rotação de chaves. A recuperação preserva restrições de downgrade. A revisão não substitui um pentest externo.
- Actions fixadas por SHA, checkout sem persistir credenciais, permissões de leitura e lockfiles congelados. A execução remota da CI e a configuração real de proxy e segredos ficam pendentes.

## Validação

| Verificação | Resultado |
| --- | --- |
| Backend PostgreSQL local | 2.579 aprovados |
| Frontend Node | 242 aprovados; lint, tipos e build aprovados |
| Playwright convencional | 408 aprovados; 7 reservados à pilha real |
| Playwright real-stack | 7 aprovados |
| Total único | 3.236 |
| Acessibilidade e responsividade | Axe WCAG 2.2 AA, teclado, temas e viewports nos testes Playwright |
| Docker | Build das duas imagens e smoke aprovados |
| OpenAPI | Contratos e teste do gerador aprovados |
| npm | Frontend completo, runtime e gerador: zero vulnerabilidades reportadas |
| Python | pip-audit: nenhuma vulnerabilidade conhecida reportada |
| Backup e restauração | PostgreSQL descartável, checksum, contagens, auditoria HMAC e migration 0011 aprovados |
| Backend na imagem Alpine | 2.579 aprovados em PostgreSQL isolado; repetição da mesma suíte, fora do total único |

## Operação e riscos

Consultar o [roteiro operacional e checklist](operacao.md). A base Alpine usa musl; a compatibilidade foi exercitada por build, smoke, recuperação e suíte backend na imagem de teste.

### Comparação local de infraestrutura

Em rede Docker interna, com o mesmo PostgreSQL descartável, foram feitas 100 requisições por rota após 10 de aquecimento. A medição ocorreu dentro de cada contêiner, em sequência.

| Medida | Debian slim | Alpine |
| --- | ---: | ---: |
| Imagem runtime, bytes | 461.735.839 | 305.222.588 |
| Startup até health, segundos | 2,353 | 3,254 |
| /health, mediana / p95 em ms | 0,372 / 0,444 | 0,399 / 0,544 |
| /api/lots, mediana / p95 em ms | 1,194 / 3,214 | 1,237 / 1,499 |

A imagem ficou cerca de 34% menor. Startup foi medido uma vez por base e inclui migration e seed; o segundo contêiner encontrou o banco já inicializado. A medição antecedeu o último ajuste de CSS do cabeçalho. As latências são amostras locais sequenciais e variam com carga e cache. Não permitem estimar capacidade em produção. O procedimento está em `scripts/compare-runtime-local.py`.

A saúde do processo em `/health` não prova conectividade do banco. A publicação exige validar leitura da API, TLS, proxy, WebSocket, segredos e backup no destino. A quota pode concentrar clientes atrás do mesmo proxy. A política de retenção de logs e a recuperação de chaves históricas dependem do operador. Testes locais não medem capacidade real nem validam leitores de tela em dispositivos físicos.

## Evidências e commits

Evidências locais: `.review/atrio-fase-9/validacao/`. O [manifesto](evidencias.json) registra hashes dos arquivos selecionados. A pasta de revisão permanece ignorada pelo Git, como nas fases anteriores. Os SBOMs e registros de achados desta candidata estão versionados em `docs/atrio-2.0-rc/`.

Commits temáticos: `0f876b6` (imagens e revisão de achados), `1ac34a8` (cabeçalho mobile), `9b1bee7` (recuperação e comparação), `ffbf2b1` (limites do painel mobile) e `3bbf1a1` (auditoria após restauração e medição interna). O commit documental encerra os entregáveis.
