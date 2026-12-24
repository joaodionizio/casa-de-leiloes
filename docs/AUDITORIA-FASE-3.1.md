# ÁTRIO 2.0 — Entrega 3.1

## Escopo e método

Revisão local do HEAD c2ba25c23c9b0ffb0d7f5494cfacb2a6f5a6f36b em 24/12/2026. Foram examinados autenticação, acesso, escrita HTTP, catálogo, lotes, lances, carteira, liquidação, auditoria, sala, clientes React, configuração, imagem, Compose e workflow. A revisão combina leitura do código e testes locais. Não inclui acesso à produção, teste de intrusão externo, inspeção de infraestrutura hospedada ou certificação ASVS.

Referências consultadas

- [OWASP ASVS 5.0.0](https://asvs.owasp.org/) para autenticação, sessão, autorização, validação e proteção de dados.
- [OWASP Top 10 2025](https://top10.owasp.org/) para acesso, configuração, cadeia de fornecimento e erros.
- [OWASP API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/) para autorização por objeto e função, consumo de recursos e integrações.

As referências orientam a análise. A revisão não verifica cada requisito do ASVS. Probabilidades são estimativas qualitativas condicionadas aos cenários descritos. A severidade considera o sistema demonstrativo e explicita quando depende de uso com dados ou valores reais.

## Ativos e fronteiras de confiança

| Ativo | Fluxo | Fronteira e controle |
|---|---|---|
| Conta e sessão | Visitante autentica, navegador recebe cookie, API consulta usuário | Navegador para API. Argon2id, JWT HS256, cookie HttpOnly, Secure em HTTPS, SameSite Lax |
| Lotes e propriedade | Leiloeiro cria e cancela, visitante consulta | API para banco e AIC. Identidade vem da sessão, cancelamento verifica dono, catálogo usa destino fixo |
| Saldo e compromissos | Licitante deposita e oferece lance, serviço liquida para o dono | API para PostgreSQL. Centavos inteiros, transação, locks em ordem, constraints |
| Histórico e comprovante | Serviço grava cadeia e âncora, público consulta projeções | Banco para verificador. SHA-256, HMAC separado, validação de resumo e resultado |
| Eventos de sala | Visitante recebe snapshot e eventos públicos | API para WebSocket. Origem presente validada, fila limitada e timeout |
| Segredos e artefatos | Operador configura aplicação, CI constrói imagem | Ambiente e CI para processo. SecretStr, segredos distintos, lockfiles e usuário sem privilégios |

Atores legítimos incluem visitantes, licitantes, leiloeiros, operadores e o catálogo. Adversários considerados incluem clientes anônimos ou autenticados abusivos, portadores de cookie roubado, operadores com escrita indevida no banco e comprometimento de dependência ou segredo. Acesso ao banco e aos segredos são capacidades diferentes.

### Fluxos e STRIDE

| Fluxo | Ameaça | Controle e lacuna |
|---|---|---|
| Login e cookie | Spoofing e divulgação por roubo ou replay | Argon2id, assinatura e expiração de oito horas. Logout remove cookie sem revogar cópia |
| Escrita HTTP | Tampering e elevação por CSRF ou IDOR | Origem e JSON validados, papel e dono derivados da sessão |
| Lance e liquidação | Tampering e repúdio por concorrência ou repetição | Lock de lote, relógio PostgreSQL, locks ordenados, cadeia e liquidação única. Depósito sem chave de idempotência |
| Consulta e auditoria | Divulgação e repúdio | Projeções públicas omitem IDs privados. Âncora protege campos canônicos com limites em S06 |
| Sala pública | Negação de serviço e falsificação de origem | Fila limitada, timeout e validação de origem fornecida. Sem quota global de conexões |
| Catálogo e SPA | Injeção e divulgação | Host fixo, ID validado, sem redirects, escape React e resolução de arquivos dentro do build |
| Build e inicialização | Elevação e adulteração | Lockfiles, auditorias, Trivy com baseline e permissões de leitura na CI |

## Matriz de riscos

| ID | Classe | Severidade | Probabilidade | Entrega |
|---|---|---|---|---|
| S01 | Contas demo no startup, comportamento confirmado | Alta em ambiente compartilhado | Alta se acessível | 3.2 e 3.7 |
| S02 | Limitação de sessão confirmada | Alta | Média com token roubado | 3.2 |
| S03 | Lacuna de proteção contra tentativas | Alta | Alta em exposição pública sem proteção externa | 3.4 |
| S04 | Risco de consumo de recursos | Alta potencial | Média | 3.4 e 3.6 |
| S05 | Limitação de idempotência financeira | Média | Média | 3.5 |
| S06 | Limite da cobertura criptográfica | Média | Baixa com escrita direta no banco | 3.5 |
| S07 | Enumeração no cadastro | Baixa | Alta | 3.2 |
| S08 | Hardening de navegador e transporte | Média potencial | Média conforme implantação | 3.7 |
| S09 | Rotação e recuperação de segredos | Média potencial | Baixa a média | 3.7 |
| S10 | Origem e capacidade WebSocket | Média potencial | Média | 3.6 |
| S11 | Cadeia de fornecimento e exposição operacional | Média potencial | Baixa a média | 3.7 e 3.8 |
| S12 | Logs e limites de integrações | Média potencial | Média | 3.4 e 3.7 |

## Evidências e remediação proposta

### S01 — Contas de demonstração no startup

Evidência em [start.sh](../backend/scripts/start.sh#L9), [seed.py](../backend/app/seed.py#L47) e [README](../README.md#L23). O script chama o seed em toda inicialização e o seed cria contas ausentes com senha pública, inclusive leiloeiro. O acesso é compartilhado quando essas contas existem e o serviço está acessível. A gravidade aumenta se o ambiente contiver dados reais ou se as contas tiverem privilégios operacionais. Não foi verificada implantação remota.

Papéis e hashes Argon2id são controles existentes. Recomenda-se separar o seed de demonstração por ambiente e definir tratamento de contas existentes. Validar startup sem demo, preservação do ambiente de demonstração autorizado e impossibilidade de login das contas removidas ou desativadas. Priorizar em 3.2 e 3.7.

### S02 — Token copiado continua válido após logout

Evidência em [security.py](../backend/app/security.py#L51), [auth.py](../backend/app/auth.py#L197), [access.py](../backend/app/access.py#L41) e teste test_a_token_copied_before_logout_keeps_working_until_exp em [test_auth_flow.py](../backend/tests/integration/test_auth_flow.py#L400). O logout apaga o cookie do navegador. Um portador de cópia ainda pode usar o token até expirar, se o usuário e o papel continuarem válidos. Impacto em ações permitidas ao usuário.

O algoritmo é fixo, expiração e claims são exigidas e o papel é conferido no banco. Recomenda-se projetar revogação por sessão e política de expiração e rotação. Testar cópia após logout, expiração, mudança de papel e revogação de sessões em paralelo. Entrega 3.2.

### S03 — Tentativas sem limitação na aplicação

Evidência em [auth.py](../backend/app/auth.py#L147) e [security.py](../backend/app/security.py#L25). Login verifica Argon2 a cada tentativa e cadastro calcula hash antes de gravar. Não foi localizado limitador por conta, origem ou global nos handlers ou middleware. Um cliente com acesso pode repetir tentativas, consumir CPU ou testar credenciais reutilizadas. Controles incluem custo Argon2 e resposta genérica no login. Controles de proxy externos não foram verificados.

Recomenda-se limitar tentativas e concorrência, com chave e expiração adequadas e tratamento seguro de IP atrás de proxy. Testar abuso distribuído, usuários legítimos e recuperação sem bloqueio permanente. Entrega 3.4.

### S04 — Entrada e trabalho sem teto global

Evidência em [csrf.py](../backend/app/csrf.py#L118), [lot_room.py](../backend/app/lot_room.py#L313) e [artic.py](../backend/app/artic.py#L211). O middleware não limita bytes do corpo HTTP. O JSON do WebSocket é decodificado antes da validação de campos. O cliente de catálogo limita imagem a 5 MiB, mas a resposta JSON é carregada sem teto explícito. Com acesso e volume suficiente, entradas grandes ou respostas externas anormais podem consumir memória ou trabalho.

Há limites de campos, timeouts de rede e fila por socket. Limites do servidor e proxy podem reduzir a exposição, mas não foram medidos aqui. Recomenda-se definir limites por fluxo e verificar o servidor ASGI. Testar corpos e frames acima do limite e resposta externa excessiva sem esgotar recursos. Entregas 3.4 e 3.6.

### S05 — Repetição de depósito e lance

Evidência em [wallet.py](../backend/app/wallet.py#L161), [bid_routes.py](../backend/app/bid_routes.py#L78) e [bids.py](../backend/app/bids.py#L260). Cada POST de depósito válido soma um valor sob lock. Repetir a requisição após resposta perdida pode somar novamente. O depósito atual é simulado. O lance verifica estado, saldo e líder sob lock, mas não possui chave de operação para reconhecer tentativa anterior. O cliente evita retry automático.

A liquidação usa registro único e verifica estado anterior em [lot_settlement.py](../backend/app/lot_settlement.py#L284). Recomenda-se definir idempotência e reconciliação para operações com resultado ambíguo antes de uso financeiro real. Testar repetição com resposta perdida, concorrência e reutilização de chave com corpo diferente. Entrega 3.5.

### S06 — Cobertura da identidade histórica

Evidência em [bid_integrity.py](../backend/app/bid_integrity.py#L158) e [bids.py](../backend/app/bids.py#L172). O hash inclui o alias e o lote, sem o bidder_id de cada lance. O gate reconcilia a identidade do líder atual com o alias, sem recomputar todos os aliases históricos. Um agente com escrita direta no banco pode alterar o ID de um lance anterior sem mudar seus bytes canônicos. A consulta de participação em [my_wins.py](../backend/app/my_wins.py#L51) usa esse ID. O cenário exige comprometimento de escrita no banco e afeta atribuição histórica. A cadeia, a âncora e a verificação do líder protegem os campos cobertos.

Recomenda-se testar alteração de ID histórico e avaliar validação do vínculo de cada alias com seu ID e impacto na rotação da chave. Preservar compatibilidade com registros existentes. Entrega 3.5.

### S07 — Enumeração no cadastro

Evidência em [auth.py](../backend/app/auth.py#L134). E-mail duplicado retorna 409 com código específico, enquanto cadastro novo retorna 201. Um visitante pode inferir existência de conta. O login usa resposta genérica e hash de referência para e-mail ausente. Impacto de privacidade limitado, ampliado por ausência de quotas.

Recomenda-se avaliar resposta de cadastro e fluxo de confirmação com produto. Testar enumeração e experiência legítima. Entregas 3.2 e 3.4.

### S08 — Cabeçalhos de segurança

Evidência em [main.py](../backend/app/main.py#L120) e [spa.py](../backend/app/spa.py#L53). A aplicação não configura CSP, HSTS ou cabeçalhos gerais de proteção. O proxy pode adicioná-los. O proxy real não foi inspecionado. React escapa texto e não foi encontrado uso de HTML arbitrário nos componentes examinados. URLs externas são construídas pelo backend ou verificadas antes da apresentação.

Recomenda-se validar cabeçalhos no ambiente autorizado e estabelecer CSP compatível com a SPA, proteção de framing e HSTS no terminador TLS. Testar navegação, imagens e WebSockets com a política. Entrega 3.7.

### S09 — Ciclo de vida de segredos

Evidência em [config.py](../backend/app/config.py#L141) e [security.py](../backend/app/security.py#L62). Há validação de tamanho e separação dos segredos JWT, HMAC e pseudônimo. O código usa uma chave por finalidade e não apresenta versões de chave. Rotação direta pode invalidar sessões ou impedir verificação de históricos e aliases. O risco depende de operação ou comprometimento de chave.

Documentar custódia, acesso, rotação, recuperação e impacto sobre histórico antes de alterar chaves. Testar restauração e verificação de registros antigos em ambiente isolado. Entrega 3.7 com revisão de integridade em 3.5.

### S10 — Capacidade da sala pública

Evidência em [lot_room.py](../backend/app/lot_room.py#L106) e [registro da sala](../backend/app/lot_room.py#L366). Origem diferente é recusada quando presente. Clientes sem Origin podem conectar à sala pública. A fila tem capacidade oito e há limite de quatro leituras simultâneas, timeout de silêncio e descarte de consumidores lentos. A quantidade total de conexões e a frequência de pings não têm quota explícita. Sob carga, conexões e tarefas podem consumir recursos. Os eventos publicados são públicos.

Recomenda-se estabelecer limites de conexão e frequência, medir carga e testar clientes lentos, desconexões e origem ausente conforme a política para clientes não navegador. Entrega 3.6.

### S11 — Cadeia de fornecimento e implantação

Evidência em [Dockerfile](../Dockerfile#L1), [compose.yaml](../compose.yaml#L5) e [quality.yml](../.github/workflows/quality.yml#L11). O runtime usa UID 10001, Compose vincula PostgreSQL a loopback e a CI tem permissão de leitura. A imagem usa tags para bases Python e Node, e algumas actions usam tags. O scanner compara achados altos e críticos com baseline. O banco local usa credenciais de desenvolvimento publicadas.

Mudanças de digest ou advisories podem alterar o resultado. A exposição do banco fora do Compose depende da implantação. Recomenda-se avaliar fixação por digest e SHA, revisar baseline de imagens e garantir segregação de bancos e credenciais. Testar build, scans e smoke após atualizações. Entregas 3.7 e 3.8.

### S12 — Tratamento de erros e logs

Evidência em [errors.py](../backend/app/errors.py#L161), [db.py](../backend/app/db.py#L23) e [artic.py](../backend/app/artic.py#L242). Erros de validação omitem entrada e contexto, SQLAlchemy oculta parâmetros e a resposta 500 é genérica. Exceções inesperadas podem chegar ao traceback do servidor, e logs de acesso podem registrar caminhos e query strings. A exposição depende de acesso aos logs e dados recebidos.

Recomenda-se revisar retenção e redação de logs e tratamento de falhas. Testar com valores sintéticos sensíveis e verificar logs e respostas. Entregas 3.4 e 3.7.

## Controles verificados e limites

- Autorização por papel e propriedade em [access.py](../backend/app/access.py#L78), [lot_cancellation.py](../backend/app/lot_cancellation.py#L79), [wallet.py](../backend/app/wallet.py#L218) e [my_wins.py](../backend/app/my_wins.py#L51). Cadastro aceita ambos os papéis por decisão de produto. Isso permite criação pública de leiloeiros e exige revisão se houver processo de aprovação futuro.
- Escritas HTTP exigem origem válida ou Referer na ausência de Origin, e JSON. O código rejeita cabeçalhos duplicados. Não há middleware CORS permissivo em [main.py](../backend/app/main.py#L120). Requisições fora do navegador podem fornecer Origin, portanto autenticação e autorização continuam necessárias.
- Lances bloqueiam lote e carteiras em ordem determinística, usam horário do banco e validam cadeia antes da escrita. Liquidação valida estado e grava débito, crédito e comprovante na mesma transação. Eventos são sinalizados após commit em [bid_routes.py](../backend/app/bid_routes.py#L115).
- SQLAlchemy constrói consultas parametrizadas nos caminhos examinados. O catálogo usa destino fixo, identificadores validados, redirects desabilitados e timeout. O proxy de imagem verifica tipo e assinatura JPEG. O frontend mantém sessão em cookie e valida respostas em runtime.
- O HMAC protege a âncora dos campos canônicos. Comprometimento dos segredos ou alteração de campos fora da cobertura exige controles adicionais.

## Plano de remediação

| Entrega | Trabalho proposto | Critério de aceite |
|---|---|---|
| 3.2 | Tratar contas demo e desenhar revogação, expiração e política de cadastro | Cookie copiado deixa de funcionar após revogação e startup seguro não cria contas demo |
| 3.3 | Revisar matriz de rotas por papel e propriedade | Testes de acesso cruzado e escalada cobrem leitura e escrita |
| 3.4 | Definir limites de tentativas, concorrência, corpo e chamadas externas | Abuso limitado com respostas previsíveis e recuperação |
| 3.5 | Projetar idempotência e reconciliação, testar identidade histórica e cobertura de âncora | Repetições não duplicam efeitos definidos, adulteração de identidade é detectada e liquidação concorrente permanece atômica |
| 3.6 | Medir capacidade de sockets, limites de frames e frequência de mensagens | Testes de origem, carga e desconexão demonstram limites e limpeza |
| 3.7 | Aplicar política de cabeçalhos, cookies, segredos e logs, revisar seed e imagens | Testes de política e rotação aprovados, artefatos reproduzíveis e smoke local verde |
| 3.8 | Executar testes adversariais locais e gate integral em sequência | Evidências por achado, auditorias de dependências, OpenAPI e smoke aprovados |

A ordem proposta antecipa a segregação de contas demo e a proteção de autenticação. Alterações funcionais e de contrato precisam de aprovação na entrega correspondente. Avaliar limites locais antes de introduzir infraestrutura adicional.

## Validação local

O gate VERIFY_E2E=1 bash verify.sh passou no HEAD de referência. Foram aprovados 2.510 testes backend, 234 testes frontend e 376 cenários Playwright convencionais. Os sete real-stack foram ignorados no gate convencional e aprovados na execução separada. O total é 3.127 testes únicos. As suítes usaram o banco descartável local em sequência.

As auditorias npm completa e de produção do frontend e a auditoria da árvore do gerador retornaram zero vulnerabilidades conhecidas. O pip-audit não encontrou vulnerabilidades conhecidas no ambiente instalado. A consulta de advisories depende da data e da disponibilidade dos serviços. O gate incluiu build Docker. O aviso de depreciação do TestClient permaneceu.

### Verificações dos achados

- S01 é demonstrado pelo fluxo de startup, pela constante pública e pela inserção em seed_users. O gate inclui test_seed.py. Nenhum login foi realizado em ambiente remoto.
- S02 possui teste de integração test_a_token_copied_before_logout_keeps_working_until_exp no gate.
- S06 foi verificado em memória com os auxiliares existentes de tests.test_bids_gate. Uma cadeia válida de dois lances foi autenticada, o bidder_id do primeiro lance foi trocado por outro UUID e a autenticação continuou retornando AuthenticatedLot. Nenhum banco foi alterado nessa verificação. O teste futuro deve exigir rejeição dessa alteração.
- S03, S04, S08, S09, S10, S11 e S12 são avaliações estáticas de controles da aplicação e configuração versionada. Não houve teste de carga, inspeção de proxy ou comprovação de exploração em infraestrutura hospedada.
- S05 decorre da semântica de depósito e da ausência de identificador de operação. Os testes de concorrência e liquidação existentes passaram. A simulação de perda de resposta e reconciliação fica para 3.5.
- S07 decorre dos códigos distintos de cadastro novo e duplicado. Os testes de cadastro e login existentes passaram.

## Parecer

GO para encerramento da auditoria 3.1. A exposição de contas demo e o replay de sessão merecem prioridade antes de qualquer uso com dados reais. Não foi confirmada vulnerabilidade crítica no escopo local. As remediações dependem de revisão e autorização das entregas seguintes.

## Atualização do Bloco A

A [política de segurança do Bloco A](SEGURANCA-BLOCO-A.md) registra a
implementação das entregas 3.2–3.4, a matriz de autorização e os riscos
residuais.

| Achado | Estado após o Bloco A | Evidência |
| --- | --- | --- |
| S01 | Remediado no startup e no CLI. Contas preexistentes exigem ação administrativa | start.sh, seed.py, test_settlement_startup_order.py |
| S02 | Remediado por sessões persistidas e revogação por sessão | sessions.py, auth.py, access.py, test_identity_protection.py |
| S03 | Mitigado por quotas compartilhadas e concorrentes | rate_limit.py, test_identity_protection.py |
| S04 | Mitigado para HTTP e respostas da AIC. Frames e conexões seguem em 3.6 | body_limit.py, artic.py, test_api_limits.py |
| S07 | Parcialmente mitigado. Login genérico e quotas. Cadastro mantém 409 por compatibilidade | auth.py, rate_limit.py, test_identity_protection.py |
| S12 | Limite de resposta externa implementado. Revisão geral de logs segue em 3.7 | artic.py, test_api_limits.py |

S05, S06 e S08–S11 mantêm o escopo e as ressalvas da auditoria original.

## Atualização do Bloco B

A [política do Bloco B](SEGURANCA-BLOCO-B.md) registra garantias e limites das
entregas 3.5 e 3.6.

| Achado | Estado após o Bloco B | Evidência |
| --- | --- | --- |
| S04 | Mitigado para HTTP e WebSocket com limites de entrada e trabalho | body_limit.py, lot_room.py, test_lot_room_ws.py |
| S05 | Depósitos com chave têm idempotência persistente e reconciliação. Clientes sem chave e repetição de lances mantêm a limitação anterior | deposit_operations.py, wallet.py, test_deposit_idempotency.py |
| S06 | Lances v2 vinculam identidade histórica. O v1 mantém a limitação original e rotação direta de chave afeta ambos | bid_integrity.py, bids.py, lot_audit.py, test_bids_gate.py |
| S10 | Limites por processo de conexões, mensagens e frequência. Distribuição e origem atrás de proxy seguem como riscos operacionais | lot_room.py, start.sh, test_room_admission.py |

## Atualização do Bloco C

As garantias finais e os riscos residuais estão na
[política do Bloco C](SEGURANCA-BLOCO-C.md) e no
[fechamento da Fase 3](FECHAMENTO-FASE-3.md). S08 recebeu política de headers,
S09 recebeu identificação e retenção de chaves e S12 recebeu sanitização de
erros e logs. S11 passou a fixar ações do workflow por SHA. Permanecem as
limitações operacionais e históricas registradas na matriz de fechamento.
