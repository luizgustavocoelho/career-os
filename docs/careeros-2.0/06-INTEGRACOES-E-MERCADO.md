# 06 — Integrações e inteligência de mercado

**Revisão documental:** 15/11/2026. Autorização de API, preços, limites, políticas e direitos de redistribuição podem mudar. Revalidar antes de contratar, integrar, armazenar ou monetizar dados.

## 1. Inventário: código existente × evolução proposta

| Provedor | Base atual documentada | O que falta para SaaS público |
|---|---|---|
| Greenhouse | boards públicos cadastrados | seleção de empresas, cobertura, atribuição, limites e QA real |
| Lever | boards públicos cadastrados | seleção de empresas, limites e monitoramento |
| Jooble | adapter regional `br` com chave | chave comercial, testes reais, termos, quotas e atribuição |
| Adzuna | avaliado, não implementado | avaliação de licença comercial, contrato e implementação |
| LinkedIn/Indeed/Glassdoor/Catho | sem coleta autorizada no projeto | parceria/API formal; **não** prometer cobertura até obter acesso |
| LinkedIn social | não implementado | rascunhos primeiro, OAuth/permissões se aprovadas |
| Cursos | catálogo não implementado | fontes, curadoria, licenciamento e rechecagem |
| Salários | termômetro não implementado | fontes comparáveis, metodologia e incerteza |

## 2. Contrato universal de vagas (`JobData` estendido)

```text
provider, provider_id, canonical_url, company, title, location
work_model?, seniority?, employment_type?, salary_amount?, currency?, period?
publication_time?, retrieved_at, expires_at?, description_excerpt, full_description_license?
requirements[] (skill, mandatory?, source_span, confidence), source_terms_version
original_provider_attributions[], dedupe_fingerprint, status
```

`?` = informação potencialmente ausente. Não transformar trecho textual em salário numérico quando insuficiente. Dados comerciais só podem ser armazenados/exibidos conforme a licença. Toda vaga possui URL de origem e timestamp de consulta.

### Checklist de homologação por fonte

1. API/documentação oficial e escopo do produto.
2. Direito de uso comercial, armazenamento, redistribuição, exibição e cache.
3. Atribuição obrigatória e política de remoção/expiração.
4. Países, volume, SLA, quotas, tratamento de 429 e quotas financeiras.
5. Dados fornecidos (texto integral vs resumo, salário, datas, IDs), qualidade e confiabilidade.
6. Política de privacidade do provider e transferência internacional quando aplicável.
7. Sandbox e teste real autorizado sem credenciais em logs.
8. Rotina de revogação e suspensão se os termos mudarem.

**Prioridade:** validar Jooble/Greenhouse/Lever comercialmente; só expandir após confirmar cobertura suficiente das vagas brasileiras relevantes.

## 3. LinkedIn

**Fase 1 (sem integração):** usuário cola headline/about e recebe análise, revisão e rascunhos exportáveis. Calendário editorial e datas significativas são propostas editáveis, sem acesso à conta.

**Fase 2 (condicionada):** OAuth oficial, scopes mínimos e publicações aprovadas individualmente; monitorar limites e mudanças da API. A documentação oficial menciona `w_member_social` para postar em nome de membros autenticados; isso não garante aprovação de todos os produtos ou acesso a qualquer dado do perfil. Ler regras/condições atuais para cada endpoint.

**Fase 3 (hipótese):** agendamento com consentimento por postagem, cancelamento, confirmação de publicação, deduplicação, reautorização e tratamento de falhas. Não habilitar "postar automaticamente sobre todo feriado" sem regras explícitas de consentimento e supervisão.

**Proibições de desenho:** scraping não autorizado, guardar senha do LinkedIn, publicar em nome de usuário sem OAuth válido, fingir métricas do perfil que a API não forneceu.

## 4. Salários / Termômetro de carreira

### Fonte e metodologia

Preferir agregados públicos apropriados, bases licenciadas e dados de vagas com remuneração explícita. RAIS/Novo CAGED podem apoiar contexto do mercado formal brasileiro, com documentação metodológica e restrições; dado identificado não é um feed aberto para uso irrestrito.

**Chaves de comparação obrigatórias:** cargo normalizado (classificação e sinônimos), UF/cidade ou região, nível, setor quando possível, contrato CLT/PJ, jornada, ano, moeda, bruto/líquido e período. Recusar comparação quando atributos ou tamanho de amostra não suportarem conclusão razoável.

Exibir **faixas e data**, não um "salário justo" universal. Se o usuário não informar salário, oferecer panorama de mercado sem comparação pessoal. Previsões não podem ser tratadas como fatos.

## 5. Cursos e recursos de formação

Contrato mínimo:

```text
resource_id, provider, title, description, skill_tags[], language
url, access_type (free/freemium/paid/unknown), estimated_hours?,
prerequisites[], license?, verified_at, availability, region?
```

- Link externo aberto com rótulo do provedor; não copiar conteúdo integral sem licença.
- "Gratuito" só quando verificado, distinguindo curso grátis de certificado pago.
- Quando recurso sai do ar, plano oferece alternativa sem destruir tarefa concluída.
- Treinamentos gerados pelo CareerOS exigem revisão editorial; podem coexistir com cursos externos.

## 6. Taxonomia de ocupações e habilidades

Não usar apenas strings de cargos. Criar catálogo de ocupações com aliases em pt-BR e mapeamento para referências como CBO; para expansão, avaliar O*NET/ESCO com licença/atribuição apropriadas. Registrar versão e qualidade do mapeamento para não comparar dados de ocupações distintas.

## 7. Internacionalização futura

Não pressupor que Jooble `br` permite buscas em outros países. APIs podem exigir chave regional separada. Salário precisa de moeda, período, impostos/regime e fontes locais. Perfil e linguagem devem suportar múltiplos idiomas, mas a orientação vocacional necessita validação cultural; tradução textual não equivale a validação de instrumento.

## 8. Gate de integração comercial

Uma fonte só pode ser rotulada `Disponível` na UI pública se passar:

- [ ] credencial/autorização real
- [ ] termos e uso comercial documentados
- [ ] testes de dados reais, limites e tratamento de falhas
- [ ] atribuição/licença exibidas quando necessárias
- [ ] cobertura/atualização razoáveis
- [ ] proteção de dados e segurança aprovadas
- [ ] modo de desativação imediata por operador

## 9. Referências oficiais para revalidar

- Jooble BR API: https://br.jooble.org/api/about
- Documentação Jooble: https://help.jooble.org/en/support/solutions/articles/60000922689-how-to-connect-to-the-jooble-rest-api
- Adzuna developer/termos: https://developer.adzuna.com/overview ; https://developer.adzuna.com/docs/terms_of_service
- LinkedIn permissões: https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access
- LinkedIn Posts API: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api
- O*NET Interest Profiler Services: https://services.onetcenter.org/ip
- Ministério do Trabalho (bases identificadas): https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/solicitar-bases-de-dados-identificados
