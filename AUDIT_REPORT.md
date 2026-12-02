# CareerOS — Auditoria Inicial Completa

**Data:** 2026-12-02  
**Branch atual:** `feat/saas-foundation`  
**Commit base:** `18c5900` (feat: reduzir senha minima para nove caracteres)  
**Referência histórica:** `astra/careeros-personal-ready` @ `a65330b`

---

## 1. Resumo Executivo

O CareerOS está em estado **Personal Ready v1** — uma versão pessoal funcional, testada e documentada, pronta para evoluir para SaaS público. A base técnica é sólida: FastAPI + Next.js + SQLite/PostgreSQL, com autenticação, isolamento multiusuário validado, Career DNA, Radar de vagas, Opportunity Score, pipeline de candidaturas, documentos, entrevistas, Coach opcional, exportação ZIP, migração SQLite→PostgreSQL e worker assíncrono.

**Principais lacunas para SaaS público (Fase 1 — Fundação SaaS):**
- ❌ Recuperação de senha por e-mail
- ❌ Verificação de e-mail
- ❌ Exclusão integral de conta
- ❌ Exportação de dados (já existe ZIP, mas precisa validação LGPD)
- ❌ MFA (opcional na fase 1)
- ❌ Logs de auditoria administrativa
- ❌ Rate limiting mais granular por endpoint sensível
- ❌ Políticas de retenção e descarte automático
- ❌ Consentimento granular para IA
- ❌ Health checks de prontidão (readiness) além de liveness

---

## 2. Inventário Funcional

| Módulo | Estado | Evidência |
|--------|--------|-----------|
| **Autenticação** | ✅ Implementado | Argon2id, sessões seguras, CSRF, rate limit por IP/e-mail, limite de contas serializado |
| **Career DNA** | ✅ Implementado | Perfil versionado, skills, evidências, objetivos, importação de currículo |
| **Radar de Oportunidades** | ✅ Implementado | Providers Greenhouse/Lever/Jooble, deduplicação, agendamento persistente |
| **Opportunity Score** | ✅ Implementado | 10 dimensões determinísticas, explicável, snapshot versionado |
| **Pipeline de Candidaturas** | ✅ Implementado | Kanban, timeline, follow-ups, contatos, notas, mensagens |
| **Documentos** | ✅ Implementado | Upload PDF, extração, versão, DOCX/HTML export, proteção de linhagem |
| **Entrevistas** | ✅ Implementado | Agendamento, preparação STAR, checklist, feedback |
| **Career Coach** | ✅ Implementado (opcional) | Requer `OPENAI_API_KEY`, consentimento, cache, orçamento diário |
| **Career Gap** | ⚠️ Básico | Cálculo existe, falta gráfico de teia visual e tabela acessível |
| **Plano de Carreira** | ❌ Ausente | Modelo não existe, endpoints não existem |
| **Simulador de Entrevistas** | ❌ Ausente | Apenas preparação determinística, sem IA com rubrica |
| **Currículos ATS/Humano** | ⚠️ Parcial | Exportação existe, falta template ATS otimizado e modo humano editorial |
| **Analytics** | ✅ Implementado | Dashboard, métricas de candidaturas, entrevistas, skills |
| **Exportação/Backup** | ✅ Implementado | ZIP, backup SQLite, migração PG transacional |
| **Worker/Scheduler** | ✅ Implementado | Fila persistente, heartbeat, lease, retry/backoff, concorrência PG testada |

---

## 3. Segurança e Isolamento — Validação Atual

### ✅ Implementado e Testado
- **Isolamento multiusuário**: 16 testes de API cobrem todos os domínios (jobs, documents, profile, applications, interviews, coach, export). Usuário A **não** acessa dados de B.
- **Autorização backend**: Função `owned(db, model, id, user_id)` usada em todas as rotas. IDs alheios retornam 404 (não 403), sem vazamento de existência.
- **CSRF**: Token por sessão, validado em mutações não-GET.
- **CORS/Origin**: Middleware rejeita origens não permitidas antes do processamento.
- **Rate limiting**: Por IP (login/register) e por e-mail (login), persistente em banco.
- **Senhas**: Argon2id, mínimo 9 caracteres (recente: era 12), hash dummy para anti-enumeração.
- **Sessões**: Token opaco + hash SHA-256 no banco, HttpOnly, SameSite=Lax, Secure em produção, expiração 7 dias.
- **Validação**: Pydantic `extra=forbid`, SQLAlchemy parametrizado, sem `dangerouslySetInnerHTML`.
- **Upload**: PDF validado por assinatura, limites de tamanho, download como attachment.
- **IA**: Chave só no servidor, consentimento, minimização, cache por usuário, `store=False`.
- **Logs**: Sem corpos de requisição, sem segredos, request ID rastreável.

### ⚠️ Lacunas Identificadas
| Item | Risco | Prioridade |
|------|-------|------------|
| Recuperação de senha | Usuário perde acesso permanente | **Crítica** |
| Verificação de e-mail | Contas com e-mail inválido, enumeração | **Alta** |
| Exclusão de conta | LGPD Art. 18 — direito à eliminação | **Crítica** |
| MFA | Proteção adicional de conta | Média (Fase 1 opcional) |
| Auditoria admin | Rastreabilidade de ações sensíveis | Alta |
| Rate limit por endpoint sensível | Abuso de /export, /coach, /documents/upload | Média |
| Políticas de retenção | Conformidade LGPD Art. 15-16 | Alta |
| Consentimento granular IA | LGPD Art. 7, 8 — finalidade específica | Média |
| Readiness probe | K8s/Compose precisa distinguir liveness/readiness | Baixa |

---

## 4. Arquitetura e Código — Qualidade

| Verificação | Resultado |
|-------------|-----------|
| `pytest -q` (backend) | **60 passed** |
| `ruff check` | **All checks passed** |
| `ruff format --check` | **55 files already formatted** |
| `alembic check` | **No new upgrade operations detected** |
| `tsc --noEmit` (frontend) | **Aprovado** |
| `eslint` | **Aprovado** |
| `next build` | **Sucesso** |
| Playwright E2E | **2 passed** (2 fluxos completos) |
| CI GitHub Actions | **Success** (incl. PostgreSQL 17, Compose config) |

**Dívidas técnicas conhecidas:**
- `backend/app/main.py`: Middleware de observação mistura logging, CORS, size limit — poderia ser decomposto
- `backend/app/security.py`: `throttle` faz `db.commit()` interno — acopla transação a rate limit
- `frontend/src/lib/api.ts`: Tratamento de erro genérico, poderia tipar `ApiError` por status code
- Migrations: `downgrade()` destrutivo não testado — documentado como não oferecido

---

## 5. Dependências Externas e Bloqueadores

| Dependência | Estado | Necessária para |
|-------------|--------|-----------------|
| `OPENAI_API_KEY` | ❌ Não configurada | Career Coach, interpretação semântica |
| `JOOBLE_API_KEY` | ❌ Não configurada | Busca ampla real no Radar |
| Docker | ❌ Não instalado local | Deploy Compose, Caddy/HTTPS |
| `cloudflared` | ❌ Não instalado | Túnel temporário HTTPS |
| LibreOffice | ❌ Não instalado | Validação visual DOCX/PDF |
| Servidor/domínio/DNS | ❌ Não contratado | Produção real |
| PostgreSQL produção | ✅ Validado nativo | Migração testada (dry-run/apply/idempotência/conflito) |

---

## 6. Documentação Existente

| Arquivo | Status |
|---------|--------|
| `README.md` | ✅ Atualizado (Personal Ready v1) |
| `docs/PRODUCT.md` | ✅ Produto e critérios |
| `docs/ARCHITECTURE.md` | ✅ Arquitetura e decisões |
| `docs/DATABASE.md` | ✅ Banco e migrations |
| `docs/AI.md` | ✅ IA e privacidade |
| `docs/SETUP.md` | ✅ Setup e solução de problemas |
| `docs/DEPLOYMENT.md` | ✅ Deploy, backup, restauração |
| `docs/SECURITY.md` | ✅ Segurança (inclui fronteiras conhecidas) |
| `docs/ROADMAP.md` | ✅ Roadmap e limitações |
| `docs/VALIDATION.md` | ✅ Validação executada |
| `docs/PERSONAL_READY_REPORT.md` | ✅ Relatório de entrega |
| `docs/PROVIDERS.md` | ✅ Configuração de providers |
| `docs/careeros-2.0/` | ✅ Especificação v0.1 (13 documentos) |

---

## 7. Riscos Críticos para Release Candidate

1. **Sem recuperação de senha** → Usuário trava conta permanentemente
2. **Sem verificação de e-mail** → Contas fantasmas, abuso de cadastro
3. **Sem exclusão de conta** → Viola LGPD (Art. 18), bloqueio de lançamento
4. **Sem MFA opcional** → Contas sensíveis sem segunda barreira
5. **Sem auditoria admin** → Impossível investigar incidentes
6. **Rate limit global apenas** → Endpoints sensíveis (/export, /coach) expostos a abuso
7. **Sem políticas de retenção** → Dados órfãos, risco legal
8. **Consentimento IA binário** → Não granular por operação (parse vs coach vs match)

---

## 8. Próximos Passos — Fase 1: Fundação SaaS

### Prioridade 0 — Infraestrutura de continuidade
- [x] Auditoria completa (este documento)
- [ ] Criar `CLAUDE.md` com instruções permanentes do projeto
- [ ] Atualizar `ROADMAP.md` com fases detalhadas
- [ ] Criar `PROGRESS.md` para rastreamento de sessão

### Prioridade 1 — Autenticação e Conta (Bloqueadores de lançamento)
1. **Recuperação de senha por e-mail**
   - Token de reset: hash Argon2id, uso único, expiração 1h
   - Solicitação não enumera e-mail (resposta genérica)
   - Revogação de todas as sessões após reset
   - Log de evento de segurança
   - Teste E2E completo (solicitar → link → nova senha → login)

2. **Verificação de e-mail**
   - Token de verificação: hash, uso único, expiração 24h
   - Cadastro cria usuário `verified=false`
   - Reenvio com rate limit
   - Endpoints protegidos exigem `verified=true` (exceto login, verificação, recuperação)
   - Teste de fluxo completo

3. **Exclusão integral de conta**
   - Inventário completo de entidades com `user_id` (32 tabelas)
   - Eliminação em cascata (FK `ondelete=CASCADE` já cobre maioria)
   - Exceções: logs de auditoria (anonimizados), backups (política de retenção)
   - Fluxo: confirmação forte (senha + digitação "EXCLUIR") → fila idempotente → status → comprovante
   - Exportação automática antes da exclusão
   - Teste: export → delete → tentativa de acesso retorna 401/404

### Prioridade 2 — Segurança Operacional
4. **MFA (TOTP) — opcional na Fase 1**
   - `pyotp` + QR code no perfil
   - Códigos de backup
   - Exigido em ações sensíveis (exclusão, mudança de e-mail, exportação)
   - Teste de fluxo completo

5. **Auditoria administrativa**
   - Tabela `admin_audit_log` (user_id, admin_id, action, target_type, target_id, metadata, created_at)
   - Endpoints admin protegidos por role (futuro) ou chave especial
   - Log: login, reset senha, exclusão, exportação, mudança de role

6. **Rate limiting granular**
   - Decorator/fastapi dependency por endpoint
   - Limites: `/export` (5/h), `/coach` (30/dia - já existe), `/documents/upload` (10/h), `/auth/*` (já existe)

### Prioridade 3 — Conformidade e Privacidade
7. **Políticas de retenção**
   - Tabela `retention_policies` (entity, days, action: delete/anonymize)
   - Job diário no worker para aplicar
   - Log de ações automáticas

8. **Consentimento granular IA**
   - Expandir `Profile.data.ai_consent` para objeto: `{ parse_resume, parse_job, analyze_match, generate_message, prepare_interview, career_coach }`
   - UI em Configurações com toggles por operação
   - Backend valida consentimento específico antes de cada chamada

### Prioridade 4 — Observabilidade
9. **Readiness probe**
   - `/api/ready` verifica: DB, migrations, worker heartbeat < 5min, disco > 10%
   - `/api/health` mantém liveness simples

---

## 9. Decisões Técnicas Registradas

| Decisão | Justificativa | Arquivo |
|---------|---------------|---------|
| Argon2id para senhas | OWASP recomendado, resistente a GPU | `security.py` |
| Sessão em banco (não JWT) | Revogação imediata, sem segredo compartilhado | `security.py` |
| `owned()` em todas as rotas | Defesa em profundidade, IDOR impossível | `security.py` |
| SQLite dev / PG prod | Simplicidade local, robustez produção | `config.py` |
| Migrations aditivas apenas | Preservação de dados pessoais, rollback planejado | `migrations/` |
| Worker com lease/heartbeat | Concorrência segura, retomada automática | `worker.py` |
| IA com `store=False` | Minimização de retenção no provedor | `AI.md` |
| Consentimento por operação | LGPD finalidade específica, controle do usuário | `AI.md` (planejado) |

---

## 10. Comandos de Verificação Rápida

```powershell
# Backend
cd backend
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check app tests
..\.venv\Scripts\python.exe -m ruff format --check app tests migrations
..\.venv\Scripts\python.exe -m alembic check

# Frontend
cd frontend
npm run typecheck
npm run lint
npm run build
npm run test:e2e
```

---

## 11. Estado do Git

```
Branch: feat/saas-foundation (up to date with origin)
Status: clean
Últimos commits:
  18c5900 feat: reduzir senha minima para nove caracteres
  2673ebc test: validar cadastro de duas contas e isolamento de dados
  28c6235 test: reforcar isolamento de entrevistas entre usuarios
  508b76c test: reforcar isolamento de documentos entre usuarios
  d494b47 docs: adicionar documentacao fundadora do CareerOS 2.0
```

---

**Próxima ação:** Iniciar implementação da **Recuperação de Senha** (Prioridade 1.1), criando branch de feature, modelo de token, endpoints, testes e integração de e-mail transacional (inicialmente logado em arquivo para desenvolvimento).