# Segurança do estágio de build

A varredura local com Trivy 0.77.0 em linux/arm64 encontrou 22 HIGH em
`tar@7.5.22` e um em `promzard@3.0.1` no npm do Node 24.24.0.
O estágio de build não é copiado para o runtime. A ausência no runtime reduz
a exposição da aplicação publicada e mantém o risco no executor de build.

O `npm ci` extrai pacotes e pode alcançar o código de tar. Arquivos maliciosos
podem causar falhas, consumo de recursos ou escape de diretório conforme o
advisory. A integridade do lockfile verifica os bytes esperados e não garante
que um pacote aprovado seja benigno. A instalação usa `--ignore-scripts`
para reduzir a execução de scripts de ciclo de vida. Isso não corrige a
extração vulnerável. O build executa ferramentas do projeto após a instalação,
portanto exige revisão das mudanças de dependências.

A inicialização interativa do npm não é chamada pelo build. O promzard continua
embarcado e deve ser tratado como exposição condicional. O advisory zstd
indica ausência de impacto no Node 24 com suporte nativo. Os demais cenários
dependem de arquivos ou caminhos especialmente construídos. A lista abaixo
registra cada achado e sua condição. A versão corrigida indicada é a registrada
na varredura, quando disponível.

| Identificador | Condição e efeito | Correção indicada |
| --- | --- | --- |
| [CVE-2026-127109](https://github.com/advisories/GHSA-fc4x-77cm-c82f) | Injeção em nomes de propriedades de templates de inicialização. Exige fluxo de inicialização de pacote. | sem versão informada |
| [CVE-2026-140118](https://github.com/advisories/GHSA-343g-5v7x-x325) | Esgotamento por linkpath profundo na reserva assíncrona. | 8.0.0 |
| [CVE-2026-140119](https://github.com/advisories/GHSA-5qxq-cgm8-6j7r) | Esgotamento por caminho de link profundo na extração assíncrona. | 8.0.0 |
| [CVE-2026-140229](https://github.com/advisories/GHSA-9239-v992-p74f) | Alocação excessiva na descompressão. | 8.0.0 |
| [CVE-2026-140230](https://github.com/advisories/GHSA-xm6h-2993-3ch9) | Amplificação de memória em caminhos de links. | 8.0.0 |
| [CVE-2026-140231](https://github.com/advisories/GHSA-9hmx-4f52-v64x) | Bufferização e filas sem limite durante a descompressão. | 8.0.0 |
| [CVE-2026-140234](https://github.com/advisories/GHSA-wpwg-r92p-fjjh) | Diferenças de nomes com NUL e falhas na extração. | 8.0.0 |
| [CVE-2026-140235](https://github.com/advisories/GHSA-rgjp-p5j7-w36x) | Interpretação divergente de cabeçalhos PAX. | 8.0.0 |
| [CVE-2026-140236](https://github.com/advisories/GHSA-qv2w-fc3h-pm27) | Enquadramento divergente de entradas de metadados. | 8.0.0 |
| [CVE-2026-140238](https://github.com/advisories/GHSA-mpg7-vg3p-wc3m) | Injeção de atributos de entrada em cabeçalhos PAX. | 8.0.0 |
| [CVE-2026-140239](https://github.com/advisories/GHSA-ffhw-4r4q-5cwv) | Injeção de linkpath em cabeçalho PAX global. | 8.0.0 |
| [CVE-2026-140240](https://github.com/advisories/GHSA-7c32-79xj-j3jp) | Esgotamento em estruturas de reserva de caminhos. | 8.0.2 |
| [CVE-2026-140241](https://github.com/advisories/GHSA-72fp-85cc-g945) | Falha com cabeçalho zstd em versões sem suporte nativo. O Node 24 tem suporte nativo. | 8.0.0 |
| [CVE-2026-140242](https://github.com/advisories/GHSA-ph3c-p786-j4rp) | Tamanho PAX não finito e falha em reempacotamento. | 7.5.24 |
| [CVE-2026-140244](https://github.com/advisories/GHSA-mhqm-9wj8-w7r4) | Escape por resolução de links simbólicos aninhados. | 8.0.0 |
| [CVE-2026-140245](https://github.com/advisories/GHSA-jmj2-9c5q-vw73) | Escape por caminho terminado em ponto. | 8.0.0 |
| [CVE-2026-140246](https://github.com/advisories/GHSA-hqgx-p3r3-2cfg) | Escape por divergência de separadores em sistemas não Windows. | 8.0.0 |
| [CVE-2026-140247](https://github.com/advisories/GHSA-gvrf-jx37-rjv5) | Escape por .. após link simbólico no arquivo. | 8.0.0 |
| [CVE-2026-140248](https://github.com/advisories/GHSA-6wwr-g865-f46r) | Escape por destino de link simbólico aninhado. | 8.0.0 |
| [CVE-2026-140249](https://github.com/advisories/GHSA-4pf9-5fpx-xmr6) | Escape por cadeia de links no arquivo. | 8.0.0 |
| [CVE-2026-140250](https://github.com/advisories/GHSA-3wwj-8j6r-q339) | Acesso fora da raiz por cadeia de links. | 8.0.0 |
| [CVE-2026-140251](https://github.com/advisories/GHSA-98v3-7xjr-fg83) | Bloqueio na extração assíncrona por link hierárquico. | 8.0.0 |
| [CVE-2026-140252](https://github.com/advisories/GHSA-25mm-r35j-6hgm) | Extração síncrona pode ficar pendente após falha de entrada. | 8.0.0 |

## Controles e risco residual

- Usar executores efêmeros com privilégio mínimo e sem segredos de produção.
- Fixar bases por digest e instalar a partir dos lockfiles. Revisar alterações
  de lockfile e origens de pacotes antes de executar o build.
- Desabilitar scripts de instalação no Docker e na CI. Build e geração de
  contratos foram verificados com essa opção.
- Reavaliar a versão embarcada do npm e os advisories a cada atualização.
  A troca manual de tar por uma versão principal incompatível pode quebrar
  o npm. Não houve substituição manual de sua árvore interna.
- A aprovação operacional do risco residual continua pendente. Achados novos
  em HIGH ou CRITICAL bloqueiam o gate até análise. A baseline não representa
  uma declaração de ausência de vulnerabilidades.

## Revisão final de compatibilidade em 28/12/2026

A revisão consultou os metadados publicados do npm e ensaiou a atualização em
um contêiner descartável do estágio de build. A base Node 24.24.0 traz npm
11.21.3, tar 7.5.22 e promzard 3.0.1. O npm 12.2.3 declara suporte à versão
do Node usada e, no ensaio, resolveu tar 7.5.22 e promzard 4.0.0. O segundo
permanece no intervalo do advisory de promzard. A atualização ensaiada não
elimina os achados relevantes. Não foi incorporada ao artefato.

O tar 7.5.24 está publicado e corrige um dos 22 achados de tar. Os demais
pedem tar 8. A árvore do npm ensaiado continua em tar 7.5.22. A substituição
manual da dependência interna não tem garantia de compatibilidade. A discussão
[do npm sobre tar 8](https://github.com/npm/cli/issues/10404) e a
[discussão da imagem oficial Node](https://github.com/nodejs/docker-node/issues/2386)
registram o contexto de atualização. O
[advisory de promzard](https://github.com/advisories/GHSA-fc4x-77cm-c82f)
não informa versão corrigida. Os 23 registros e os controles compensatórios
acima permanecem válidos para a imagem candidata auditada.

A aceitação formal do risco de build é necessária antes da publicação. Uma nova
imagem base ou base de advisories exige nova varredura e comparação. Os
controles de isolamento reduzem exposição e impacto, sem corrigir os pacotes.
