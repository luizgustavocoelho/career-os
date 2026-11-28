# 02 — PRD e requisitos funcionais

**Status:** proposta v0.1. Cada requisito deve virar issue e receber evidência de teste antes de mudar de `planejado` para `implementado`.

## 1. Escopo do primeiro beta comercial

**Obrigatório:** contas públicas seguras 18+, Career DNA, vagas reais auditáveis, Career Gap visual, plano de carreira editável, simulação de entrevista por texto com rubrica, currículos profissional/ATS, exportação/exclusão de dados, controle de custo IA e infraestrutura permanente.

**Fora do primeiro beta:** DISC, voz/vídeo, postagens automáticas, termômetro salarial se não houver fonte comparável confiável, trilhas IA sem revisão editorial, expansão a menores, pagamentos avançados se o primeiro beta for gratuito.

## 2. Requisitos comuns de todos os módulos

- **FR-001 — Identidade única:** ações autenticadas usam `user_id` do servidor e não aceitam troca de proprietário via request.
- **FR-002 — Dados versionados:** atualização de DNA/objetivo preserva versão para reavaliar recomendações.
- **FR-003 — Transparência:** score/insight exibe fórmula/critério resumido, fontes, data da amostra e incerteza.
- **FR-004 — Reversibilidade:** usuário pode editar objetivos, remover evidências incorretas e abandonar plano.
- **FR-005 — Consentimento contextual:** cada integração com terceiros e envio de dados para IA informa finalidade e oferece controle apropriado.
- **FR-006 — Sem fabricação:** não afirmar habilidade, conquista, salário, curso ou vaga sem evidência.
- **FR-007 — Acessibilidade:** teclado, foco visível, sem dependência exclusiva de cor e descrição textual de gráficos.
- **FR-008 — Tratamento de falhas:** indisponibilidade de IA/API não oculta dados anteriores nem cria respostas fictícias.

## 3. Módulos: contrato de produto

### M01 — Career DNA / Evidence Engine (base existente; evoluir)

**Entrada:** perfil, experiência, competências, interesses, idiomas, portfólio, objetivos, evidências.  
**Saída:** perfil versionado e grau de cobertura por dimensão, sem assumir validação independente.  
**FR-101:** permitir múltiplos objetivos e selecionar um objetivo ativo, mantendo histórico.  
**FR-102:** vincular evidências com autor declarado, data, tipo, URL, status de revisão e nível de confiança.  
**FR-103:** importar currículo como sugestão editável; não substituir DNA automaticamente.  
**AC-101:** alterar uma skill torna análises dependentes obsoletas e gera recálculo idempotente.  
**AC-102:** excluir evidência diminui o suporte declarado de skill sem apagar outras evidências.  
**AC-103:** nenhum dado de outro usuário aparece mesmo manipulando IDs de URL/API.

### M02 — Radar e inteligência de vagas (base existente; ampliar)

**Entrada:** termo/cargo, localização, remoto, senioridade, idiomas, fontes ativadas.  
**Saída:** vagas deduplicadas com proveniência, data quando conhecida, links originais, status de atualização.  
**FR-201:** integrações permitidas por contrato, ativadas por configuração e quota.  
**FR-202:** filtros de modalidade e salário não descartam silenciosamente vagas com atributo desconhecido.  
**FR-203:** busca manual e periódica com resumo de falhas por provedor.  
**AC-201:** um anúncio repetido mantém histórico e atribuição de proveniência; merges conservadores.  
**AC-202:** ausência de chave mostra mensagem específica sem lista falsa.  
**AC-203:** teste com respostas reais autorizadas antes de liberar integração em produção.

### M03 — Career Gap e gráfico de teia (evolução nova)

**Entrada:** objetivo, vagas relevantes deduplicadas, requisitos, habilidades/evidências.  
**Saída:** radar chart 4–8 dimensões, cobertura, tamanho da amostra, lista de gaps com fontes e prioridades.  
**FR-301:** permitir alternar região, cargo, janela temporal e filtros; invalidar gráfico quando mudar amostra.  
**FR-302:** distinguir `não informado`, `declarado`, `com evidência` e `avaliado por exercício` sem equipará-los.  
**FR-303:** ordenar ações por frequência de requisitos × criticidade × distância de habilidade × viabilidade de aprendizado; fórmula e pesos versionados.  
**AC-301:** amostra insuficiente (limiar inicial configurável, proposta 20 vagas qualificadas) mostra aviso e não faz generalizações.  
**AC-302:** gráfico possui tabela alternativa acessível e permite ver vagas que sustentam cada dimensão.  
**AC-303:** números são reproduzíveis a partir de snapshots, nunca calculados diretamente pela IA.

### M04 — Plano de carreira com horizonte (novo)

**Entrada:** cargo/destino, prazo, horas semanais, orçamento, inglês e contexto do usuário, gaps e preferências.  
**Saída:** marcos sequenciados, dependências, carga estimada, links revisados e datas previstas editáveis.  
**FR-401:** detectar incompatibilidade entre prazo/tempo disponível e carga sugerida, oferecendo cenários alternativos.  
**FR-402:** tarefa tem objetivo, pré-requisitos, critério de conclusão, recurso externo com `checked_at`, estado e evidência.  
**FR-403:** ao mudar objetivo, recalcular proposta sem apagar histórico concluído; aplicar mudanças somente após confirmação.  
**FR-404:** links de cursos recebem verificação de validade e tipo de acesso (gratuito, freemium, pago).  
**AC-401:** usuário pode criar, remarcar, pular, substituir e concluir ações.  
**AC-402:** nenhum prazo aparece como garantia de aprendizado/emprego.  
**AC-403:** plano funciona em modo sem IA com templates básicos, desde que o contexto seja suficiente.

### M05 — Simulador de entrevistas com IA (novo, reaproveita entrevistas/Coach)

**Entrada:** vaga/cargo, senioridade, idioma, modalidade, tipo, tempo e consentimento.  
**Saída:** perguntas, transcrição textual, feedback por dimensão, exemplos de melhoria e tarefas no plano.  
**FR-501:** primeira versão é **texto**; voz e vídeo são posteriores e opt-in.  
**FR-502:** rubrica explícita com escala ordinal 0–4, trechos que sustentam notas e opção de contestação.  
**FR-503:** cenários comportamental, técnico, situacional; não inferir emoções, personalidade, etnia ou deficiência.  
**FR-504:** usuário pode apagar sessão, transcrição e feedback conforme política de retenção.  
**AC-501:** cada nota cita resposta/pergunta observada; pergunta ignorada vira `não avaliado`, não zero automático.  
**AC-502:** feedback não promete probabilidade de aprovação nem afirma que a IA representa recrutador real.  
**AC-503:** rubricas humanas de referência e teste de consistência devem superar limiares definidos antes do beta.

### M06 — Orientação de carreira e transição (novo)

**Entrada:** interesses, valores ocupacionais, contexto, restrições, escolaridade e expectativas, por adesão voluntária.  
**Saída:** possíveis áreas e ocupações, razões, fontes, próximos passos de exploração e opção de discordar.  
**FR-601:** oferecer questionário exploratório não clínico e opções sem teste.  
**FR-602:** se integrar instrumento de terceiro (ex. O*NET), registrar licença, idioma, validade para público-alvo e escopo de API.  
**FR-603:** não enquadrar resultado como perfil psicológico, vocação única ou decisão de contratação.  
**AC-601:** duas pessoas com interesses idênticos podem receber opções distintas quando preferências/contexto diferirem, com justificativa.  
**AC-602:** menores não acessam questionários e processamento reservado a públicos maiores até gate específico.

### M07 — Currículos contextualizados (evolução)

**Entrada:** DNA, vaga-alvo, fatos selecionados, idioma, objetivo de leitura.  
**Saída:** modo `ATS` simples e modo `humano` editorial, ambos revisáveis e exportáveis.  
**FR-701:** preservar linhagem de evidências e não inventar números/cargos/empresas.  
**FR-702:** templates ATS com texto extraível, hierarquia clara e sem elementos essenciais em imagem; template humano mais visual.  
**FR-703:** oferecer prévia e declaração de que compatibilidade varia por ATS.  
**AC-701:** o texto exportado e reextraído preserva nomes de seções e fatos.  
**AC-702:** DOCX/PDF são inspecionados visualmente e em dispositivos diferentes antes do lançamento.  
**AC-703:** exportação só ocorre após aprovação do usuário.

### M08 — LinkedIn inteligente (novo, integração condicionada)

**Entrada:** texto do perfil colado pelo usuário ou acesso expressamente autorizado, objetivos editoriais, calendário.  
**Saída:** recomendações editáveis de headline/about, rascunhos, calendário e sugestões de datas relevantes.  
**FR-801:** lançar primeiro modo copiar/colar e rascunhos, sem OAuth obrigatório.  
**FR-802:** publicar só com escopos e aprovação válidos e ação explícita do usuário por publicação; automatização opcional posterior.  
**FR-803:** datas comemorativas são sugestões, nunca postagem automática sem consentimento granular e cancelamento.  
**AC-801:** conectores desativados mantêm geração local de rascunhos.  
**AC-802:** tokens OAuth criptografados/rotacionáveis, revogação e trilha de auditoria.  
**AC-803:** não raspar perfil público/feeds e não representar acesso indisponível como concedido.

### M09 — Termômetro de carreira (novo, dependente de dados)

**Entrada:** cargo, localidade, senioridade, regime (CLT/PJ), remuneração informada voluntariamente e fontes estatísticas.  
**Saída:** intervalo de referência e comparação explicada com tamanho/amostra/data/limitações.  
**FR-901:** nunca misturar bruto CLT e faturamento PJ sem metodologia de equivalência explícita.  
**FR-902:** não comparar valores de ano/região/moeda diferentes sem ajuste documentado.  
**AC-901:** quando não houver base suficiente, exibir `sem comparação confiável` sem inventar percentil.  
**AC-902:** informações salariais pessoais nunca são exibidas a outros usuários.

### M10 — Microtreinamentos e medalhas (novo)

**Entrada:** gap escolhido, duração, nível, objetivo, conteúdo de referência licenciado/verificável.  
**Saída:** microaula revisada, quiz, explicações, tentativas e medalha interna.  
**FR-1001:** itens e gabaritos possuem fonte, versão e revisão editorial antes de catálogo público.  
**FR-1002:** medalha por desempenho **estritamente maior que 75%** (regra solicitada; arredondamentos definidos de forma transparente).  
**FR-1003:** quizzes com acessibilidade e mecanismo antirrepetição trivial; prova externa de domínio não é inferida de um quiz curto.  
**AC-1001:** 3/4 = 75% não recebe medalha; 4/5 = 80% recebe, considerando mesma regra e peso igual.  
**AC-1002:** a medalha é rotulada como `conclusão interna CareerOS`, nunca certificação oficial.

### M11 — Estilos comportamentais / DISC (exploração futura)

**FR-1101:** não aplicar/reproduzir instrumentos psicológicos privativos sem base legal e profissionais habilitados.  
**FR-1102:** qualquer autorreflexão não clínica exige transparência sobre validade e limites; não usar para excluir candidatos ou predizer sucesso.  
**AC-1101:** avaliação jurídica/metodológica e licença aprovadas **antes** de escrever questionário.  
**Estado:** hipótese; não lançar automaticamente como `teste DISC`.

## 4. Requisitos não funcionais para beta público

| ID | Tema | Requisito verificável |
|---|---|---|
| NFR-01 | Isolamento | testes negativos automatizados de IDOR em todas as novas rotas |
| NFR-02 | Disponibilidade | health/readiness, alertas e runbook; SLO inicial a definir com infraestrutura contratada |
| NFR-03 | Desempenho | orçamento p95 por fluxo medido em staging; evitar prometer número antes de medir |
| NFR-04 | Segurança | HTTPS, cookies Secure, CSRF, rate limit, gestão de segredos, dependências auditadas |
| NFR-05 | Privacidade | exportação e exclusão integral de conta; retenção e subprocessadores documentados |
| NFR-06 | IA | orçamento por conta e operação, cache, schemas, avaliação de regressões e fallback |
| NFR-07 | Acessibilidade | WCAG 2.2 AA como objetivo de QA; verificar com navegação manual e automatizada |
| NFR-08 | Observabilidade | IDs de requisição, latência, falhas por provider, custo IA, incidentes sem PII em logs |
| NFR-09 | Backup | backups cifrados, teste periódico de restore e RPO/RTO definidos antes do go-live |
| NFR-10 | Portabilidade | downloads dos dados autorizados, formato estável e documentação de migração |

## 5. Regra de aceite de qualquer história

Uma história só está pronta quando possui comportamento observável, resposta ao erro/estado vazio, teste de autenticação/autorização, sem vazamento de segredo, interface responsiva/acessível, logs sem PII, documentação atualizada e evidência de CI verde. Integradores externos exigem também teste manual real autorizado e verificação contratual.
