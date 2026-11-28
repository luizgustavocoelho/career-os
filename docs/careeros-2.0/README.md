# CareerOS 2.0 — Base documental do produto

**Versão documental:** 0.1.0 (proposta para revisão)  
**Data-base:** 15/11/2026  
**Mercado inicial:** Brasil · Português (pt-BR) · beta 18+  
**Código-fonte de referência:** `luizgustavocoelho/career-os`, branch `astra/careeros-personal-ready`, commit `a65330b`  
**Estado:** planejamento — **não** constitui declaração de funcionalidades implementadas, certificação jurídica ou lançamento aprovado.

## Propósito

Orientar o desenvolvimento do CareerOS como plataforma SaaS de desenvolvimento profissional ao longo da vida, conectando descoberta, planejamento, aprendizado, preparação e oportunidades reais de trabalho.

**Promessa de produto:** "Descubra onde está, decida aonde quer chegar e avance com um plano verificável." A plataforma **não** promete emprego, promoção, compatibilidade absoluta, diagnóstico psicológico ou remuneração futura.

## Como ler — ordem de autoridade

1. **Este índice e `01-VISAO-E-ESTRATEGIA.md`**: problema, pessoas, estratégia e limites.
2. **`02-PRD-E-REQUISITOS.md`**: requisitos por módulo e critérios de aceite do produto.
3. **`03-JORNADAS-E-UX.md`**: jornadas, navegação e experiência.
4. **`04-ARQUITETURA-E-DADOS.md`**: desenho de implementação e migração.
5. **`05-IA-E-METODOLOGIAS.md`**: avaliações formativas, qualidade, custos e limites.
6. **`06-INTEGRACOES-E-MERCADO.md`**: vagas, salários, cursos e LinkedIn.
7. **`07-SEGURANCA-E-PRIVACIDADE.md`**: requisitos obrigatórios antes de abertura pública.
8. **`08-NEGOCIO-E-METRICAS.md`**: monetização, experimentos e economia unitária.
9. **`09-ROADMAP-E-BACKLOG.md`**: fases, prioridades e entregas verificáveis.
10. **`10-QUALIDADE-E-OPERACOES.md`**: testes, observabilidade, deploy e incidentes.
11. **`11-DECISOES-EM-ABERTO.md`**: escolhas de produto/arquitetura que não podem ser inventadas.
12. **`12-FONTES-E-RASTREABILIDADE.md`**: o que deriva do repositório e o que exige validação externa.
13. **`13-PRIMEIRA-ITERACAO.md`**: tarefas executáveis no VS Code para iniciar a transformação sem quebrar o produto atual.

## Definições de estado

- **Implementado e documentado:** o repositório existente contém código e documentação dessa capacidade; não significa que o cenário comercial foi validado.
- **Base existente / evolução necessária:** há um componente reutilizável, mas a experiência nova ainda precisa ser construída.
- **Planejado:** novo módulo, sem implementação confirmada.
- **Dependência externa:** precisa de chave, aprovação, licença, dados e/ou termos de uso de terceiro.
- **Bloqueador de lançamento:** condição de segurança, operação ou conformidade sem a qual não devemos abrir ao público.

## Guardrails que nunca podem ser removidos silenciosamente

1. Dados desconhecidos não viram competências comprovadas; score é heurística, não chance de contratação.
2. Conteúdo produzido por IA exige avaliação de qualidade e a pessoa mantém controle sobre sua conta, identidade e publicações.
3. Não acessar contas/vagas de terceiros por scraping não autorizado; cada provedor tem contrato e limites próprios.
4. Não usar testes psicológicos privativos como se fossem questionários livres; avaliação de interesses não é diagnóstico.
5. Cada recurso privado pertence a um usuário; isolamento e direitos de dados são requisitos de arquitetura e produto.
6. Compatibilidade com o código atual, migrations aditivas e rollback planejado; nunca resetar banco para introduzir funcionalidade.
7. Experimentos de preços, prazos e métricas são hipóteses até receberem validação real.

## Regras para trabalho no Git

- Preservar `main` e a branch funcional de referência.
- Criar branch nova a partir de `astra/careeros-personal-ready` após atualizar refs: `feat/saas-foundation` (nome sugerido, sujeito a convenção do projeto).
- Documentação nova neste diretório: não substituir `docs/PRODUCT.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY.md` ou `docs/ROADMAP.md` sem revisão de compatibilidade.
- Todo PR deve apontar IDs `FR-*`, `NFR-*`, `AC-*` ou `RISK-*`, testes e migrações.
- Mudanças importantes de escopo entram em `11-DECISOES-EM-ABERTO.md`.

## Critério de conclusão deste pacote

Este pacote é uma **baseline de especificação v0.1**, não um projeto técnico fechado. Antes de implementar cada épico: validar hipóteses, escolher proprietários, estimar custo, desenhar telas, detalhar endpoints e modelos, definir testes e revisar aspectos legais/contratuais pertinentes.
