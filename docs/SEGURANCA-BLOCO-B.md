# ÁTRIO 2.0 — Segurança do Bloco B

Esta entrega cobre 3.5 e 3.6. As políticas do [Bloco A](SEGURANCA-BLOCO-A.md)
continuam válidas. Os depósitos são simulados e os valores são inteiros em
centavos. A implantação e a rotação operacional de segredos exigem revisão
separada.

## Depósitos e reconciliação

`POST /api/wallet/deposit` aceita o cabeçalho opcional `Idempotency-Key` no
formato UUID v4 minúsculo, com 36 caracteres. A chave identifica uma intenção
de depósito da conta autenticada. O corpo normalizado é o inteiro
`amount_cents`, validado pelo contrato existente. A tabela exclusiva de
depósitos usa a chave primária composta `(user_id, key)`. A mesma chave de
outra conta identifica uma operação independente.

A inserção com `ON CONFLICT DO NOTHING` serializa concorrentes na chave única
do PostgreSQL. Em READ COMMITTED, a leitura seguinte observa a operação que
confirmou. Uma repetição com o mesmo valor devolve o saldo da confirmação
original. Valor diferente retorna 409. Chave inválida retorna 400. A reserva,
a trava da carteira, a soma e o resultado são confirmados na mesma transação.
Recusas e exceções fazem rollback. A ordem é reserva da chave e depois
carteira. O depósito nunca trava lotes. Os lances mantêm sua ordem de lote
e carteiras por identificador. Os limitadores do Bloco A confirmam antes da
transação financeira.

Uma resposta perdida após o commit pode ser recuperada com
`GET /api/wallet/deposits/{key}`, autenticado como dono. A resposta contém
`amount_cents` e o saldo histórico confirmado. Um 404 pode indicar que a
transação ainda não confirmou. Reenviar explicitamente a mesma chave e valor
continua seguro. A leitura de saldo atual não comprova um depósito individual.
A chave e o resultado são retidos indefinidamente, sem TTL ou limpeza automática.
Qualquer futura política de arquivamento deve preservar a rejeição de replay.

A interface gera uma chave por intenção, impede envios simultâneos por conta
e guarda intenções inconclusivas em memória e no sessionStorage da aba.
A reconciliação verifica o valor retornado. Um novo POST só ocorre por ação
explícita e reutiliza a chave. Após confirmação, a interface atualiza o saldo
atual. Fechar a aba, limpar o armazenamento ou bloquear sessionStorage pode
perder a chave no cliente. Nessa situação, a confirmação exige investigação
operacional antes de repetir a intenção. O servidor mantém o registro.

Clientes antigos podem continuar enviando depósitos sem cabeçalho. Esses
pedidos mantêm a semântica anterior e não têm proteção contra replay. A
transição deve atualizar os clientes e avaliar a exigência futura do cabeçalho
em uma entrega contratual própria. O endpoint de lance mantém as regras
financeiras e os locks existentes. Ele não oferece chave de idempotência para
reconhecer uma resposta de lance perdida. Consulte o estado antes de repetir.

## Integridade criptográfica

O JSON canônico usa UTF-8, chaves ordenadas, separadores sem espaços e
timestamps UTC com seis casas decimais e sufixo Z. O v1 contém
`amount_cents`, `bidder_alias`, `lot_id`, `previous_hash`, `sequence`,
`timestamp` e `v`. O v2 acrescenta `identity_commitment` e usa `v=2`.
O compromisso é HMAC-SHA-256 de um JSON canônico com `domain` igual a
`atrio.bid.identity.v2`, `lot_id`, `sequence` e `user_id`, usando
`AUDIT_HMAC_SECRET`. O UUID privado não é publicado. A cadeia SHA-256
encadeia os hashes canônicos e a âncora HMAC v1 autentica lote, contagem e hash
final. O verificador reconstrói o compromisso a partir do ID privado persistido
antes de verificar a cadeia. Lances e liquidação usam o mesmo gate. A auditoria
pública fornece o compromisso opaco para recomputar o hash v2.

Registros v1 permanecem intactos e seus hashes e comprovantes continuam
verificáveis. Um lote ativo pode conter um prefixo v1 seguido de lances v2.
O v1 cobre o alias persistido, mas não autentica o ID privado de cada
participante histórico. O vínculo operacional do líder continua verificado.
A garantia adicional se aplica somente ao v2. A cadeia pública permite
verificar coerência de bytes. A autenticidade da âncora depende do segredo do
servidor. A rotação direta de AUDIT_HMAC_SECRET impede a verificação de
históricos e compromissos anteriores. Rotação com identificação e retenção
de chaves requer projeto operacional próprio.

A resposta de auditoria v1 mantém seus campos anteriores. No v2 há um campo
adicional e uma nova versão canônica. Atualize os consumidores de auditoria
para aceitar ambas as versões antes de habilitar escritores v2. Clientes
antigos com validadores estritos podem rejeitar a auditoria de lotes com v2.
Os demais contratos de sala e comprovantes mantêm seus formatos.

## WebSocket

A sala pública mantém a validação de Origin quando presente. Clientes sem
Origin continuam permitidos. A origem de quota é o peer ASGI, com
`--no-proxy-headers` no startup. Um proxy pode concentrar vários clientes
na mesma quota. Cabeçalhos encaminhados arbitrários não alteram a origem.

| Controle | Limite por processo |
| --- | --- |
| Conexões admitidas, incluindo inscrições pendentes | 256 |
| Conexões por peer | 32 |
| Conexões por sala | 128 |
| Novas conexões admitidas | 600/min no processo e 60/min por peer |
| Peers rastreados na janela | 2048 |
| Mensagem recebida | 1024 bytes UTF-8 |
| Comandos por socket | 5 em 10 segundos |
| Fila de saída | 8 eventos |
| Fila de entrada do Uvicorn | 4 mensagens |
| Timeout de transporte e silêncio | 10 s e 60 s |
| Leituras simultâneas da sala | 4 |

Os contadores são locais ao processo e usam relógio monotônico. Não há quota
distribuída entre réplicas. A janela móvel limita entradas aceitas. A fila
limitada e o tamanho máximo do histórico público de sala de 50 lances limitam
memória por conexão. O servidor encerra mensagens binárias com 1003, tamanho
excessivo com 1009, comandos inválidos ou excesso com 1008 e saturação com
1013 antes da aceitação. Consumidores lentos e silêncio encerram com 1011.
Os comandos continuam sendo pings JSON com IDs consecutivos. Reconexões
legítimas recuperam um snapshot confirmado. Eventos de lance são publicados
após commit. Fechamento e cancelamento preservam o protocolo existente.

A liberação ocorre no bloco de limpeza inclusive em cancelamento. Leituras
SQL já iniciadas mantêm sua quota de trabalho até terminarem. Limites de
borda e proteção contra saturação distribuída permanecem necessários conforme
a implantação. Não há broker para propagação entre processos, portanto a
publicação em tempo real permanece local ao processo. A API recupera o estado
confirmado após reconexão.

## Migration 0009 e rollback

O upgrade cria `deposit_operations` e permite versões canônicas 1 e 2 na
restrição de bids. Não modifica registros históricos. O downgrade para 0008
recusa quando há operações de depósito persistidas ou lances v2. Sem esses
dados, restaura a restrição v1 e remove apenas a tabela vazia. Teste em banco
local descartável antes de qualquer operação. Para sistemas com dados novos,
preserve a migration e reverta apenas para uma versão de aplicação que leia
v1 e v2 e respeite as chaves. Não apague operações ou reescreva hashes para
forçar rollback. Faça backup consistente e valide a restauração em ambiente
isolado. Nenhuma migration em produção foi executada nesta entrega.

## Evidências automatizadas

Os testes de integração em PostgreSQL cobrem replay, conflito, concorrência,
isolamento, rollback, reconciliação e proteção do downgrade. Os testes de
integridade cobrem alteração de identidade, valores e cadeia, versões mistas
e liquidação com comprovante. Os testes de sala cobrem origem, filas lentas,
desconexões, mensagens inválidas, limites e liberação de recursos. Os testes
do frontend verificam ciclo de chave e reenvio explícito. O gate completo e as
auditorias são registrados no relatório consolidado da entrega.
