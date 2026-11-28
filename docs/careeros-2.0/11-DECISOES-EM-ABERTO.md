# 11 — Registro de decisões (ADR + questões abertas)

**Regra:** não converter recomendação em decisão aprovada automaticamente. Cada ADR exige contexto, alternativas, decisão, consequências, data e responsável. As propostas abaixo aguardam aprovação.

## 1. ADRs propostas

### ADR-2.0-001 — Preservar monólito modular
- **Status:** proposta.
- **Contexto:** backend FastAPI já separa routers, serviços e domínio; microserviços aumentariam operação prematuramente.
- **Proposta:** monólito modular + worker independente; interfaces por módulo.
- **Alternativas:** microserviços, monólito sem fronteiras.
- **Consequência:** menor custo e simplicidade; requer disciplina de acoplamento e performance.

### ADR-2.0-002 — Career DNA como fonte de fatos
- **Status:** proposta.
- **Proposta:** fatos e evidências versionados pertencem ao usuário; serviços de IA/Gap/Plan consomem snapshots imutáveis; inferências são separadas de fatos declarados.
- **Consequência:** transparência, mais metadados e recálculo.

### ADR-2.0-003 — Score/gap determinístico, IA interpretativa
- **Status:** proposta, consistente com a arquitetura existente.
- **Proposta:** regras de priorização reproduzíveis, com fonte/amostra/versão; IA explica e oferece ações.
- **Consequência:** reduz respostas inconsistentes e impede tratar pontuação como probabilidade de contratação.

### ADR-2.0-004 — Beta 18+ e expansão por etapas
- **Status:** proposta.
- **Motivação:** reduzir complexidade inicial de políticas para menores, sem declarar encerrada a análise legal.
- **Consequência:** jornada para adolescentes será projetada em fase específica.

### ADR-2.0-005 — Começar entrevistas por texto
- **Status:** proposta.
- **Motivação:** melhor controle de custos, privacidade e avaliação; voz/vídeo acrescentam complexidade.
- **Consequência:** experiência menos imersiva no beta, mas mais verificável.

### ADR-2.0-006 — Dados de terceiros somente com autorização
- **Status:** proposta.
- **Proposta:** provider só entra na produção após validação de licenciamento, quotas, contratos e teste real.
- **Consequência:** cobertura inicial menor, porém sustentável e auditável.

### ADR-2.0-007 — Não habilitar publicação social por padrão
- **Status:** proposta.
- **Proposta:** lançar rascunhos e revisão; OAuth/postagem só quando permissões e governança existirem.
- **Consequência:** reduz risco reputacional e de violação dos termos.

### ADR-2.0-008 — Produção PostgreSQL e backups testados
- **Status:** proposta compatível com decisão anterior.
- **Proposta:** staging/prod isolados, HTTPS, logs mínimos, restauro exercitado.
- **Consequência:** custo fixo operacional necessário para SaaS.

## 2. Decisões de negócio pendentes

| ID | Decisão | Opção inicial sugerida | Como decidir |
|---|---|---|---|
| DEC-01 | Marca final e domínio | CareerOS provisório | disponibilidade jurídica, domínio e marca |
| DEC-02 | Público beta | adultos P1/P2 no Brasil | entrevistas de descoberta |
| DEC-03 | Free/Pro/Premium | preços experimentais de 08 | intenção + custos reais |
| DEC-04 | Hosting e pagamentos | fornecedor a escolher | segurança, custo, suporte e cobrança BR |
| DEC-05 | Modelo IA | configurável por tarefa | avaliação de qualidade/custo |
| DEC-06 | Termo de avaliação de entrevista | "feedback formativo" | pesquisa de compreensão e revisão jurídica |
| DEC-07 | Framework de interesses | O*NET ou questionário exploratório próprio | licença, cultura, metodologia e especialistas |
| DEC-08 | DISC | não implementar no beta | parecer jurídico/metodológico |
| DEC-09 | Meta de latência/SLO | definir após benchmarks | medir staging |
| DEC-10 | Retenção de entrevistas | configurar após análise | LGPD, valor, custo e risco |
| DEC-11 | Primeira fonte ampla de vagas | Jooble BR se aprovado | contrato, cobertura, custo e confiança |
| DEC-12 | Fontes de salário | só bases comparáveis | levantamento e validação metodológica |
| DEC-13 | Relação com escolas/menores | fase posterior | avaliação legal e de proteção |
| DEC-14 | Publicação no LinkedIn | revisão manual inicial | autorização de API e pesquisa de risco |
| DEC-15 | Monetização inicial | beta gratuito controlado | validar valor antes de cobrar |

## 3. Riscos iniciais

| ID | Risco | Severidade | Resposta |
|---|---|---|---|
| RISK-01 | vazamento multiusuário | crítica | testes de ownership/IDOR e auditoria pré-beta |
| RISK-02 | gasto IA maior que receita | alta | cotas e kill switch, medição granular |
| RISK-03 | uso não autorizado de dados de vagas | alta | contratos e proveniência por provider |
| RISK-04 | recomendação profissional enganosa | alta | explicabilidade, fonte, incerteza e contestação |
| RISK-05 | uso indevido de avaliação psicológica | alta | gate metodológico/CFP |
| RISK-06 | mercado salarial enviesado | média/alta | faixa, fonte, amostra e recusa de inferência |
| RISK-07 | UX muito ampla sem valor | alta | beta focado e testes com P1/P2 |
| RISK-08 | custo operacional de muitos módulos | alta | fases, feature flags, monólito modular |
| RISK-09 | dados pessoais em IA e analytics | crítica | minimização e consentimento contextual |
| RISK-10 | promessa de resultado profissional | alta | linguagem não determinística e revisão editorial |

## 4. Ritual de decisão

- Um owner propõe mudança com impacto em UX, dados, custo, risco e critérios de aceite.
- Revisão técnica/privacidade de decisões sensíveis.
- Registrar versão/data e vincular issues/PRs.
- Se não houver evidência, marcar **hipótese** e planejar experimento.

**Registro inicial:** nenhum owner definitivo atribuído; o ideal é o usuário definir responsáveis por produto, engenharia, conteúdo, segurança e operação à medida que houver equipe.
