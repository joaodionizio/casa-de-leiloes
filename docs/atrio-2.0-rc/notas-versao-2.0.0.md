# ÁTRIO 2.0.0 — notas de versão

Versão publicada em 28/12/2026. Merge `3e0762c`, CI da main aprovada e deploy Render ativo. [Evidências da publicação](publicacao-2.0.0.md).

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

A versão usa a revisão Alembic 0011, confirmada em produção após atualização
0007 → 0011. O backup independente foi restaurado e ensaiado isoladamente;
os sete registros preexistentes no Neon foram preservados. O startup aplica
migrations pendentes. Para futuras atualizações, siga o [roteiro operacional](operacao.md)
e preserve as chaves históricas de integridade.

As contas demonstrativas existentes devem ser preservadas. O seed é restrito
ao uso local autorizado e deve permanecer desativado na publicação. Os
depósitos da demonstração são operações da aplicação e não representam
movimentação bancária real.

## Riscos conhecidos

O estágio de build mantém 23 achados HIGH em dependências embarcadas do npm.
A imagem de runtime auditada apresentou zero HIGH e zero CRITICAL na base
utilizada. O risco residual continua documentado e exige acompanhamento dos controles de
isolamento descritos em [seguranca-build.md](seguranca-build.md). A autorização
de publicação não estabelece comprovação de eliminação ou aceite formal separado de cada achado.
