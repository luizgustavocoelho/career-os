# CareerOS 2.0 — Resumo executivo

**Versão:** 0.1 · **Data:** 15/11/2026 · **Status:** visão e especificação propostas, ainda não aprovadas para execução integral.

## Visão

Transformar o CareerOS em uma plataforma SaaS brasileira de desenvolvimento profissional que acompanha pessoas ao longo da carreira: descobrir possibilidades, planejar uma transição/promoção, aprender competências, preparar entrevistas e conquistar oportunidades, com evidências, contexto real do mercado e controle humano.

## Para quem

**Públicos de entrada recomendados:** adultos no início da carreira e pessoas em transição profissional. Evoluções incluem empregados buscando promoção, adolescentes com programa próprio de proteção e posterior expansão internacional. Nenhuma expansão está aprovada nesta fase.

## Diferencial

O CareerOS conecta o mesmo Career DNA a quatro experiências centrais: **Radar de vagas confiáveis → Career Gap explicável → Plano de carreira versionado → Simulador de entrevista com feedback formativo**, apoiadas por currículos ATS/humano e uma camada de IA controlada. A plataforma não afirma probabilidade de contratação nem garante emprego.

## Situação da base

A branch `astra/careeros-personal-ready` no commit `a65330b` já oferece autenticação pessoal, DNA/evidências, documentos, score, Radar com adapters Greenhouse/Lever/Jooble, candidaturas, entrevistas, Coach opcional, Gap básico, analytics, worker e exportação. **Não** existe ainda um SaaS aberto ao público, simulador de entrevista avaliado, plano de carreira visual, orientação vocacional completa, termômetro salarial ou publicação social automática.

## Escopo recomendado do primeiro beta

1. Fundamentação SaaS: duas contas seguras, recuperação de senha, exclusão/exportação, consentimento, staging e restore.
2. Career Gap com gráfico de teia + tabela + fontes e amostra.
3. Plano de carreira editável com marcos, tarefas, recursos e replanejamento.
4. Simulador textual de entrevistas com rubrica, trechos de suporte e ações de melhoria.
5. Currículos ATS e de leitura humana, ambos revisáveis e exportáveis.
6. Vagas de fontes oficialmente autorizadas, com deduplicação e proveniência.
7. IA com orçamento, avaliações de qualidade e desligamento seguro.

Orientação vocacional, microtreinamentos, termômetro, LinkedIn avançado, DISC, voz/vídeo, pagamentos e internacionalização seguem em fases distintas e dependem de validação.

## Regra de execução

Cada recurso só é declarado pronto depois de requisitos aceitos, implementação, testes de funcionalidade/autorização, validação UX/acessibilidade, segurança, operação e CI verde. Integrações externas ainda dependem de credenciais e termos. Testes psicológicos exigem revisão especializada; dados pessoais e conteúdo de IA devem ser minimizados e controlados.

## Primeiro ciclo recomendado

Criar branch `feat/saas-foundation` sem mexer na `main`; preservar código funcional e banco pessoal; versionar estes documentos; testar isolamento multiusuário com duas contas; desenhar recuperação/exclusão de conta; criar objetivos profissionais versionados; entregar a primeira visão explicável do Career Gap antes do gráfico. Só depois construir timeline e entrevista.

**Arquivos detalhados:** consultar `README.md` e documentos `01` a `13` nesta pasta. Estes documentos não substituem os arquivos atuais do repositório; são proposta de evolução.
