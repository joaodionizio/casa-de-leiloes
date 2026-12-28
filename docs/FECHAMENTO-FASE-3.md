# ÁTRIO 2.0 — Fechamento local da Fase 3

## Escopo e arquitetura

A auditoria [3.1](AUDITORIA-FASE-3.1.md) orientou as entregas 3.2–3.8. Os controles e limites estão descritos nas políticas dos [blocos A](SEGURANCA-BLOCO-A.md), [B](SEGURANCA-BLOCO-B.md) e [C](SEGURANCA-BLOCO-C.md). O sistema mantém PostgreSQL como autoridade temporal e de persistência. Sessões são revogáveis, permissões derivam da identidade atual e quotas HTTP são compartilhadas pelo banco. Lances, reservas, depósitos protegidos e liquidação usam transações e a ordem de locks existente. Valores permanecem inteiros em centavos. Eventos de sala são publicados após commit. A sala pública tem limites de recursos por processo.

O Bloco C acrescenta headers de navegador, política de logs e identificação de chaves de auditoria com retenção. A entrega 3.8 consolida os testes adversariais e o gate local. A política de cookies, CSRF, proxy, segredos e recuperação está detalhada na [política do Bloco C](SEGURANCA-BLOCO-C.md).

## Matriz final de riscos

| ID | Estado | Garantia e limite residual | Responsável antes da publicação |
| --- | --- | --- | --- |
| S01 | Mitigado | Seed exige opt-in e destino local autorizado. Contas demo preexistentes não são removidas. | Fase 9 e operação devem inventariar contas e tratar credenciais com autorização. |
| S02 | Remediado | Sessões persistidas, expiração e revogação por sessão rejeitam replay após logout. Requisições já autorizadas podem terminar. | Operação deve coordenar rotação JWT e relógios. |
| S03 | Parcialmente mitigado | Quotas PostgreSQL atômicas por janela e identidades limitam abuso. Ataques distribuídos e contenção do banco permanecem possíveis. | Fase 9 deve validar capacidade, quotas de borda e efeito do proxy. |
| S04 | Mitigado | Limites de corpo HTTP, resposta externa e trabalho de sala. Limites de transporte e borda dependem da implantação. | Fase 9 deve validar limites e timeouts de entrada. |
| S05 | Parcialmente mitigado | Depósitos com chave persistente reconciliam e rejeitam conflitos. Depósitos legados sem chave podem duplicar. Perda da chave da aba exige investigação. Lances sem resposta podem ter resultado ambíguo. | Fase posterior deve decidir migração contratual dos clientes legados e idempotência de lances. Operação deve definir reconciliação. |
| S06 | Parcialmente mitigado | v2 vincula identidade ao lance e chaves identificadas preservam verificação na rotação. v1 autentica alias e valores, sem compromisso histórico de cada UUID. Consumidores estritos precisam aceitar v2. | Responsáveis pelos consumidores devem validar compatibilidade. Operação deve preservar e recuperar chaves históricas. |
| S07 | Parcialmente mitigado | Login genérico e quotas reduzem enumeração. Cadastro mantém resposta 409 para e-mail existente por contrato. | Produto deve decidir política futura de cadastro e exposição de existência. |
| S08 | Mitigado | CSP restrita, anti-framing, nosniff, política de permissões, cache e HSTS condicionado a HTTPS. Swagger usa CDN com política própria. | Fase 9 deve validar TLS, headers do proxy, CDN da documentação e origem pública. |
| S09 | Mitigado | Chaves auditáveis identificadas e retidas; IDs antigos continuam verificáveis. JWT e banco exigem procedimento coordenado. Comprometimento ou perda de chave exige resposta a incidente. | Operação deve testar backup e restauração protegidos e política de rotação antes da publicação. |
| S10 | Parcialmente mitigado | Admissão, frames, filas, frequência e limpeza limitados por processo. Capacidade agregada e propagação entre réplicas não são garantidas. | Fase 9 deve validar topologia, proxy confiável, quotas e estratégia para múltiplas réplicas. |
| S11 | Parcialmente mitigado | Lockfiles, instalações congeladas, auditorias e ações fixadas por SHA. Baseline Trivy admite vulnerabilidades preexistentes. CI remota ainda requer execução. | Fase 9 deve revisar imagens e vulnerabilidades, executar CI remota e avaliar permissões efetivas antes da publicação. |
| S12 | Mitigado | Respostas genéricas, parâmetros SQL ocultos e logs com categorias, templates e status. Retenção e logs de proxy dependem da operação. | Fase 7 cobre métricas e tracing. Fase 9 deve validar redação e acesso aos logs hospedados. |

## Matriz de testes adversariais

Os testes abaixo são automatizados locais, com dados descartáveis. A suíte de integração usa PostgreSQL real local em sequência. As verificações de configuração e de diff são inspeções de código. O gate não demonstra capacidade sob ataque distribuído nem valida infraestrutura hospedada.

| Área | Evidências automatizadas |
| --- | --- |
| S01–S02 | `test_seed.py`, `test_settlement_startup_order.py`, `test_security.py`, `test_identity_protection.py` cobrem opt-in, tokens inválidos, expiração, logout e replay. |
| S03–S04 | `test_identity_protection.py` cobre quotas concorrentes e falsificação de proxy. `test_api_limits.py` cobre corpos e respostas externas. |
| S05 | `test_deposit_idempotency.py`, `test_wallet_concurrency.py`, `test_bid_concurrency.py`, `test_lot_settlement_concurrency.py` cobrem replay, conflito, locks e liquidação única. Os testes de frontend cobrem reconciliação e reenvio explícito. |
| S06 | `test_bid_integrity_gate.py`, `test_bid_integrity.py`, `test_audit_rotation.py` cobrem adulteração, históricos mistos, chaves antigas, lote ativo e comprovante após rotação sintética. |
| S07 | `test_registration.py`, `test_identity_protection.py` cobrem cadastro duplicado e respostas de login. |
| S08 | `test_browser_security.py`, `test_csrf.py`, `test_csrf_auth.py` cobrem headers HTTP/HTTPS, cookies, origem e cabeçalhos encaminhados. Playwright verifica fluxos legítimos da SPA. |
| S09 | `test_config.py` e `test_audit_rotation.py` cobrem configuração inválida, IDs desconhecidos, compatibilidade e proteção de downgrade. |
| S10 | `test_room_admission.py`, `test_lot_room_ws.py` cobrem limites, origem, mensagens, consumidor lento, desconexão e liberação. |
| S11 | Gate de lockfiles e contratos, npm audit, pip-audit, actionlint e comparação Trivy. Revisão estática de workflow e Docker. |
| S12 | `test_browser_security.py`, `test_errors.py`, `test_api_limits.py` verificam respostas e sanitização. A filtragem de logs no proxy hospedado permanece sem teste. |

## Validação e limites

O procedimento definitivo executa `VERIFY_E2E=1 bash verify.sh`, os sete cenários real-stack separadamente, smoke Docker, verificação de contratos, auditorias npm e Python, actionlint e comparação Trivy dos estágios runtime e build. A baseline anterior contém 3.161 testes únicos. A contagem e os resultados efetivos são registrados no relatório local de conclusão. A comparação Trivy rejeita novos achados HIGH/CRITICAL em relação à baseline e não certifica imagens livres de vulnerabilidades. Advisories dependem da data da consulta.

### Evidências locais de 24/12/2026

O gate integral aprovou 2.559 testes backend, 237 testes frontend e 376 testes Playwright convencionais. Os sete cenários real-stack foram aprovados separadamente, com um worker. O total sem duplicação é 3.179 testes, 18 acima da baseline. Ruff, lint, typecheck e build passaram. O TestClient emitiu um aviso de depreciação de httpx. Os avisos de configuração de cores do Playwright permaneceram visíveis.

O build Docker e o smoke de PostgreSQL, migrations locais, saúde, API e SPA passaram. Os testes de migrations cobriram upgrade, downgrade seguro e recusa com IDs não legados. A verificação de drift e a comparação dos contratos OpenAPI e tipos passaram. As auditorias npm do frontend completo, produção e gerador isolado reportaram zero vulnerabilidades conhecidas. O pip-audit 2.10.1 não reportou vulnerabilidades conhecidas no ambiente instalado. O actionlint 1.7.7 aprovou o workflow.

O Trivy 0.77.0 encontrou 58 ocorrências HIGH/CRITICAL no runtime e 35 no estágio de build. A comparação com a baseline versionada passou sem novos achados nessas categorias. As ocorrências existentes continuam exigindo revisão na Fase 9. Não houve execução de CI remota ou inspeção de infraestrutura hospedada. A revisão cumulativa incluiu `git diff --check` e inspeção dos controles, migrations e testes alterados.

A migration 0010 adiciona identificadores de chave sem reescrever registros. O downgrade recusa IDs não legados. Os contratos públicos e a versão canônica dos registros existentes permanecem preservados. Procedimentos de rollback e recuperação constam na política do Bloco C.

## Condições de publicação

Antes de qualquer publicação, executar a CI remota e validar permissões, revisar a baseline de imagens e resolver ou aceitar formalmente os riscos residuais. Verificar TLS, origem e proxy confiável, políticas de borda, limites e logs. Inventariar contas demo e validar recuperação de segredos e bancos em ambiente isolado. Confirmar compatibilidade de consumidores externos de auditoria e a topologia de WebSockets. A Fase 9 responde pela infraestrutura e pela publicação. A Fase 7 responde por métricas e tracing. Mudanças de contrato ou produto para depósitos legados, lances e cadastro exigem autorização própria.

## Parecer local

GO para encerramento local da Fase 3 após a aprovação do gate definitivo e das verificações complementares registradas acima. O relatório de conclusão identifica o HEAD validado. Este parecer não autoriza publicação, acesso à produção ou início de outra fase.
