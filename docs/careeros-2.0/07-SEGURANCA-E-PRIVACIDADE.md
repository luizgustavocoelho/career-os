# 07 — Segurança, privacidade e salvaguardas SaaS

**Natureza:** checklist de engenharia e de compliance para avaliação por responsáveis legais; não é parecer jurídico nem declaração de conformidade.

## 1. Diferença entre local e SaaS

O CareerOS pessoal já implementa várias proteções (Argon2id, cookies opacos HttpOnly, CSRF, validação de origem, limites básicos, ownership). Contudo, `registration_limit=1` era o padrão e o sistema não foi operado publicamente para usuários desconhecidos. Um beta multiusuário eleva o risco de uso indevido, vazamentos, cobrança e incidentes.

## 2. Gate de lançamento público (bloqueador)

| ID | Controle | Evidência mínima de aprovação |
|---|---|---|
| SEC-01 | E-mail verificado e recuperação segura | fluxos E2E, tokens expiráveis de uso único, anti-enumeração |
| SEC-02 | Isolamento multiusuário | testes de IDOR em **todas** entidades/exports/filas |
| SEC-03 | Login e abuso | rate limit, reset seguro, detecção de bots e métricas sem PII |
| SEC-04 | Exclusão de conta | execução completa em dados ativos e sistema de backup conforme política |
| SEC-05 | Exportação | ZIP/JSON documentados por conta, sem credenciais/sessões |
| SEC-06 | Termos/privacidade | documentos acessíveis, bases legais e subprocessadores revisados |
| SEC-07 | IA | consentimento contextual, minimização, limites, opt-out e auditoria |
| SEC-08 | Infra | HTTPS, headers, backup cifrado, restore testado, monitoramento e rollback |
| SEC-09 | Observabilidade | alertas de incidentes, logs sem texto sensível, procedimentos de resposta |
| SEC-10 | Operação | responsabilidade de atendimento, reporte e revisão periódica de segurança |

**MFA** deve ser priorizado conforme risco e público, no mínimo contas administrativas antes de expansão. Papéis admin não podem reutilizar permissões de usuários comuns. Suporte não pode ler dados pessoais indiscriminadamente.

## 3. LGPD aplicada ao produto

- Inventariar categorias: identificação, currículo, histórico, skills, remuneração opcional, entrevistas, interesses, respostas a quizzes, integrações externas, pagamentos.
- Para **cada finalidade**, documentar controlador/operador, base legal aplicável, tempo de retenção, compartilhamentos e transferência internacional.
- Direitos do titular: confirmação, acesso, correção, eliminação nos casos aplicáveis, portabilidade e revogação de consentimento onde cabível; o processo precisa ser verificável.
- Guardar o mínimo para cada função e habilitar exportação/exclusão na interface sem atendimento manual como única opção.
- Consentimento não é a única base legal possível e não deve ser usado indiscriminadamente; decisão com assessoramento jurídico.
- Dados de salário e entrevistas devem ter acesso especialmente restrito; logs e analytics não devem replicar esses conteúdos.
- Documentar subprocessadores de IA, e-mail, pagamento, analytics e hospedagem, e acordos contratuais adequados.

## 4. Menores

**Beta público recomendado: 18+.** A experiência para menores será analisada separadamente, incluindo melhor interesse, controles de coleta, interface por idade, comunicação e eventual envolvimento responsável conforme caso. Não concluir que uma solução meramente técnica elimina obrigações legais. O enunciado da ANPD admite bases legais conforme a LGPD, observado o melhor interesse no caso concreto.

## 5. Avaliação vocacional e DISC

Orientação de interesses **não substitui** avaliação psicológica. Testes psicológicos e avaliação profissional possuem regras específicas do CFP/SATEPSI. Até avaliação especializada, não usar instrumento privativo, não rotular pessoas nem permitir uso de resultado para seleção discriminatória.

## 6. Ciclo de dados e retenção (parâmetros ainda a decidir)

| Classe | Padrão desejado | Decisão pendente |
|---|---|---|
| Conta/perfil | manter enquanto conta ativa e necessário | bases legais e exclusão após encerramento |
| Currículo/evidências | download/edição/exclusão por titular | retenção por versão e backup |
| Entrevistas em texto | opcional, com exclusão clara | TTL padrão e consentimento |
| Áudio/vídeo futuro | desabilitado no beta inicial | storage, prazo, criptografia e termos |
| Uso de IA | contadores mínimos e metadados | janela de retenção e anonimização |
| Faturamento | dados mínimos para obrigações legais | período fiscal aplicável |
| Logs | eventos técnicos sem PII | retenção e acesso |
| Backups | criptografados, acesso restrito | ciclos, descarte e restauração |

Nenhuma janela numérica de retenção deve ser apresentada ao usuário antes de aprovação.

## 7. Controle de acesso e dados

- Sem confiar em `user_id` fornecido pelo frontend; dono é derivado da sessão.
- Escopos explícitos para tokens externos, criptografia at-rest de refresh/access tokens, revogação funcional.
- Testar acesso cruzado incluindo nested resources, arquivos, exports, plano, chats, entrevistas e tarefas.
- Segredos em secret manager ou `.env` fora de Git, nunca em browser bundles.
- Logs/erros evitam payloads, nome, e-mail, salário, transcrição, descrição integral de currículo, URL de token.
- Provedor de IA recebe somente campos relevantes quando o usuário solicita, respeitando consentimento e finalidade.
- Backups com criptografia, políticas de acesso, testes restore e destruição definida.

## 8. Segurança de pagamentos

Preferir checkout e processamento de dados de pagamento por PSP reconhecido para evitar armazenar cartão. Webhooks assinados, idempotentes e auditáveis; revogação de acesso e período de tolerância definidos. Não ativar assinatura sem termos, suporte, cancelamento e estorno definidos.

## 9. Plano mínimo de incidentes

Detectar → classificar → conter → investigar sem alterar evidências → restaurar com backups → notificar quando legalmente necessário → publicar retrospectiva interna → criar teste de regressão. Responsáveis, canais e prazos precisam ser definidos antes do go-live.

## 10. Fontes institucionais para revisão

- Direitos ANPD: https://www.gov.br/anpd/pt-br/assuntos/titular-de-dados-1/direito-dos-titulares
- FAQ ANPD: https://www.gov.br/anpd/pt-br/acesso-a-informacao/perguntas-frequentes
- Enunciado ANPD nº 1/2023: https://bibliotecadigital.mj.gov.br/bitstream/1/10215/2/Enunciado_ANPD_2023_1.html
- CFP — aplicação de testes: https://site.cfp.org.br/cfp-destaca-que-aplicacao-de-testes-psicologicos-e-pratica-privativa-da-psicologia/
- SATEPSI FAQ: https://satepsi.cfp.org.br/faq.cfm

**Gate:** revisão técnica de segurança, privacidade e metodologia antes do lançamento público; não chamar este documento de "certificação LGPD".
