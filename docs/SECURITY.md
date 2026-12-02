# Segurança e privacidade

## Controles implementados

- Argon2id para senhas, mínimo de 12 caracteres; sem credenciais fixas.
- Sessões aleatórias opacas com hash no banco; cookie HttpOnly, SameSite=Lax, Secure obrigatório em produção, validade padrão de sete dias.
- CSRF por sessão em mutações e rejeição de origens não permitidas. CORS limitado a configurações explícitas.
- Limites persistentes de login por IP observado e e-mail; registro limitado e configurável. Na topologia com proxy sem headers confiáveis, IP observado é o proxy: o limite por e-mail continua individual e o limite por IP fica compartilhado.
- Limite de contas serializado por transação (advisory lock PostgreSQL / BEGIN IMMEDIATE SQLite), evitando ultrapassagem em cadastros concorrentes.
- Autorização por usuário para documentos, vagas, análises, conversas e todos os objetos privados; IDs alheios retornam 404.
- Validação Pydantic; statements parametrizados SQLAlchemy; React renderiza texto externo sem `dangerouslySetInnerHTML`.
- Links de interface aceitam somente http/https. Importação consulta apenas hosts fixos das APIs oficiais, sem redirects nem URLs arbitrárias.
- PDF validado por assinatura e parser, limite de bytes/páginas/texto; documentos baixados como attachment. Não executa scripts ou arquivos recebidos.
- Limites de corpo no proxy, aplicação e upload; erro global sem stack trace ao usuário, request ID e logs sem corpos de requisição ou segredos.
- `user_id` em todas as entidades privadas; backups contêm dados privados e precisam de proteção.
- Chave de IA somente no servidor; consentimento, minimização, cache e orçamento de chamadas.
- Containers executam API/worker/frontend como usuários sem root. PostgreSQL não expõe porta pública.
- **MFA (TOTP/WebAuthn/Backup Codes)**: TOTP com códigos de 6 dígitos (RFC 6238), WebAuthn passkeys (CTAP2), 10 códigos de backup de uso único. Segredos TOTP criptografados em repouso com Fernet (AES-256) + PBKDF2-HMAC-SHA256 (100k iterações). Desafio MFA no login com expiração de 5 min, rate limiting, CSRF protegido.
- **Recuperação de senha por e-mail**: Token SHA-256 hash no banco, expiração 1 hora, sem enumeração de e-mail, revogação de sessões no reset.
- **Verificação de e-mail**: Token SHA-256 hash no banco, expiração 24 horas, sem enumeração de e-mail.
- **Exclusão de conta (LGPD Art. 18)**: Confirmação de senha obrigatória, cascade delete via FK (ondelete=CASCADE), revogação de sessões, retorna 401 para senha incorreta.
- **Admin Audit & Metrics**: Endpoints apenas admin (403 para não-admins), sem auto-rebaixamento, métricas de uso, rate limits, tasks, IA, health.
- **Rate Limits Granulares**: Por usuário/endpoint (1000 req/min leitura, 300 req/min escrita), ignorados em dev/test, limites auth/MFA preservados.
- **Políticas de Retenção & Purge**: Sessões (30d), Rate limits (7d), Tokens reset/verificação (2d), Backup codes usados (90d), Uso IA (90d), Tasks (30d), Notificações lidas (30d), Heartbeats worker (7d). Purge automático diário via worker.
- **Consentimento IA Granular**: Por operação (parse_resume, parse_job, analyze_match, generate_message, prepare_interview, career_coach), fallback para flag global, verificado antes de cada chamada, revogação imediata.
- **AI Gateway**: Controle de custo (quotas atômicas por usuário/operação/plano, reserva antes da chamada, reset por período, tabela de custos versionada), consentimento integrado, cache/idempotência (SHA-256), kill switch global (admin), harness de avaliação, estatísticas de uso.
- **Criptografia em repouso**: TOTP secrets criptografados com Fernet (AES-256), derivação de chave PBKDF2-HMAC-SHA256 (100k iterações, salt armazenado), fallback dev, enforcamento produção via validate_production().
- **E-mail transacional (SendGrid)**: Produção usa SendGrid via API key server-side; dev faz log em arquivo; TLS obrigatório em produção.
- **Health/Readiness Probes**: `/api/health` (liveness), `/api/ready` (readiness - DB, migrações, worker heartbeat < 5min, disco > 10%).

## Fronteiras

Single-user first não elimina isolamento; multiusuário está suportado no modelo e na autorização. MFA, recuperação de senha por e-mail, verificação de e-mail, exclusão de conta (LGPD Art. 18), admin audit, rate limits granulares, retenção/purge, consentimento IA granular e AI Gateway estão implementados. SSO, cobrança, papéis administrativos na UI e tenant corporativo permanecem no roadmap. O administrador local pode redefinir a senha com comando que exige acesso ao servidor. Antes de oferecer SaaS público, monitoramento de abuso deve ser adicionado.

O limite da aplicação usa Content-Length e o upload limita a leitura; em produção Caddy limita o corpo recebido, inclusive transferências sem Content-Length. Não exponha diretamente a API à internet sem o proxy e seus limites. PDFs muito complexos ainda podem consumir CPU; a instalação inicial é pessoal. Adicione processamento isolado com quotas antes de aceitar uploads de usuários não confiáveis em escala.

A prevenção de prompt injection usa separação de instruções/contexto e ausência de ferramentas capazes de agir externamente. Isso reduz impacto, mas não garante que a IA nunca interprete conteúdo malicioso incorretamente. Citações são checadas; recomendações e rascunhos requerem revisão humana.

## Dados

Não há analytics de terceiros no código do produto nem envio automático do perfil ao provedor. O Next pode emitir telemetria da ferramenta durante desenvolvimento; os containers definem `NEXT_TELEMETRY_DISABLED=1`. O provedor de IA processa o contexto quando o usuário solicita uma operação com consentimento, conforme [AI.md](AI.md).

Dados no disco recebem criptografia de aplicação para segredos TOTP (Fernet/AES-256). Use criptografia do dispositivo/volume, backup cifrado e TLS em produção. Restrinja acesso ao `.env`, banco e dumps. A exportação ZIP privada e exclusões por registro estão disponíveis. Exclusão integral de conta (LGPD Art. 18) e políticas automatizadas de retenção/purge estão implementadas.

## Operação

Antes de publicar: HTTPS ativo, cadastros configurados, senha forte, segredo exclusivo no banco, backup testado, portas privadas, dependências verificadas e smoke do fluxo. Não registre `.env` ou dados pessoais no Git. `npm audit` e atualização de locks devem fazer parte da manutenção.

**Variáveis de ambiente críticas para produção**:
- `ENCRYPTION_KEY`: 32 bytes base64 (obrigatório em produção para criptografia TOTP)
- `SENDGRID_API_KEY`: Chave SendGrid para e-mail transacional
- `EMAIL_FROM`: Endereço remetente verificado no SendGrid
- `COOKIE_SECURE=true`
- `DATABASE_URL` PostgreSQL
- `APP_ORIGIN` HTTPS
- `OPENAI_API_KEY` para funcionalidades IA

**Validação de configuração produção**: `settings().validate_production()` verifica HTTPS, cookie secure, PostgreSQL, encryption_key presente.


## Novas superfícies

Arquivamento, fontes, buscas, documentos e conversas mantêm ownership/CSRF. Jooble recebe somente os termos/localização da busca; sua chave regional permanece no backend, com URL omitida dos logs HTTP. ZIP usa nomes baseados em UUID e allowlist de tabelas, excluindo sessões, hashes de senha e configuração. Exports e backups contêm dados pessoais: mantenha-os fora do Git e proteja o dispositivo.

HTML exportado escapa conteúdo e não contém scripts. DOCX não contém macros, objetos ou relações externas. O túnel temporário exige autenticação normal, HTTPS/cookie Secure e cadastro fechado por padrão; expõe o servidor de desenvolvimento, não equivale a implantação de produção.

**MFA Login Challenge**: Novo fluxo POST /auth/login → MFALoginChallenge → POST /auth/login/mfa. Challenge armazenado em memória (dict) com expiração 5 min, limpo após uso ou expiração. Rate limited (herda de login). WebAuthn challenges não logados.

**AI Gateway Quotas**: Endpoint PUT /api/ai/gateway/quotas/{kind}/{plan} requer autenticação admin; admin pode atualizar quota de qualquer usuário via query param `user_id`.

**WebAuthn**: Challenges gerados server-side, armazenados temporariamente em sessão MFA challenge, não persistidos em banco. Credenciais armazenadas com credential_id (público) e public_key (público), sem private key.
