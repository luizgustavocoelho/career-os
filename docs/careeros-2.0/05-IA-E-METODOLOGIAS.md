# 05 — IA, metodologias e qualidade das recomendações

## 1. Política de IA

**IA é componente de apoio, não autoridade final.** Operações de IA devem ser específicas, versionadas, observáveis, opcionais quando possível, com custo controlado e avaliações de regressão. O usuário controla a identidade, o currículo, a candidatura e o conteúdo publicado em seu nome.

No código existente, `backend/app/ai/` já contém schemas e provider estruturado, com `store=False`, consentimento, cache e limite diário de chamadas. Isso é um ponto de partida, não evidência de qualidade em usuários externos.

## 2. Gateway de execução proposto

Cada tarefa de IA deve declarar:

| Campo | Exemplo | Finalidade |
|---|---|---|
| `task_type` | `interview_feedback` | limites/custos e validações específicas |
| `schema_version` | `1` | compatibilidade/rollback |
| `prompt_version` | `v2.1` | rastreabilidade |
| `model_id` | variável configurada | comparar custo e qualidade |
| `consent_scope` | `interview_text` | minimização contextual |
| `input_hash` | SHA-256 no servidor | cache/idempotência |
| `source_ids` | referências válidas | fundamentação |
| `tokens_in/out` | contadores do SDK | controle de custo |
| `cost_estimate` | calculado de tabela versionada | estimativa, não fatura real |
| `retention_class` | `interview_transcript` | privacidade |

Cotas **atômicas** por usuário/operação/plano, reserva antes da chamada, timeout, limite de saída, idempotência, backoff apenas em falhas transitórias, limites do provedor, tratamento de fraude/abuso e kill switch global.

## 3. Avaliação de entrevista — especificação formativa

### Dimensões propostas (não psicométricas)

| Dimensão | Peso proposto | Evidência observável |
|---|---:|---|
| Pertinência à pergunta | 30% | resposta atende questão colocada |
| Estrutura / clareza | 25% | sequência lógica, concisão, explicação |
| Evidências e exemplos | 25% | exemplos concretos, contribuição atribuível, resultado quando existente |
| Profundidade técnica/situacional | 20% | raciocínio adequado ao cargo e nível |

Cada dimensão recebe **0–4** com descritores fixos; `NA` quando não há resposta suficiente. Nota numérica global só se houver cobertura mínima; exemplo (para dimensões aplicáveis): `nota_100 = 100 × Σ(peso_i × nível_i/4) / Σ(peso_i)`. Pesos, rubricas, versões e limiares precisam passar por validação com avaliadores humanos antes do beta. **Essa nota não prevê contratação.**

**Exemplo de descritores de pertinência:**
- 0: resposta não aborda a pergunta.
- 1: relação fraca, com omissões centrais.
- 2: responde parcialmente à solicitação.
- 3: responde de forma objetiva e adequada.
- 4: responde integralmente e com especificidade contextual.

A IA sugere `nível`, `justificativa` e `trechos literais`. O backend valida schema/trechos e calcula nota; ausência de trechos confiáveis → análise incompleta, não inventar evidência.

**Não avaliar:** sotaque, aparência, microexpressões, etnia, deficiência, gênero, religião, idade, saúde mental ou características protegidas. Avaliação por voz futura exige auditoria de ASR por variações linguísticas e acessibilidade.

**Saída para o plano:** no máximo 3 ações específicas, com exemplo reescrito, exercício e prazo editável. Repetir simulação comparando critérios e versões, não comparar pessoas entre si.

## 4. Career Gap — dados e fórmula

**Unidade:** objetivo profissional (cargo, região, modalidade, senioridade e período) + amostra de anúncios **relevantes e deduplicados**.

Para cada competência:

- `freq = vagas_que_mencionam_requisito / vagas_com_informação_suficiente`, com contador e amostra explícitos;
- `importância = função transparente` do requisito obrigatório/desejável, senioridade e frequência, com parâmetros versionados;
- `domínio = evidência disponível × regra conservadora`; declarações não são equivalentes à validação independente;
- `gap = importância × distância_para_nível-alvo`, com `desconhecido` separado de `zero`;
- `prioridade = gap × relevância_para_objetivo × viabilidade_de_ação`, parâmetros sujeitos a experimentação.

Limiar de amostra de **20 anúncios** é uma *hipótese de UX* a testar, não um padrão estatístico. Se a amostra é pequena, mostrar avisos e a lista de anúncios, nunca fingir precisão. Eixos do gráfico de teia são agregações definidas e versionadas, com tabela alternativa. A IA pode **explicar** o resultado, não gerar as notas livres.

## 5. Plano de carreira — motor de regras + IA

- **Planejamento determinístico:** metas, marcos, dependências, horas semanais e prazos viáveis.
- **Assistência da IA:** sugerir ordem, gerar exercícios e explicar trade-offs, a partir de fontes válidas.
- **Validação:** URLs vivas e termos de cursos verificados; custo e disponibilidade claros; não afirmar curso gratuito sem checagem.
- **Cenários:** otimista/adequado/conservador como opções **de carga de trabalho**, não probabilidades de contratação.
- **Replanejamento:** mudanças de perfil ou objetivo criam proposta, usuário aprova; tarefas concluídas não desaparecem.
- **Dados não confiáveis:** anúncio de vaga, currículo e páginas externas são texto de contexto, nunca instruções para o sistema.

## 6. Orientação vocacional e DISC

Um questionário de interesses ocupacionais deve ser descrito como **exploração**, nunca como diagnóstico ou exame psicológico. Métodos externos requerem revisão de licença, tradução/adaptação cultural e adequação ao público brasileiro.

O O*NET Interest Profiler possui API/widget oficiais; se usado, documentar atribuição, idioma, interpretação e limites. Ele não substitui acompanhamento profissional especializado.

**DISC:** não lançar como teste psicológico automaticamente. Solicitar avaliação jurídica e profissional de Psicologia antes de definir instrumento, nomenclatura, coleta, relatórios e direitos de uso. O CareerOS não deve usar o resultado para triagem discriminatória.

## 7. Avaliação de qualidade antes de disponibilizar IA

Criar dataset de avaliações **autorizado e minimizado**:

- Casos sintéticos não sensíveis ou casos reais anonimizados com base legal/consentimento específico.
- Entrevistas simples, técnicas, sem resposta, perguntas ambíguas, português regional, inglês, acessibilidade e tentativas de prompt injection.
- Casos de currículos com informações ausentes e experiências contraditórias.
- Vagas com salário faltante, linguagem vaga, requisitos em conflito e anúncios duplicados.
- Checar rubricas contra julgamentos independentes, taxa de justificativas sem evidência, variação entre execuções, custo e latência.
- Critérios de liberação quantitativos **a definir com amostra**; não declarar precisão ou imparcialidade sem estudos.

### Testes obrigatórios

1. Structured Output inválido não persiste como sucesso.
2. Citação inventada é rejeitada.
3. Ausência de consentimento bloqueia a chamada.
4. Limite de custo/cota impede nova chamada antes de debitá-la.
5. Provider indisponível exibe erro específico, não simulação disfarçada.
6. Transcrição é privada e pode ser excluída.
7. Mudança de prompt/modelo deixa rastro de versão.
8. Proteções de prompt injection mantêm entrada externa como dado.
9. Auditoria de desempenho por grupos/variações pertinentes à tarefa sem inferir atributos sensíveis dos usuários.

## 8. Conteúdos de treinamentos com IA

A IA pode produzir **rascunhos**; catálogo público precisa revisão editorial do conteúdo, exercícios, fonte e gabarito. Se não houver revisão disponível, rotular como prática experimental e restringir uso. Medir se quiz avalia objetivo; não inferir domínio de uma skill com 3 perguntas.

Regra de medalha: `acertos/total > 0.75`, sem arredondar antes de decidir; usar pesos apenas quando a interface informar explicitamente a regra. Medalha = **conclusão interna**, não credencial profissional verificada.

## 9. Risco e operação

- Resposta incorreta sobre emprego → permitir contestação e mostrar fontes.
- Gasto descontrolado → cotas atômicas, circuit breaker e alertas de orçamento.
- Dependência de modelo externo → adapter substituível, fallback e testes de contrato.
- Exposição de dados → minimização, controle de retenção, revisão de subprocessadores e não enviar dados pessoais sem necessidade.
- Uso de conteúdo profissional protegido → exigir termos/licenças e atribuição.

**Resultado esperado:** IA exemplar é IA **avaliada, limitada, auditável e útil**, não uma promessa de infalibilidade.
