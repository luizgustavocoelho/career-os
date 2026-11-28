# 04 — Arquitetura SaaS e plano de evolução do banco

## 1. Estado atual confirmado no código (commit `a65330b`)

- **Frontend:** Next.js App Router, React, TypeScript, Tailwind; browser chama `/api` pela mesma origem.
- **API:** FastAPI, Pydantic, SQLAlchemy; rotas `auth`, `profile`, `documents`, `jobs`, `applications`, `insights`, `searches`.
- **Worker:** tabela de tasks, lease, retry/backoff, scheduler persistente, quotas e integração de fontes.
- **Banco:** SQLite para uso local e PostgreSQL para produção; migrations Alembic.
- **Segurança existente:** sessões opacas/HttpOnly, CSRF, limites de login, `user_id` em dados privados.
- **IA existente:** provider Structured Outputs com cache, consentimento e limite de chamadas.
- **Validação anterior documentada:** 56 testes backend, E2E, CI e testes PostgreSQL na branch pessoal; **não** equivalem a testes de carga SaaS.

O repositório foi inicialmente projetado para uma instalação pessoal: `registration_limit=1` no `backend/app/config.py`. A presença de `user_id` não substitui revisão de todas as superfícies multiusuário.

## 2. Estratégia recomendada

**Manter monólito modular**, com backend FastAPI e processo worker separado. Introduzir serviços gerenciados quando justificáveis, não microserviços por moda. PostgreSQL desde o ambiente de staging/prod. Separar recursos de computação de IA de controle de autenticação e processamento de dados.

```text
Browser (pt-BR) ── HTTPS / CDN / WAF ── Next.js
                                        │ /api same-origin
                                        ▼
                                    FastAPI
       ┌─────────────────┬──────────────┼─────────────┬────────────┐
       ▼                 ▼              ▼             ▼            ▼
    Identity          Career DNA      Market        Plans       Learning
       │                 │              │             │            │
       └──────────────┬──┴──────────────┴─────────────┘            │
                      ▼                                             │
                  PostgreSQL ◄──────── Worker / Scheduler ◄─────────┘
                      ▲                  │
                      │             AI Gateway ── authorized models
                      │                  │
                  Audit/Events       Job, course, salary providers
```

Arquitetura conceitual proposta: não implica que novos módulos já existam.

## 3. Módulos novos/alterados

- `identity/`: convite, recuperação de senha, MFA, verificação de e-mail, exclusão e preferências.
- `career/`: objetivos versionados, avaliações de interesse não clínico, evidências, perfil.
- `market/`: vagas, taxonomia, salários, recursos de cursos com proveniência/licenças.
- `gap/`: modelos de competência, amostras e snapshots com fórmula versionada.
- `plans/`: templates, dependências de tarefas, execução, eventos e revisões.
- `interviews/`: sessões, perguntas, respostas, rubricas, relatórios, exclusão.
- `learning/`: lições referenciadas, questões, tentativas, medalhas e revisões.
- `documents/`: exportadores ATS/humano e validação de conteúdo.
- `linkedin/`: rascunhos e conexão OAuth somente após aprovação.
- `ai/`: gateway com políticas por tarefa, modelos, consentimentos, auditoria e custo.

**Não criar pastas reais só para refletir este desenho**. Primeiro definir interfaces e dependências por épico.

## 4. Entidades sugeridas — migrations aditivas

| Entidade proposta | Campos mínimos | Observações |
|---|---|---|
| `career_goals` | id, user_id, title, occupation_code?, region, target_at?, status, version | objetivos múltiplos; só um ativo por contexto |
| `market_snapshots` | id, source, license_id, query_hash, sampled_at, valid_until, count, methodology_version | nunca armazenar resposta pública sem contrato |
| `gap_assessments` | id, user_id, goal_id, profile_version, market_snapshot_id, rubric_version, result | imutável e reproduzível |
| `career_plans` | id, user_id, goal_id, version, horizon, weekly_hours, state, source_assessment_id | histórico e revisões |
| `plan_items` | id, plan_id, title, type, duration, due_at, status, prerequisites, resource_id? | dependências via tabela auxiliar se necessário |
| `learning_resources` | id, source, url, access_type, language, checked_at, license | curadoria e expiração |
| `interview_sessions` | id, user_id, goal_id?, job_id?, state, rubric_version, model_version, consent_version | transcrições privadas |
| `interview_turns` | id, session_id, seq, prompt, answer?, created_at | criptografia/retention a decidir |
| `interview_assessments` | id, session_id, version, rubric, source_spans, feedback | nota formativa, sem perfil psicológico |
| `learning_modules` | id, skill_id, revision, sources, reviewed_at, visibility | catálogo editorial |
| `quiz_attempts` | id, user_id, module_id, score_exact, finished_at | tentativas e versão do quiz |
| `badges` | id, user_id, module_id, rule_version, awarded_at | medalha interna >75% |
| `external_connections` | id, user_id, provider, scopes, expires_at, status | segredo/token separado e cifrado |
| `data_requests` | id, user_id, kind, requested_at, state, completed_at | exportação/exclusão com auditoria mínima |
| `billing_accounts` | id, user_id, provider_customer_ref, plan, state | adicionar quando faturamento for validado |
| `feature_entitlements` | account_id, feature, monthly_limit, consumed | cotas atômicas e por plano |

## 5. Padrões de persistência

1. **Ownership:** tudo o que for pessoal carrega `user_id`; joins validam proprietário de ambas as pontas.
2. **Versionamento:** resultados derivados têm `input_hash`, versão da fórmula, modelo, prompt e snapshot.
3. **Isolamento:** endpoints nunca confiam no `user_id` do corpo; testes negativos com dois usuários.
4. **Idempotência:** reexecução de importações, análises, medalhas e planos não cria duplicações.
5. **Migração:** expand → backfill → cutover → contract, sem destruição de dados ou downtime desnecessário.
6. **Retenção:** segregação por classe de dado; transcrições e respostas sensíveis têm TTL e exclusão explícita.
7. **Dados externos:** proveniência, licenciamento, timestamp, expiração e versão de normalização.
8. **Sem segredo no log:** URL/tokens de OAuth e respostas contendo dados pessoais são redigidos.

## 6. Multiusuário: gaps antes do beta

- Alterar cadastro limitado **somente após** concluir recuperação de senha, confirmação de e-mail, controle de abuso, termos, exportação/exclusão e testes de isolamento.
- Adicionar testes cruzados (usuário A tentando `GET/POST/PATCH/DELETE` de recursos B) para perfis, documentos, jobs, plans, entrevistas, IA e exports.
- Job global vs job do usuário: hoje `jobs.user_id` mantém cópias particulares. **Não** compartilhar dados privados por engano ao deduplicar globalmente. Otimização global de catálogo fica para nova ADR.
- Chaves de integração: distinguir chave do operador (instalação) de conexão individual por usuário; nunca expor API keys ao navegador.

## 7. Performance e escala

- Métricas de p95 por fluxo, taxa de erro e uso de recursos; limites exatos definidos após benchmark.
- Otimizar agregações SQL do Gap/Analytics antes de grandes volumes; paginação e pré-cálculo versionado.
- Processar IA e ingestão assíncronas para manter API responsiva; timeouts, cancelamento e filas isoladas por classe.
- Introduzir object storage cifrado e URLs com expiração para arquivos quando volume justificar; hoje documentos estão no banco.
- Redis/Celery, search index ou embeddings **somente** mediante problema medido; não são pré-requisitos do beta.

## 8. Contratos de módulos (exemplos, não endpoints implementados)

```text
POST   /api/career-goals                       [proposta]
GET    /api/gaps?goal_id=...                   [proposta]
POST   /api/plans                              [proposta]
PATCH  /api/plans/{id}/items/{item_id}          [proposta]
POST   /api/interview-sessions                 [proposta]
POST   /api/interview-sessions/{id}/turns       [proposta]
GET    /api/interview-sessions/{id}/assessment  [proposta]
POST   /api/learning/{id}/attempts             [proposta]
DELETE /api/account                            [proposta, confirmação forte]
```

Criar OpenAPI schemas/Pydantic antes de implementar frontend; nomes finais sujeitos à revisão de roteamento existente.

## 9. Segurança operacional da implantação

Produção: `ENVIRONMENT=production`, PostgreSQL, `APP_ORIGIN=https://...`, `COOKIE_SECURE=true`, proxy TLS, regras de origem, segredo em secret manager, containers sem root e isolamento de portas. Separar staging, produção e ambientes de teste com bancos e credenciais independentes. **Quick Tunnel/Next dev não é produção**.

## 10. Sequência técnica segura

(1) suites de isolamento e recuperação → (2) migrations aditivas/objetivos → (3) domínio Career Gap → (4) planos e timeline → (5) entrevista textual → (6) currículos variantes → (7) IA real e dados externos licenciados → (8) endurecimento/observabilidade e beta fechado → (9) expansão controlada.
