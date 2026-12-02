# CareerOS — Instruções Permanentes do Projeto

## Visão Geral
CareerOS é uma plataforma SaaS brasileira de desenvolvimento e gestão de carreira. Missão: democratizar acesso à orientação profissional, desenvolvimento de competências e oportunidades de carreira com ferramentas inteligentes, acessíveis, transparentes e seguras.

**Stack:** FastAPI (Python 3.14) + Next.js 16 (React 19, TypeScript) + SQLite (dev) / PostgreSQL (prod) + Alembic + Playwright E2E

---

## Princípios Inegociáveis
1. **Privacidade por padrão** — Perfis privados, dados não são produto, não vender/compartilhar sem autorização
2. **Segurança em todas as decisões** — Security by Design, Privacy by Design, Privacy by Default
3. **Isolamento multiusuário** — Nenhum usuário acessa dados de outro (validado em testes)
4. **Transparência da IA** — Consentimento granular, minimização, cache isolado, orçamento, fallback sem IA
5. **Qualidade profissional** — Não protótipo, não template genérico, WCAG 2.2 AA, responsivo, acessível

---

## Comandos de Desenvolvimento

### Iniciar localmente (Windows PowerShell)
```powershell
.\scripts\start-local.ps1 -Install  # primeira vez
.\scripts\start-local.ps1           # subsequentes
# Abre http://localhost:3000
```

### Verificações obrigatórias antes de commit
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

## Arquitetura de Segurança

### Autenticação
- **Argon2id** para hash de senhas (mínimo 9 caracteres)
- **Sessões em banco** (token opaco + SHA-256 hash), não JWT
- **Cookies**: HttpOnly, SameSite=Lax, Secure em produção, 7 dias
- **CSRF**: Token por sessão, validado em mutações não-GET
- **Rate limiting**: Persistente em banco, por IP (login/register) e por e-mail (login)

### Autorização
- **Função `owned(db, model, id, user_id)`** — OBRIGATÓRIA em todas as rotas que acessam recursos privados
- Retorna 404 (não 403) para IDs alheios — sem vazamento de existência
- `user_id` em **todas** as entidades privadas (32 tabelas)

### IA
- Chave `OPENAI_API_KEY` apenas no servidor (backend)
- Consentimento granular por operação (planejado: parse_resume, parse_job, analyze_match, generate_message, prepare_interview, career_coach)
- Cache por usuário (hash: task+instruction+context+model+prompt_version)
- Limite diário: 30 chamadas padrão (`AI_DAILY_LIMIT`)
- `store=False` na API OpenAI
- Contexto minimizado: remove telefone, e-mail, salário pessoal

---

## Estrutura de Branches
- `main` — Produção (protegida, apenas merge via PR aprovado)
- `feat/saas-foundation` — Desenvolvimento atual (Fase 1)
- `astra/careeros-personal-ready` — Referência histórica (Personal Ready v1)

**Nunca** commit direto na `main`. **Nunca** force push sem autorização.

---

## Padrões de Código

### Backend (FastAPI + SQLAlchemy)
- Pydantic `extra="forbid"`, `str_strip_whitespace=True`
- Dependências com `scope="function"` para sessões de banco
- Transações: commit antes de resposta HTTP de sucesso
- Erros: 404 para autorização, 409 para concorrência, 422 para validação, 503 para IA indisponível
- Logs: JSON estruturado, request_id, sem PII, sem corpos de requisição

### Frontend (Next.js + React + Tailwind)
- Server Components por padrão, Client Components só quando necessário
- `api.ts` centralizado com CSRF automático, credenciais include, cache: no-store
- Tipos compartilhados em `src/lib/types.ts`
- Acessibilidade: teclado, foco visível, ARIA, contraste, sem dependência exclusiva de cor

### Testes
- Backend: `pytest` com fixture `database` (SQLite em memória, schema isolado)
- Frontend: Playwright E2E com servidor real (API + worker + frontend) em portas 8011/3011
- **Sempre** testar isolamento multiusuário (fixtures `account`, `user`, `other`)
- **Nunca** usar dados reais em testes — apenas fixtures sintéticos

---

## Migrações de Banco
- **Apenas aditivas** — Nunca remover colunas/tabelas em produção
- `downgrade()` destrutivo não testado — documentado como não oferecido
- Migração SQLite→PostgreSQL: `app.manage migrate-sqlite-to-postgres` (dry-run padrão)
- Backup automático antes de `alembic upgrade head` no `start-local.ps1`

---

## Variáveis de Ambiente Principais

| Variável | Dev | Produção | Descrição |
|----------|-----|----------|-----------|
| `ENVIRONMENT` | development | production | Modo de execução |
| `DATABASE_URL` | sqlite:///./data/careeros.db | postgresql+psycopg://... | Conexão DB |
| `APP_ORIGIN` | http://localhost:3000 | https://dominio.com | Origem do frontend |
| `ALLOWED_ORIGINS` | http://localhost:3000,http://127.0.0.1:3000 | https://dominio.com | CORS |
| `COOKIE_SECURE` | false | **true** | Cookie Secure obrigatório em prod |
| `REGISTRATION_ENABLED` | true | false | Cadastro público |
| `REGISTRATION_LIMIT` | 0 (sem limite) | 0 ou configurado | Limite de contas |
| `OPENAI_API_KEY` | (opcional) | **obrigatório para IA** | Chave OpenAI |
| `AI_MODEL` | gpt-4.1-mini | gpt-4.1-mini | Modelo com Structured Outputs |
| `AI_DAILY_LIMIT` | 30 | 30 | Chamadas/dia por usuário |
| `JOOBLE_API_KEY` | (opcional) | (opcional) | Busca ampla Radar |
| `JOOBLE_REGION` | br | br | Região Jooble |

---

## Documentação de Referência
- `AUDIT_REPORT.md` — Auditoria completa (este arquivo referencia)
- `docs/careeros-2.0/` — Especificação v0.1 (13 documentos)
- `docs/SECURITY.md` — Controles e fronteiras de segurança
- `docs/ROADMAP.md` — Roadmap e limitações
- `docs/DEPLOYMENT.md` — Deploy, backup, restauração
- `docs/AI.md` — IA, provider, custos, grounding
- `docs/VALIDATION.md` — Validação Personal Ready v1
- `docs/PERSONAL_READY_REPORT.md` — Relatório de entrega

---

## Checklist de Definition of Done
- [ ] Requisitos definidos
- [ ] Implementado e integrado
- [ ] Tratamento de erros
- [ ] Autorização adequada (`owned()`)
- [ ] Privacidade respeitada (minimização, consentimento)
- [ ] Testes relevantes (unit + integração + autorização + E2E)
- [ ] Testes aprovados (CI verde)
- [ ] Funciona em fluxos reais
- [ ] Documentação atualizada
- [ ] UX satisfatória (responsivo, acessível, estados vazios/erro)
- [ ] Sem vulnerabilidades bloqueadoras conhecidas
- [ ] Sem regressões relevantes

---

## Limites de Autonomia (requer autorização do Product Owner)
- Excluir dados reais / alterar bancos pessoais irreversivelmente
- Acessar arquivos pessoais fora do projeto
- Enviar dados pessoais para serviços externos
- Contratar serviços pagos / ativar cobranças
- Publicar oficialmente / merge na `main` / alterar visibilidade do repo
- Operações destrutivas / modificar configurações de segurança do host

---

## Continuidade entre Sessões
Ao concluir cada ciclo de trabalho:
1. Registrar o que foi realizado em `PROGRESS.md`
2. Registrar testes executados e resultados
3. Registrar decisões técnicas
4. Registrar bloqueios e riscos
5. Registrar próxima tarefa prioritária
6. Commit preservando trabalho em Git

**Não** incluir segredos ou dados pessoais em documentação.