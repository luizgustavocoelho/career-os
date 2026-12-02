import logging
from pathlib import Path

from app.config import settings

log = logging.getLogger("careeros.email")

# Diretório para logs de e-mail em desenvolvimento
EMAIL_LOG_DIR = settings().data_dir / "email_logs"
EMAIL_LOG_DIR.mkdir(parents=True, exist_ok=True)


def _send_via_sendgrid(from_email: str, to_email: str, subject: str, body: str) -> bool:
    """Envia e-mail via SendGrid."""
    try:
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail

        cfg = settings()
        if not cfg.sendgrid_api_key:
            return False

        sg = SendGridAPIClient(cfg.sendgrid_api_key)
        message = Mail(
            from_email=from_email,
            to_emails=to_email,
            subject=subject,
            plain_text_content=body,
        )
        response = sg.send(message)
        return 200 <= response.status_code < 300
    except Exception as e:
        log.error(f"Falha ao enviar e-mail via SendGrid: {e}")
        return False


def _send_email_production(from_email: str, to_email: str, subject: str, body: str) -> bool:
    """Envia e-mail em produção usando provedor configurado."""
    # Try SendGrid first
    if _send_via_sendgrid(from_email, to_email, subject, body):
        return True

    # TODO: Add support for other providers (SES, Mailgun, etc.)
    log.warning("Nenhum provedor de e-mail transacional configurado ou falha no envio.")
    return False


def _log_email_dev(log_file: Path, email: str, subject: str, body: str) -> bool:
    """Loga e-mail em arquivo para inspeção em desenvolvimento."""
    try:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"\n{'=' * 60}\n")
            f.write(f"Para: {email}\n")
            f.write(f"Assunto: {subject}\n")
            f.write(f"Corpo:\n{body}\n")
            f.write(f"{'=' * 60}\n")
        log.info(f"E-mail logado em {log_file}")
        return True
    except Exception as e:
        log.error(f"Falha ao logar e-mail: {e}")
        return False


def send_password_reset_email(email: str, reset_url: str) -> bool:
    """
    Envia e-mail de recuperação de senha.
    Em desenvolvimento: loga em arquivo.
    Em produção: usa provedor transacional configurado (SendGrid, etc.)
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
        from_email = cfg.email_from or "noreply@careeros.com"

        if cfg.environment == "production":
            return _send_email_production(from_email, email, subject, body)
        else:
            log_file = EMAIL_LOG_DIR / f"reset_{email.replace('@', '_at_')}.log"
            return _log_email_dev(log_file, email, subject, body)
    except Exception as e:
        log.error(f"Falha ao processar e-mail de recuperação para {email}: {e}")
        return False


def send_verification_email(email: str, verification_url: str) -> bool:
    """
    Envia e-mail de verificação de conta.
    Em desenvolvimento: loga em arquivo.
    Em produção: usa provedor transacional configurado.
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
        from_email = cfg.email_from or "noreply@careeros.com"

        if cfg.environment == "production":
            return _send_email_production(from_email, email, subject, body)
        else:
            log_file = EMAIL_LOG_DIR / f"verify_{email.replace('@', '_at_')}.log"
            return _log_email_dev(log_file, email, subject, body)
    except Exception as e:
        log.error(f"Falha ao processar e-mail de verificação para {email}: {e}")
        return False
