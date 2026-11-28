# 10 — Qualidade, critérios de release e operação

## 1. Estratégia de testes

A base atual usa Pytest, Ruff, typecheck, lint, build Next.js, Playwright e validação de migrations/PostgreSQL na CI. A evolução deve **adicionar** contratos e regressões, não substituir os testes que já funcionam.

| Camada | Cobertura exigida |
|---|---|
| Unitária | fórmulas de gap, planos, badge >75%, normalizadores, autorizações |
| Contrato | adapters de IA, vagas, salários, cursos, schemas Pydantic |
| Integração | PostgreSQL real, migrations, workers, quotas/retentativas, acesso cruzado |
| E2E | cadastro/consentimento, perfil→gap→plano→entrevista→currículo |
| Segurança | IDOR, CSRF, sessão, reset, upload, XSS, SSRF, rate limiting |
| Qualidade IA | dados gold, groundedness, consistência, resposta sem evidência |
| Acessibilidade | teclado, contraste, foco, leitores, tabela alternativa de gráficos |
| Performance | carga de usuários, queue lag, p95, quotas externas, custo IA |
| Resiliência | desconexão, provider 429/500, retries, job duplicado, restore |

## 2. Pirâmide de aceitação do produto

**Definição de pronto de feature:** requisitos rastreados, rotas autorizadas, testes verificáveis, estados de erro/vazio, acessibilidade, revisão de logs, documentação, flag de rollout, migration/rollback, custos observados e CI verde.

**Definição de pronto de beta público:** controles P0 completos, termos e privacidade aprovados, infraestrutura e monitoramento operacional, backups restauráveis, suporte, orçamento e plano de incidente; funcionalidades F1 essenciais testadas com usuários piloto.

## 3. Testes especiais por módulo

### Career Gap

- Amostra zero, pequena, desatualizada, duplicada e enviesada.
- Distinção de skill desconhecida vs nível zero.
- Gráfico e tabela representam os mesmos números; leitura por teclado.
- Alterações do objetivo invalidam snapshots antigos sem perdê-los.

### Entrevistas IA

- Não justificar nota com conteúdo ausente; rubrica transparente.
- Pergunta sem resposta marcada NA e feedback não ofensivo/discriminatório.
- Dados A inacessíveis a B; exclusão completa da sessão.
- Model fallback não gera resposta simulada como entrevista concluída.

### Planos

- Prazos impossíveis sugerem ajuste sem prometer resultado.
- Conflitos de edição, timezone, datas de longo prazo.
- Replanejamento preserva histórico e badges válidos.
- Links de curso inválidos são sinalizados.

### Currículos

- Não inserir afirmações ausentes do DNA; verificar fidelidade após exportação/reextração.
- DOCX/PDF visualmente revisados, inclusive acentuação e quebra de páginas.
- ATS simplificado: ordem linear, cabeçalhos claros e texto selecionável.

### Multitenancy e conta

- Toda entidade privada com negative test de acesso cruzado.
- Reset sem enumeração, token uso único e expiração.
- Exclusão não deixa mídia/exports facilmente acessíveis.

## 4. Pipeline CI/CD recomendado

```text
push / pull request
  -> dependency scan / secret scan
  -> Python lint + format + pytest
  -> TS typecheck + lint + build
  -> PostgreSQL migrations + API/worker integration
  -> Playwright E2E + accessibility smoke
  -> AI contracts with fixture (sem custos)
  -> branch protections/review
  -> staging deploy
  -> smoke manual de fontes e IA (ambiente controlado)
  -> aprovação para rollout progressivo
```

Provedor real de IA e API paga ficam **fora** do pipeline padrão, com teste manual autorizado e quota pequena; nunca inserir chave em artefatos públicos.

## 5. Deploy e rollback

- Staging e produção isolados; nunca usar banco local pessoal como produção.
- Backup antes de migrations, expand/backfill/contract e script de rollback avaliado.
- Feature flags permitem desativar módulo, integração ou modelo sem downtime.
- Releases com tag semântica e changelog (ex.: `v2.0.0-beta.1`, sujeito a política final).
- Smoke pós-deploy: login, autorização, CRUD protegido, provider desativado e ativo, export, cron, logs, custo/usage.
- Rollback de aplicação **não** é automaticamente rollback de schema; migrations compatíveis precisam ser projetadas antes.

## 6. Observabilidade e SLOs

Métricas mínimas: error rate 4xx/5xx por rota sem PII, p50/p95 API/Next, fila e retries, provider 429/falha, número de vagas válidas, chamadas e gasto IA, falhas de emails, taxa de exclusão/exports e eventos de segurança. SLO/limiares/alertas são **pendentes** até medir baseline e escolher hosting.

## 7. Operação de backup

1. Executar backup cifrado por cron/serviço com cópias fora da instância principal.
2. Guardar retenção definida em política.
3. Restaurar periodicamente em ambiente isolado; comparar integridade e tabelas/relacionamentos.
4. Definir RPO/RTO sustentáveis e publicar internamente a responsabilidade.
5. Não entregar backups reais em tickets/chats nem incluir dados pessoais em Git ou E2E.

## 8. Gestão de incidentes

- Severidade P0: vazamento/isolamento falho, contas comprometidas, exclusão indevida massiva.
- Severidade P1: autenticação/produção indisponível ou cobranças incorretas sistemáticas.
- Sev P2: provider externo falho, inconsistência não crítica, experiência degradada.
- Cada incidente tem owner, timeline, mitigação, evidência e ação preventiva.
- Comunicados externos e notificações legais seguem orientação jurídica e regulatória aplicável.

## 9. Liberação controlada

- Feature flags por módulo, não por conta hard-coded.
- Convite limitado, usuários adultos, consentimento claro, pesquisa voluntária.
- Critérios de rollback explícitos; não lançar correção emergencial que suprima testes de ownership.
- Ao ampliar usuários, revisar custos de IA, reclamações de resultados e cobertura das fontes.
