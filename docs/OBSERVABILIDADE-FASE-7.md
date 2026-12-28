# ÁTRIO 2.0 — Observabilidade local

A aplicação instrumenta HTTP, conexões WebSocket e operações de lance, depósito e
liquidação com OpenTelemetry. O middleware aceita um `traceparent` W3C versão
00 válido e devolve o contexto da requisição no cabeçalho de resposta. Valores
inválidos, duplicados ou com IDs nulos são ignorados. Os serviços financeiros
criam spans filhos quando chamados dentro de uma requisição. A liquidação executada
pelo scheduler cria seu próprio span.
O término de um span de serviço indica o retorno da função instrumentada.
Lances e depósitos podem ser recusados ou ter o commit realizado depois desse
retorno; o span isolado não confirma uma movimentação financeira.

## Leitura dos sinais

O exporter local escreve uma linha por span em `app.observability`, com nome,
trace ID, span ID, parent ID, duração e estado. Um cliente pode fornecer um
`traceparent` com flag de amostragem 00; nesse caso o trace não é exportado.
O cabeçalho de resposta permite correlacionar a requisição com os logs.

A cada 60 segundos de atividade, a aplicação registra métricas acumuladas do
processo: `http.requests`, `http.duration`, `websocket.connections` e
`settlement.cycles`. As dimensões HTTP são método, template de rota e classe de
status. O histograma usa segundos e limites de 0,005; 0,01; 0,025; 0,05; 0,1;
0,25; 0,5; 1; 2,5 e 5. Os buckets incluem o intervalo acima do último limite.
Os contadores reiniciam com o processo. O scheduler também verifica o intervalo
de emissão quando não há tráfego HTTP.

Os nomes dos spans são constantes ou templates de rota. A instrumentação não
exporta corpos, query strings, SQL, cookies, tokens, mensagens de exceção,
identificadores financeiros ou valores de transações. O logging existente
continua sujeito às suas próprias políticas de redação.

## Limites operacionais

A saída é local por logs; não há endpoint público de métricas nem coletor remoto
configurado. Retenção, acesso aos logs, agregação entre processos, alertas e
exportação para infraestrutura hospedada exigem configuração operacional futura.
Os sinais não substituem a auditoria criptográfica ou a confirmação transacional.
