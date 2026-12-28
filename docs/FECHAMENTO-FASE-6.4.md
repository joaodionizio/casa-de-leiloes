# ÁTRIO 2.0 — Refinamento visual da Fase 6.4

## Entregas

- A Vitrine suaviza as quatro bordas da imagem em destaque, respeita a proporção da obra e amplia sua presença no celular. Os controles dos carrosséis ficam visíveis quando há conteúdo adicional.
- A sala reúne os valores de lance, compacta os estados operacionais e destaca a consulta de operações incertas. O formulário esclarece que o reconhecimento do formato depende de confirmação financeira pelo servidor.
- A Carteira destaca o saldo disponível, agrupa os valores complementares e apresenta ações distintas para consultar e reenviar depósitos incertos.
- Meus arremates e Meus lotes valorizam obras, estados e valores. A criação de lote tem uma ação visível, um indicador das etapas reais e uma revisão agrupada antes da publicação.
- Login e cadastro incorporam a identidade ÁTRIO. Comprovante e auditoria recebem hierarquia visual e tratamento para identificadores extensos.
- Bordas, raios e espaçamentos compartilhados foram refinados. Cabeçalho e rodapé foram compactados no mobile, mantendo os controles acessíveis.

## Validação local

| Verificação | Resultado |
| --- | --- |
| Ruff, ESLint, TypeScript e build Vite | Aprovados |
| Pytest com PostgreSQL local | 2.564 aprovados, um aviso de depreciação |
| Node test | 242 aprovados |
| Playwright convencional | 399 aprovados, sete real-stack ignorados nesta execução |
| Real-stack separado | Sete aprovados |
| Axe e responsividade | Aprovados nos cenários automatizados, incluindo os novos controles de navegação e o destaque nos dois temas |
| Docker build e smoke | Aprovados, com health, API, SPA, migrations e seed no banco de teste |

O total sem duplicação é de **3.212 testes únicos**, quatro acima da baseline de 3.208. O gate utilizou `VERIFY_E2E=1 CI=1 bash verify.sh`. Os sete cenários real-stack foram executados separadamente com `E2E_REAL_BASE_URL=http://127.0.0.1:8765` e URLs explícitas dos bancos locais. O smoke utilizou `bash scripts/smoke-docker-local.sh casa-de-leiloes:verify`.

## Evidências visuais

Foram produzidas 60 capturas completas após o refinamento e 60 referências do HEAD `1c260cc`. A galeria compara cada par em desktop 1440 × 900 e mobile 390 × 844, nos temas claro e escuro. O PDF compacto reúne 19 comparações selecionadas em 20 páginas, incluindo recortes da Vitrine, sala, carteira, gestão, autenticação e documentos.

As evidências estão no diretório local de artefatos `atrio-fase-6.4-refinamento`. A galeria e o PDF foram conferidos em Chromium e por renderização das páginas do PDF.

## Limites e preservação

O backend e os contratos permaneceram inalterados. Os controladores de autenticação, autorização, WebSocket, idempotência, recuperação financeira e liquidação foram preservados. As capturas usam dados demonstrativos com API e WebSocket simulados localmente. Os testes real-stack utilizaram PostgreSQL local de teste.

A análise automatizada de acessibilidade cobre as regras aplicáveis nos cenários executados. A revisão com leitores de tela e dispositivos físicos continua relevante. Não houve push, merge, deploy ou acesso à produção. A Fase 7 não foi iniciada.
