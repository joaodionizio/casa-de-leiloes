# ÁTRIO 2.0 — Banco de dados e integridade

## Escopo e classificação

Auditoria local sobre a branch `fix/atrio-test-isolation-2026-12`, a partir de
`ef4a4c06c740b786bba650389a171c65627571cf`. O procedimento não usa Render nem
bancos remotos. As restaurações e os planos foram executados em uma instância
PostgreSQL 18 descartável, separada do Compose de desenvolvimento e testes.

| Área | Classificação | Resultado |
| --- | --- | --- |
| 4.1 Modelagem | Adequado com melhoria necessária | Constraints financeiras e FKs existentes preservadas. Registro completo dos modelos no Alembic e alinhamento das constraints de operações, chaves e quotas. |
| 4.2 Concorrência | Adequado | Mantida a ordem lote, carteiras por UUID, histórico e resumo. Depósito serializa a chave antes da carteira. |
| 4.3 Idempotência | Melhoria necessária | Lances aceitam chave opcional e consulta autenticada. Depósitos sem chave continuam compatíveis; retirada exige decisão contratual futura. Diagnóstico local somente leitura. |
| 4.4 Consultas | Melhoria necessária | Índices de participação, vencedor e vencimento; consulta de arremates usa os IDs de participação. Vitrine continua sem paginação por contrato. |
| 4.5 Recuperação | Adequado com limite operacional | Dumps conferidos e restaurados em instância isolada. Migration 0011 aditiva protege operações de lance no downgrade. |
| 4.6 Validação | Evidência local | 90 testes direcionados de concorrência, paridade, idempotência e leitura passaram. Planos e restaurações executados. Resultados do gate definitivo e SHAs constam do relatório de execução local. |

## Schema e transações

O registro completo em `app.schema` permite comparar tipos, nulabilidade, defaults,
PKs, FKs, unicidade e índices com o banco migrado. O teste de paridade compara também
os nomes das CHECKs; as expressões foram conferidas nas migrations e no catálogo
PostgreSQL. Valores monetários permanecem BIGINT em centavos até
9.007.199.254.740.991. Carteiras exigem `0 <= comprometido <= total`.
Lotes vinculam líder, valor e contagem; lances têm PK (lote, sequência), hash
anterior único por lote e formatos de hash e alias. Liquidações têm lote único,
vínculo com o lance vencedor e campos condicionais; comprovantes vinculam lote,
liquidação e lance por FKs compostas. Exclusões financeiras usam RESTRICT.
Sessões usam CASCADE somente para a identidade e expiração/revogação em
TIMESTAMPTZ. Quotas têm chave primária, contador positivo e índice de expiração.
Chaves históricas permanecem identificadas e aceitas; IDs nulos representam
histórico legado. PostgreSQL conserva o instante de TIMESTAMPTZ; a aplicação
normaliza respostas para UTC e lê `clock_timestamp()` após a trava do lote.

Depósito protegido usa inserção única por usuário e chave e atualiza a carteira
na mesma transação. Lance e cancelamento travam o lote antes das carteiras;
liquidação usa a mesma ordem crescente de usuários. O histórico é autenticado
sob a trava do lote antes de alterar as carteiras. O débito e a liberação da
reserva do vencedor ocorrem no mesmo UPDATE. Liquidação única e comprovante são
confirmados juntos. Eventos saem após commit. Limpeza de sessões e quotas usa
lotes limitados com SKIP LOCKED. Os testes controlam a sobreposição de transações
reais; não foi alterado o isolamento padrão.

## Operações e diagnóstico

O cabeçalho opcional `Idempotency-Key` de lance aceita UUID v4. A identidade é
(lote, usuário, chave); o valor integra a comparação. Sob a trava do lote, uma
repetição devolve o lance e a carteira da aceitação original, mesmo após
cancelamento, encerramento ou outro lance. Reutilização com outro valor retorna
409. A operação e a reserva são gravadas na mesma transação. A consulta
`GET /api/lots/{lot_id}/bids/operations/{key}` exige a conta original. O frontend
guarda a tentativa por conta e lote na sessão da aba, permite consultar e reenviar
explicitamente a mesma chave e impede um novo lance enquanto a tentativa está
incerta. A perda da sessão da aba ou da chave exige investigação. Lances
consecutivos legítimos usam chaves novas. Não há repetição automática de POST.
Operações aceitas são retidas sem expurgo automático.

O frontend de depósitos já envia chave e consulta a operação. A API continua
aceitando clientes legados sem chave; testes e chamadas diretas também usam esse
contrato. A migração proposta é inventariar consumidores, acompanhar adoção e
avisar sobre a retirada antes de exigir o cabeçalho em versão autorizada. Chaves
de depósito continuam retidas. Nenhuma alteração incompatível foi aplicada.

Para diagnóstico local, configure `ATRIO_DIAGNOSTIC_DATABASE_URL` com uma URL
PostgreSQL explícita de loopback e execute em `backend`:

```sh
uv run python -m app.financial_audit
uv run python -m app.financial_audit --verify-crypto
```

O segundo comando requer os segredos e IDs históricos corretos. A transação é
READ ONLY e REPEATABLE READ. O relatório verifica reservas de lotes não cancelados
e ainda não liquidados, resumo e último lance, liquidação, comprovante, operações
incompletas e proprietário da operação de lance. A verificação opcional autentica
cadeias e âncoras e separa lotes sem âncora. Diferenças entre saldo e fluxos
observados são informativas: depósitos sem chave, saldos iniciais e ajustes
históricos não foram registrados. Não é possível reconstruir um razão completo.
O comando retorna código 1 para inconsistências estruturais; diferenças históricas
informativas exigem análise humana. Nenhum saldo é corrigido.

## Consultas e índices

O conjunto sintético contém 5.000 usuários, 30.000 lotes, 300.000 lances,
10.000 liquidações e comprovantes, 50.000 sessões e 50.000 quotas. Os dados
servem para planejamento e não representam cadeias assinadas válidas. O fixture
`scripts/db-audit-fixture.sql` exige o banco `atrio_perf`; o comando
`python -m app.query_audit` exige esse nome e URL de loopback. Os planos usam
EXPLAIN ANALYZE com BUFFERS. Tempos abaixo são amostras locais, sensíveis a cache.

| Caminho | Evidência e decisão |
| --- | --- |
| Participação por usuário | Antes: varredura paralela de 300 mil lances, cerca de 9,5 ms. Depois: index only scan de `(bidder_id, lot_id)`, cerca de 0,04 ms. |
| Meus arremates | A condição correlacionada percorria os lotes; a seleção por IDs de lances e vendas usa os índices. Na mesma base, cerca de 47 ms antes e 0,95 ms depois. O índice parcial de vencedor evitou filtrar 10 mil liquidações. |
| Scheduler | Ordenação e varredura dos lotes foram substituídas por leitura de `(ends_at, id)` para não cancelados, com limite. Na consulta simplificada, cerca de 12,3 ms antes e 0,09 ms depois. |
| Sala e participação no lote | PK de lances e índices únicos existentes atendem consultas limitadas; não foi criado índice por alias para lotes com dez lances sintéticos. Lotes com históricos longos exigem nova medição. |
| Lotes do leiloeiro | O índice composto por data foi experimentado e descartado: o plano da consulta completa manteve bitmap e sort. Mantido o índice existente por leiloeiro. |
| Vitrine | A consulta retorna todos os lotes não cancelados; o scan sequencial é esperado. O custo de materialização e ordenação cresce com o catálogo. Paginação depende de evolução do contrato. |
| Sessões e quotas | Índices de expiração foram usados nas leituras limitadas. Carteiras, liquidação e operações usam suas PKs ou chaves únicas. |

O índice de lances por usuário ocupou cerca de 14 MB para 300 mil linhas;
o índice de vencimento ocupou cerca de 1,2 MB para 30 mil lotes. Uma inserção
de 10 mil lances em transação revertida mostrou aumento de registros WAL com o
índice; diferenças de cache e imagens de página impedem comparar tempos de escrita
como benchmark. A verificação ampla de carga permanece na Fase 8.

## Migrations e recuperação

0001 estabelece a base; 0002 cria usuários; 0003 cria lotes; 0004 cria carteiras
e inicializa zeros para usuários existentes; 0005 adiciona lances e estado
genesis; 0006 adiciona cancelamento; 0007 cria liquidações e comprovantes;
0008 cria sessões e quotas; 0009 acrescenta depósitos protegidos e v2; 0010
adiciona IDs de chave opcionais sem reescrever históricos. 0011 cria operações
de lance e índices de leitura. O downgrade 0011 recusa operações existentes.
0009 recusa depósitos e histórico v2; 0010 recusa IDs não legados.
Migrations antigas têm downgrades destrutivos: não executar downgrade abaixo de
0010 em bases com dados. Preferir correção aditiva ou restauração isolada.

Os três arquivos de `~/atrio-backups/fase-1-2026-12-24` passaram em SHA256SUMS.
Os dumps eram 0007: ambos restauraram com `pg_restore --no-owner --no-acl
--exit-on-error` em bancos novos e receberam upgrade até 0011. O dump de
desenvolvimento restaurou 3 usuários, 3 carteiras, 14 lotes, 12 lances, 4
liquidações e 2 comprovantes; o dump de teste estava vazio. A auditoria
estrutural não encontrou divergências. Dois saldos tinham valores históricos
sem fluxos registrados suficientes para reconstrução. Os dumps originais
permaneceram intactos; `globals.sql` não foi aplicado.

Procedimento operacional: confirmar destino e espaço antes de criar um dump
custom com `pg_dump`; gerar SHA-256 e conferir com `shasum -a 256 -c`;
validar o catálogo com `pg_restore --list`. Criar uma instância isolada e um
banco vazio de nome distinto, restaurar com as opções acima e verificar versão
Alembic, contagens, constraints, diagnóstico financeiro e cadeias com as chaves
originais. Conservar as chaves históricas e seus IDs em armazenamento protegido
separado, incluindo o segredo legado. Não aplicar globals em instância
compartilhada. A leitura do catálogo e o checksum não substituem restauração.
Não havia material de chaves históricas autorizado para autenticar os dumps
preservados; a verificação criptográfica desses arquivos permanece pendente.

## Riscos e próximas fases

O catálogo e as listas privadas ainda materializam resultados completos. O gate
criptográfico lê o histórico inteiro sob a trava do lote; medir lotes longos na
Fase 8. Falta registro dos depósitos antigos sem chave e dos saldos iniciais.
Snapshots de resposta de operações não substituem um razão financeiro. A
retenção cresce com o uso e exige política operacional antes de qualquer expurgo.
Migrations com criação de índices podem bloquear escrita em bases grandes;
planejar janela ou procedimento de criação concorrente antes de publicar.
Preservar chaves históricas em backup protegido e testar restauração autorizada.
Não houve acesso a banco remoto, publicação ou início da Fase 5.
