# 12 — Fontes, rastreabilidade e status de verificação

**Revisado em:** 15/11/2026. Fontes externas são links de referência, sujeitos a alteração. Links não autorizam automaticamente uso comercial ou distribuição dos conteúdos.

## 1. Repositório de referência

**Fonte primária técnica:** https://github.com/luizgustavocoelho/career-os/tree/astra/careeros-personal-ready  
**Snapshot:** `a65330b` (branch pessoal preservada em 08/10/2026). `main` é diferente; não basear implementação nela sem decisão de merge.

Arquivos examinados diretamente para a baseline:

| Arquivo existente | Evidência que suporta | Não comprova |
|---|---|---|
| `docs/PRODUCT.md` | funcionalidades pessoais implementadas e limites do produto | produto comercial em produção |
| `docs/ARCHITECTURE.md` | modularidade, dados por usuário, worker, score e backend | desempenho em grande escala |
| `docs/DATABASE.md` | tabelas e migrations atuais | entidades propostas nesta documentação |
| `docs/SECURITY.md` | controles atuais e lacunas de SaaS | auditoria externa ou conformidade LGPD certificada |
| `docs/ROADMAP.md` | pendências externas e SaaS | novas funcionalidades já implementadas |
| `docs/AI.md` | provider e operações existentes | IA real validada para entrevistas e planos v2 |
| `docs/PROVIDERS.md` | Greenhouse/Lever/Jooble e limites | acesso geral LinkedIn/Indeed/Catho |
| `docs/VALIDATION.md` | testes anteriores de referência | carga de produção ou novas features |
| `backend/app/config.py` | defaults: `registration_limit=1`, IA/Jooble, SQLite local | readiness SaaS |
| `backend/app/models.py` | modelos com `user_id` e objetos atuais | models novos do PRD |
| `backend/app/main.py` | API, middleware e routers montados | endpoints propostos v2 |
| `frontend/package.json` | stack frontend e ferramentas de teste | novo design já construído |

**Separação importante:** documentos neste pacote propõem recursos não existentes. São especificações novas; não devem ser citados como prova de funcionalidades disponíveis.

## 2. Fontes públicas oficiais por assunto

| Tema | Referência | Uso pretendido / ressalva |
|---|---|---|
| Direitos de dados pessoais | https://www.gov.br/anpd/pt-br/assuntos/titular-de-dados-1/direito-dos-titulares | checklist LGPD; validação jurídica ainda necessária |
| FAQ ANPD | https://www.gov.br/anpd/pt-br/acesso-a-informacao/perguntas-frequentes | orientar documentação de direitos |
| Tratamento de menores | https://bibliotecadigital.mj.gov.br/bitstream/1/10215/2/Enunciado_ANPD_2023_1.html | melhor interesse no caso concreto |
| Aplicação de testes psicológicos | https://site.cfp.org.br/cfp-destaca-que-aplicacao-de-testes-psicologicos-e-pratica-privativa-da-psicologia/ | impede classificar DISC como teste livre |
| FAQ SATEPSI | https://satepsi.cfp.org.br/faq.cfm | verificar limites e instrumentos |
| O*NET Interest Profiler | https://services.onetcenter.org/ip | API/widget e metodologia exploratória; revisar licença/localização |
| LinkedIn API acesso | https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access | verificar OAuth e permissões |
| LinkedIn Posts API | https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api | formato e requisitos de publicação |
| Jooble regional | https://br.jooble.org/api/about | cadastro e termos de integração |
| Adzuna API | https://developer.adzuna.com/overview | candidato futuro; uso comercial condicionado |
| Adzuna termos | https://developer.adzuna.com/docs/terms_of_service | licença, caching e atribuição |
| RAIS/CAGED identificados | https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/solicitar-bases-de-dados-identificados | não usar dados identificados sem base/contrato |
| Google Calendar scopes | https://developers.google.com/workspace/calendar/api/auth | possível integração futura, mínimo privilégio |

**Verificação externa:** material oficial revisado em novembro de 2026, mas os termos precisariam ser relidos na data da integração efetiva. Não se presume contratação, aprovação de API ou disponibilidade de API na conta do CareerOS.

## 3. Registro de evidências (modelo)

| ID | Alegação | Fonte | Verificado em | Limitação |
|---|---|---|---|---|
| SRC-001 | Registro público atual limita cadastros a 1 por padrão | `backend/app/config.py` | 15/11/2026 | configurações de produção podem sobrescrever |
| SRC-002 | IA existente usa Structured Outputs e limita chamadas | `docs/AI.md` | 15/11/2026 | eficácia das novas tarefas não avaliada |
| SRC-003 | Jooble já tem adapter no código | `docs/PROVIDERS.md` | 15/11/2026 | requer chave e QA real |
| SRC-004 | CFP exige cuidados com testes psicológicos | fonte CFP acima | 15/11/2026 | avaliação legal específica necessária |
| SRC-005 | O*NET oferece serviços/web API | fonte O*NET acima | 15/11/2026 | licença/idioma/adaptação pendentes |

## 4. Como manter fontes atualizadas

Em toda integração/mudança de política: registrar URL e versão de documento, data da consulta, trechos relevantes resumidos, autorização comercial/escopos, owner, próxima revisão e comportamento do sistema se o acesso for revogado. Proibir logs de credenciais, API keys e dados pessoais de usuários.
