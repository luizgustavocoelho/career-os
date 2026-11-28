# 08 — Modelo de negócio, hipóteses e métricas

**Importante:** preços, margens, prazos e metas aqui são **hipóteses**, não pesquisa de mercado ou promessa financeira.

## 1. Posicionamento comercial

CareerOS vende **clareza, continuidade e preparação** para a carreira. Não cobrar por acesso indiscriminado a anúncios de vagas que já são públicos. A assinatura pode financiar análises profundas, planos acompanhados, entrevistas, currículos e conteúdos com custos reais.

## 2. Hipóteses de planos para pesquisa

| Plano | Preço de experimento | Oferta candidata | Riscos/observações |
|---|---:|---|---|
| Free | R$ 0 | DNA, vagas, registro de candidaturas, gap limitado, 1 objetivo | precisa entregar valor real sem IA paga |
| Pro | R$ 29,90/mês | plano completo, currículos, análises e cota moderada de IA | limite de uso e custos transparentes |
| Premium | R$ 59,90/mês | mais simulações, treinamentos e acompanhamento | validar benefício incremental e disposição a pagar |

Não prometer "IA ilimitada". Preços e benefícios só serão definidos após coortes de uso e medição de custo.

## 3. Economia unitária — planilha lógica

```text
Receita líquida média = preço_recebido - impostos - taxa_pagamento - estornos_provisionados
Custo variável por pagante = IA + notificações + processamento_assíncrono + armazenamento + suporte_variável
Margem de contribuição = receita_líquida_média - custo_variável_por_pagante
Margem_% = margem_contribuição / receita_líquida_média
```

**Custo total e resultado:** adicionar custos fixos (infra, ferramentas, jurídico, marketing, suporte, pessoal) e CAC para calcular ponto de equilíbrio. **Não usar número de chamadas como sinônimo de gasto:** preços por modelo e tokens mudam e exigem tabela atualizada no backend.

**Exemplo meramente didático:** 100 pagantes Pro a R$29,90 geram R$2.990 de receita bruta antes de impostos, taxas, estornos, IA e infraestrutura. Isso **não** equivale a lucro.

## 4. Norte do produto e métricas

**North Star proposta:** `usuários ativos que concluíram ao menos uma ação de desenvolvimento vinculada a um objetivo nos últimos 28 dias`. Medir ações **reais**, não cliques genéricos.

| Família | Métricas candidatas |
|---|---|
| Aquisição | visitas qualificadas, cadastro por origem, custo de aquisição |
| Ativação | objetivo definido + plano criado + primeira ação concluída |
| Engajamento | ações/mês, retorno ao plano, evidências associadas, buscas úteis |
| Qualidade | links de recursos válidos, vagas com proveniência, feedback útil |
| Resultado proximal | currículo exportado, entrevistas treinadas, candidaturas rastreadas |
| Retenção | retenção 4/8/12 semanas por segmento e coorte |
| Receita | conversão Free→Pro, ARPPU, churn, margem de contribuição |
| Confiança | reclamações, falhas de IA, erros de interpretação, solicitações de exclusão |

Não tratar contratação como causalmente gerada pelo aplicativo sem estudo que suporte essa atribuição.

## 5. Pesquisa e experimentos iniciais

1. Entrevistar 8–12 pessoas de cada segmento priorizado? **Proposta mais enxuta:** 8–12 no total para começar; ampliar até saturação de necessidades.
2. Protótipo do gap/plano vs fluxo atual: medir compreensão, ação decidida e utilidade percebida.
3. Entrevista em texto: comparar feedback da IA com revisores humanos e solicitação voluntária de correção.
4. Currículo ATS/humano: tarefa de exportar e revisar sem inventar informações.
5. Landing page de interesse/preço: apresentar oferta futura com honestidade; não captar pagamentos por recursos não disponíveis sem termos claros.
6. Beta fechado com amostra pequena (número a aprovar após suporte/infra) por 2–4 semanas, medindo custo e estabilidade.

## 6. Go-to-market recomendado

- Público inicial: adultos em começo de carreira e profissionais em transição no Brasil.
- Proposta de entrada: "Conheça seus gaps e receba um plano de carreira personalizado".
- Distribuição candidata: conteúdo educativo, comunidades de carreira, parcerias com cursos/instituições, SEO, indicação entre usuários.
- Não enviar mensagens não solicitadas ou comprar bases de dados pessoais.
- Conteúdo com IA passa por revisão antes da publicação em contas oficiais.

## 7. Governança e responsabilidade comercial

Antes de cobrar: CNPJ/modelo societário, tributação, termos, política de cancelamento e suporte, PSP, política de reembolso, atendimento, incidência de LGPD e contrato com fornecedores revisados por profissionais apropriados. Não fixar "mercado brasileiro inteiro" como projeção de receita sem dados externos.

## 8. Critérios de escolha de prioridade

Para cada épico pontuar (escala 1–5, justificando): benefício ao usuário, diferencial, evidência de demanda, facilidade de teste, receita potencial, custo operacional, dependências, risco de segurança/regulatório. Prioridade não deve usar apenas potencial de marketing.
