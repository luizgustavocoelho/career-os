# 09 — Roadmap, épicos e dependências

**Convenção:** `P0` = bloqueador para lançar ao público; `P1` = essencial ao diferencial inicial; `P2` = evolução; `P3` = pesquisa/expansão. Os prazos são **não comprometidos** até estimar equipe, custo e infraestrutura.

## 1. Fases e critérios de saída

### F0 — Congelar baseline e fazer fundação SaaS (P0)

**Entregáveis:** branch própria, inventário das funcionalidades existentes, setup reproduzível, testes de isolamento de duas contas, recuperação de senha, confirmação de e-mail, exportação e exclusão, consentimentos, logs seguros, staging PostgreSQL, backup/restauração e observabilidade.

**Gate de saída F0:** conta de teste A não consegue acessar ou modificar qualquer dado privado de B; recuperação/exclusão funcionam; staging tem deploy e rollback testados; CI está verde; nenhuma credencial no Git.

### F1 — Primeiro loop comercial integrado (P1)

**Entregáveis:** fontes de vagas com permissão, Career Gap teia+tabela, plano de carreira com timeline, entrevista textual com relatório e plano de melhoria, currículo ATS/humano, uso de IA controlado e UX mobile.

**Gate de saída F1:** usuário novo conclui objetivo→gap→plano→ação; vê vagas reais com proveniência; simula entrevista e recebe feedback fundamentado; exporta ambos os modelos e consegue explicar limitações do score.

### F2 — Beta fechado 18+ (P0/P1)

**Entregáveis:** observabilidade real, testes de carga, suporte/privacidade, operação de incidentes, cotas, convites controlados, pesquisa qualitativa e correções por telemetria agregada.

**Gate de saída F2:** sem incidentes críticos abertos, SLO e orçamento observados, consentimentos operacionais, feedback de usuários suficiente para priorizar melhorias e economia unitária estimada.

### F3 — Profundidade e monetização (P2)

Orientação vocacional não clínica, microtreinamentos com curadoria, medalhas, termômetro salarial com dados licenciados, IA com voz opcional, pagamentos somente após validação de cobrança e suporte.

**Gate de saída F3:** cada módulo possui método, fonte, auditoria e testes específicos; limites declarados.

### F4 — Integrações e expansão (P3)

LinkedIn OAuth/postagens aprovadas, novos job providers, integrações de calendário, conteúdo em espanhol/inglês, análise de viabilidade de América do Sul, institucional/B2B e discussão de menores com salvaguardas adequadas.

## 2. Backlog mestre de épicos

| ID | Épico | Prior. | Depende de | Critério de aceite resumido |
|---|---|---|---|---|
| EP-00 | Baseline/CI/ambientes | P0 | código atual | CI reproduzível, backups, documentação versionada |
| EP-01 | Identidade SaaS e contas | P0 | EP-00 | e-mail, reset, antiabuso, isolamento completo |
| EP-02 | Privacidade e dados | P0 | EP-01 | export/delete/consentimento/retention |
| EP-03 | Staging e operação | P0 | EP-00 | PostgreSQL/HTTPS/alertas/restore |
| EP-04 | Career Goals v2 | P1 | EP-01 | objetivos versionados, sem quebrar DNA |
| EP-05 | Inteligência de mercado | P1 | EP-03, fontes | contratos, QA real, proveniência e quotas |
| EP-06 | Career Gap visual | P1 | EP-04, EP-05 | gráfico+tabela com amostra/versão |
| EP-07 | Plano de carreira | P1 | EP-04, EP-06 | cronograma editável, recursos revisados |
| EP-08 | AI Gateway e avaliações | P0/P1 | EP-02, EP-03 | cotas/custos/consentimento/eval harness |
| EP-09 | Entrevista textual | P1 | EP-08 | rubrica explicável, sessão e plano de melhoria |
| EP-10 | Currículos ATS/humano | P1 | DNA, documentos | exportações validadas e revisão humana |
| EP-11 | UX e acessibilidade | P1 | EP-04…10 | mobile, teclado, sem cor exclusiva |
| EP-12 | Orientação vocacional | P2 | EP-02, metodologia | limites não clínicos e tradução/licença |
| EP-13 | Microlearning/badges | P2 | EP-07, conteúdo | revisão editorial, >75%, não certificação |
| EP-14 | Termômetro salarial | P2 | fontes licenciadas | intervalo e comparação com metodologia |
| EP-15 | Pagamento e planos | P2 | F2, pricing validado | checkout seguro, webhooks, cancelamento |
| EP-16 | LinkedIn | P3 | permissão formal | rascunho→OAuth→publicação aprovada |
| EP-17 | DISC / estilos | P3 | gate jurídico/metodológico | não lançar teste sem autorização |
| EP-18 | Internacionalização | P3 | produto BR validado | es/en, dados regionais e QA cultural |

## 3. User stories candidatas para as duas primeiras iterações

| ID | História | Aceite mínimo |
|---|---|---|
| US-001 | Como operador, quero branch de evolução sem alterar produção | baseline commit/tag anotado e testes verdes |
| US-002 | Como desenvolvedor, quero executar testes com dois usuários | fixtures independentes e verificações de propriedade |
| US-003 | Como usuário, quero recuperar minha senha por e-mail | token único, expiração, sem enumeração, sessões revogáveis |
| US-004 | Como usuário, quero excluir meus dados | remoção comprovada de módulos privados e política de backups |
| US-005 | Como usuário, quero objetivo de carreira ativo | edição versionada e histórico preservado |
| US-006 | Como usuário, quero saber de onde vem meu gap | tabela com amostra, fontes, período, regra de cálculo |
| US-007 | Como usuário, quero ver o gap em teia | gráfico acessível e mesma informação em tabela |
| US-008 | Como usuário, quero criar plano por prazo | timeline com pré-requisitos e carga semanal |
| US-009 | Como usuário, quero feedback de entrevista em texto | rubrica, trechos justificadores, sessões privadas |
| US-010 | Como usuário, quero escolher modelo de currículo | ATS e humano com conteúdo factual revisável |

## 4. Dependências críticas

- Career Gap **não** depende de voz/vídeo nem de DISC.
- Plano pode começar com dados do DNA e skills mesmo com poucas vagas, exibindo menor confiança.
- Entrevista depende de IA real testada e custo operacional; não deve ser tomada como avaliação psicométrica.
- Termômetro não é lançado sem fontes de salário comparáveis.
- LinkedIn automático não bloqueia lançamento: rascunhos e copiar atendem parte da necessidade.
- F0 segurança/contas/infra é **bloqueador** para abertura pública, ainda que F1 tenha protótipos prontos.

## 5. Critérios para alterar prioridade

Risco urgente de segurança supera novos recursos. Resultados de pesquisa com usuários podem mudar F1/F3, desde que a decisão seja registrada. Nenhum épico muda de `planejado` para `concluído` com base apenas em screenshot ou resposta de IA; requer tests, revisão, métricas e evidência.
