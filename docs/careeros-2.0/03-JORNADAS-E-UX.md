# 03 — Jornadas, navegação e experiência

## 1. Arquitetura de informação proposta

Não romper URLs atuais imediatamente. Adotar navegação gradual com aliases e feature flags.

```text
CareerOS
├── Hoje (dashboard, primeira ação, evolução recente)
├── Descobrir
│   ├── Explorar carreiras
│   └── Orientação de interesses (18+, quando validada)
├── Planejar
│   ├── Career DNA + Evidências
│   ├── Career Gap (gráfico de teia + tabela)
│   ├── Plano de Carreira (timeline)
│   └── Termômetro (quando dados autorizarem)
├── Evoluir
│   ├── Trilhas e treinamentos
│   ├── Quizzes e medalhas
│   └── Simulador de entrevista
├── Conquistar
│   ├── Opportunity Radar
│   ├── Candidaturas e follow-ups
│   ├── Entrevistas agendadas
│   └── Currículos e documentos
├── Crescer
│   ├── LinkedIn e presença profissional
│   └── Mudança de cargo / transição
└── Conta
    ├── Privacidade, consentimentos e conexões
    ├── Exportar e excluir conta
    └── Plano/consumo de IA
```

**Rotas atuais preservadas:** `/profile`, `/radar`, `/documents`, `/settings` e equivalentes continuam operacionais; novos caminhos podem coexistir antes de qualquer migração de links.

## 2. Jornada J1 — Pessoa sem direção definida

1. Entrar e escolher "Quero explorar possibilidades".
2. Responder perguntas opcionais sobre interesses/valores; ver estimativa de duração, metodologia e limites.
3. Receber **várias possibilidades**, com descrição de ocupações, requisitos e fontes, não uma profissão única.
4. Comparar preferências e restrições (localização, orçamento, carga horária, acessibilidade).
5. Favoritar uma direção e converter em objetivo **editável** do Career DNA.
6. Gerar primeiro plano curto; evitar exigir currículo de quem ainda não trabalhou.

**Primeiro momento de valor:** selecionar uma área e receber três ações viáveis com explicação.

## 3. Jornada J2 — Início de carreira

1. Cadastrar projetos e evidências; importar currículo com revisão.
2. Configurar busca real por cargo/região/remoto.
3. Receber vagas deduplicadas e origem confiável.
4. Abrir comparativo da vaga, com score/coverage e requisitos desconhecidos separados.
5. Visualizar lacunas e criar plano com prazo de preferência.
6. Gerar currículo ATS ou humano e revisar antes de exportar.
7. Simular entrevista e incorporar feedback ao plano.
8. Registrar candidatura e acompanhar eventos e follow-ups.

**Critério UX:** nenhuma ação obrigatória exige preencher todo o Career DNA; app mostra valor parcial e qualidade da cobertura.

## 4. Jornada J3 — Transição/ascensão

1. Registrar função atual e um objetivo futuro, sem pressupor desemprego.
2. Mapear experiências transferíveis e restrições de tempo.
3. Analisar requisitos do cargo-alvo com dados de vagas.
4. Construir plano dependente de disponibilidade semanal.
5. Ver termômetro salarial apenas se comparável e com fonte suficiente.
6. Reavaliar após aprendizado, nova evidência ou mudança de cargo.

**Critério UX:** plano pode incluir promoção interna, mudança de área, pausa, estudo ou manutenção da carreira; não pressionar candidatura.

## 5. Jornada J4 — Preparação para entrevista

1. Escolher candidatura ou cargo e tipo de entrevista.
2. Ver aviso sobre avaliação formativa, consentimento e limites.
3. Interagir pergunta por pergunta, salvar rascunho quando aplicável.
4. Ver rubrica e trechos das respostas que fundamentam feedback.
5. Contestar/editar observações, apagar sessão ou registrar melhorias no plano.

**Estados:** sem IA configurada, cota atingida, resposta interrompida, conexão perdida, sessão vazia, rubrica insuficiente e conteúdo de risco — todos com mensagem específica e opção segura.

## 6. Componentes de produto reutilizáveis

- **Cartão de evidência:** título, origem, link, data, autoria declarada, status e uso em recomendações.
- **Componente de confiança:** amostra, atualização, dados ausentes, fonte, versão do algoritmo.
- **Painel de explicação:** "por que esta recomendação?", trechos de vagas, alternativas.
- **Timeline de plano:** objetivo, marco, tarefa, data, horas estimadas, pré-requisitos, recurso, progresso, estado.
- **Gráfico de teia:** eixos configuráveis e escala consistente, com tabela, ferramenta de leitura por teclado e números explícitos.
- **Painel de consentimento:** que dados serão enviados, provedor, finalidade, opção de não usar.
- **Estado de dependência externa:** sem chave, sem permissão, indisponível, quota atingida, dados desatualizados.

## 7. Design, linguagem e acessibilidade

- Manter identidade visual clara e serena; contrastes verificados, componentes consistentes e sem excesso de "painéis de IA".
- A navegação deve funcionar em desktop e mobile; gráficos com tabela textual alternativa.
- Não usar apenas verde/vermelho para desempenho ou compatibilidade; títulos e texto precisam explicar.
- Formularios com auto-salvamento **somente** quando explicitamente indicado; caso contrário exibir "não salvo" e confirmação de persistência.
- Evitar textos como "Você não serve para esta vaga". Preferir "Há requisitos ainda não comprovados".
- Não apresentar o resultado vocacional, DISC ou entrevista como diagnóstico, contratação provável ou traço definitivo.
- Idiomas preparados por chaves i18n, começando pt-BR; não hardcode de BRL ou CLT em lógica de domínio.

## 8. Métricas instrumentadas na UI (sem rastrear conteúdo sensível)

Eventos propostos: `objective_selected`, `first_action_created`, `plan_action_completed`, `gap_explanation_opened`, `resume_exported`, `interview_simulation_completed`, `job_saved`, `job_application_recorded`.

Registrar IDs pseudônimos e atributos estritamente necessários; **não** enviar texto de currículo, transcrição, resposta vocacional, salário ou conteúdo de conversa para analytics genéricos.

## 9. Protótipos que devem ser desenhados antes de programar

1. Dashboard por objetivo de carreira.
2. Gap com gráfico + tabela e notas de qualidade.
3. Planejador com timeline e dependências.
4. Entrevista textual com relatório e plano de melhoria.
5. Seletor de modelo de currículo e preview.
6. Privacidade: consentimentos e exportação/exclusão.

Cada protótipo precisa de fluxo mobile, loading/empty/error, teclado e textos reais em português.
