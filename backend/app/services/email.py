import logging

from app.config import settings

log = logging.getLogger("careeros.email")

# Diretório para logs de e-mail em desenvolvimento
EMAIL_LOG_DIR = settings().data_dir / "email_logs"
EMAIL_LOG_DIR.mkdir(parents=True, exist_ok=True)


def send_password_reset_email(email: str, reset_url: str) -> bool:
    """
    Envia e-mail de recuperação de senha.
    Em desenvolvimento: loga em arquivo.
    Em produção: integrar com provedor transacional (SendGrid, SES, Mailgun, etc.)
    """
    subject = "CareerOS — Recuperação de senha"
    body = f"""
Olá,

Você solicitou a recuperação de senha para sua conta CareerOS.

Clique no link abaixo para definir uma nova senha (válido por 1 hora):
{reset_url}

Se você não solicitou esta recuperação, ignore este e-mail. Sua senha atual continuará válida.

— Equipe CareerOS
"""

    try:
        cfg = settings()
        if cfg.environment == "production":
            # TODO: Integrar com provedor de e-mail transacional real
            # Exemplo com SendGrid:
            # from sendgrid import SendGridAPIClient
            # from sendgrid.helpers.mail import Mail
            # sg = SendGridAPIClient(cfg.sendgrid_api_key)
            # message = Mail(from_email='noreply@careeros.com', to_emails=email, subject=subject, plain_text_content=body)
            # sg.send(message)
            log.warning(
                "Produção: envio de e-mail real não implementado. Configure provedor transacional."
            )
            return False
        else:
            # Desenvolvimento: logar em arquivo para inspeção
            log_file = EMAIL_LOG_DIR / f"reset_{email.replace('@', '_at_')}.log"
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"\n{'=' * 60}\n")
                f.write(f"Para: {email}\n")
                f.write(f"Assunto: {subject}\n")
                f.write(f"Corpo:\n{body}\n")
                f.write(f"{'=' * 60}\n")
            log.info(f"E-mail de recuperação logado em {log_file}")
            return True
    except Exception as e:
        log.error(f"Falha ao processar e-mail de recuperação para {email}: {e}")
        return False


def send_verification_email(email: str, verification_url: str) -> bool:
    """
    Envia e-mail de verificação de conta.
    Em desenvolvimento: loga em arquivo.
    Em produção: integrar com provedor transacional.
    """
    subject = "CareerOS — Verifique seu e-mail"
    body = f"""
Olá,

Obrigado por criar sua conta no CareerOS.

Clique no link abaixo para verificar seu e-mail (válido por 24 horas):
{verification_url}

Se você não criou esta conta, ignore este e-mail.

— Equipe CareerOS
"""

    try:
        cfg = settings()
        if cfg.environment == "production":
            log.warning(
                "Produção: envio de e-mail real não implementado. Configure provedor transacional."
            )
            return False
        else:
            log_file = EMAIL_LOG_DIR / f"verify_{email.replace('@', '_at_')}.log"
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"\n{'=' * 60}\n")
                f.write(f"Para: {email}\n")
                f.write(f"Assunto: {subject}\n")
                f.write(f"Corpo:\n{body}\n")
                f.write(f"{'=' * 60}\n")
            log.info(f"E-mail de verificação logado em {log_file}")
            return True
    except Exception as e:
        log.error(f"Falha ao processar e-mail de verificação para {email}: {e}")
        return False
