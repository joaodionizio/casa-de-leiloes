# ÁTRIO 2.0.0 — notas de versão

Candidata à publicação. A versão depende de aprovação operacional.

## Novidades

- Vitrine de obras com detalhes e sala de leilão ao vivo, com atualização de
  lances por WebSocket.
- Contas de leiloeiro e licitante, autenticação e sessões revogáveis.
- Carteira com depósitos, reservas e liquidação de lances, além de consulta
  aos resultados do licitante.
- Regras de lance e encerramento com transações e idempotência para proteger
  operações concorrentes. Registros e recibos permitem verificar a integridade
  financeira.
- Interface responsiva nos temas claro e escuro, com navegação por teclado e
  melhorias de acessibilidade.

## Publicação e compatibilidade

A candidata exige a revisão Alembic 0011. O startup aplica as migrations
pendentes. Antes de publicar, seguir o [roteiro de pré-publicação](pre-publicacao.md),
validar a restauração isolada e preservar as chaves históricas de integridade.
O ambiente publicado foi informado na revisão 0007.

As contas demonstrativas existentes devem ser preservadas. O seed é restrito
ao uso local autorizado e deve permanecer desativado na publicação. Os
depósitos da demonstração são operações da aplicação e não representam
movimentação bancária real.

## Riscos conhecidos

O estágio de build mantém 23 achados HIGH em dependências embarcadas do npm.
A imagem de runtime auditada apresentou zero HIGH e zero CRITICAL na base
utilizada. O risco residual requer aceitação operacional e os controles de
isolamento descritos em [seguranca-build.md](seguranca-build.md).
