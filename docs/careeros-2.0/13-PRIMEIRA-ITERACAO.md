# 13 — Primeira iteração executável no VS Code

**Meta:** iniciar a transformação comercial sem quebrar o CareerOS pessoal já recuperado. Este é um plano de trabalho, **não** script que executa mudanças no computador do usuário. Recomenda-se revisão de cada comando antes de usá-lo.

## A. Pré-condições

- Git, Python 3.14, Node 24 e npm instalados.
- Repositório em `C:\Users\lgcoe\Projetos\career-os` (ou outro caminho, ajustando o terminal).
- Branch `astra/careeros-personal-ready`, commit base `a65330b`.
- Projeto local pode conter conta nova, banco SQLite e `.env` privados. **Não** limpar, sobrescrever ou enviar esses dados.
- Ter backup local consistente antes de qualquer migration nova.

## B. Preparar branch sem alterar main

Na raiz do repositório, **fora de qualquer processo interativo de `start-local.ps1`**:

```powershell
git status
git branch --show-current
git log -1 --oneline
```

Confirmar que não há mudanças inesperadas. Se estiver em branch correta e sem trabalho pendente:

```powershell
git switch -c feat/saas-foundation
```

Caso branch já exista, **não** forçar/resetar: verificar `git branch -a` e decidir como continuar.

## C. Adicionar documentação

O ZIP acompanhante contém `docs/careeros-2.0/*.md`; copiar essa pasta para dentro da raiz do repositório **sem substituir os arquivos antigos**. Validar via:

```powershell
git status --short
git diff --check
```

Antes de commit, abrir o README deste pacote e revisar decisões do documento 11; não afirmar que todos os requisitos foram aprovados só porque estão versionados.

## D. Primeiro incremento técnico: auditoria de multiusuário

### Tarefa `US-002` — criar testes de propriedade

**Não mudar imediatamente `REGISTRATION_LIMIT` para 0 em ambiente público.** Primeiro criar fixture com contas A e B e teste de todas as rotas atuais:

- Profile, skills, evidence e documentos.
- Jobs/sources/searches, análises e requisitos.
- Candidaturas, contatos, notas, mensagens e entrevistas.
- Coach/conversas, exportação ZIP, tarefas e notificações.

**Aceite:** A não consegue ler/escrever/excluir registros de B, e vice-versa. APIs retornam status seguro, sem vazar existência de registro, segredos ou campos pessoais. Testar concorrência de registro e login.

### Tarefa `US-003` — desenho de recuperação de conta

- Criar especificação de token de reset de uso único com hash e expiração.
- Resposta de solicitação não enumera e-mail cadastrado.
- Integração de e-mail transacional com provedores e quotas.
- Revogar sessões após reset e registrar evento mínimo.
- Testes E2E/integrados do ciclo completo, abusos e falhas.

### Tarefa `US-004` — exclusão integral de conta

- Inventário de entidades com `user_id`, mídia, cache e logs.
- Plano de eliminação e exceções legalmente necessárias.
- Fluxo de confirmação forte, fila de exclusão idempotente, status e comprovante simples.
- Testar export antes da exclusão, reversão de pendências e acesso após conclusão.

## E. Segundo incremento: objetivo de carreira versionado

- Definir Pydantic/SQLAlchemy de `career_goals` e migration **aditiva**.
- Criar endpoint autenticado e testes owner/versão.
- UI: escolher objetivo ativo e horizonte; preservar Career DNA existente.
- Não ligar automaticamente o novo objetivo a score/Gap sem snapshot/versão.

**Aceite:** o usuário pode definir, editar e trocar objetivo sem perder dados anteriores e sem que outro usuário consiga acessá-lo.

## F. Terceiro incremento: Gap explicável antes do gráfico

1. Implementar serviço determinístico que recebe dados existentes e retorna dimensões + fontes + tamanho da amostra.
2. Garantir tratamento explícito de zero vagas, vagas duplicadas e informações desconhecidas.
3. Testar fórmula com fixtures e snapshots.
4. Só depois renderizar gráfico de teia e tabela acessível.
5. Não ligar o resultado a treino/assinatura antes de haver qualidade avaliada.

## G. Testes para cada incremento

Conforme documentação existente, no terminal novo:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check app tests
..\.venv\Scripts\python.exe -m ruff format --check app tests migrations
cd ..\frontend
npm run typecheck
npm run lint
npm run build
```

Para mudanças de banco, migrations e testes E2E: usar banco de teste/staging, nunca banco pessoal sem backup. No CI, validar PostgreSQL e Playwright. Ver `docs/SETUP.md`, `docs/VALIDATION.md` e workflow existente.

## H. Demonstração do primeiro milestone

Provar na UI e em teste automatizado:

1. Conta A acessa seu DNA normalmente.
2. Conta B não acessa dados A.
3. O objetivo profissional pode ser salvo/editado sem perder DNA.
4. Serviço Gap mostra dimensões com tabelas de fonte/amostra (inclusive estado sem dados).
5. CI continua verde.

**Depois disso** começaremos timeline e entrevistas, não todos os recursos ao mesmo tempo.

## I. Critérios para encerrar a iteração

- [ ] Docs versionados sem sobrescrever antigas.
- [ ] Primeiras ADRs revisadas e aprovadas por responsáveis.
- [ ] CI/qualidade atual sem regressões.
- [ ] Testes multiusuário atualizados e passing.
- [ ] Nenhuma chave, currículo ou SQLite entrou em commit.
- [ ] Demonstração objetiva das histórias concluídas.
- [ ] PR pequeno revisado e rollback descrito.

**Próxima decisão prática:** escolher a primeira issue entre isolamento multiusuário e modelagem de objetivos. Recomendação: iniciar pelo isolamento, pois o produto pretende abrir para qualquer pessoa.
