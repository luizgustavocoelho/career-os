import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import (
    EmailVerificationToken,
    PasswordResetToken,
    Profile,
    SessionToken,
    TOTPSecret,
    User,
)
from app.schemas import (
    DNA,
    AccountDeletionConfirm,
    AuthInput,
    EmailVerificationConfirm,
    EmailVerificationRequest,
    MFALoginChallenge,
    MFALoginVerify,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.security import (
    COOKIE,
    DUMMY_HASH,
    check_password,
    create_session,
    current_user,
    digest,
    hasher,
    now,
    throttle,
    user_count,
)
from app.services.email import send_password_reset_email, send_verification_email
from app.services.mfa import (
    get_backup_codes_remaining,
    verify_and_consume_backup_code,
    verify_totp_code,
    verify_webauthn_authentication,
)

router = APIRouter(prefix="/auth", tags=["auth"])

# Armazenamento temporário de desafios MFA para login (em produção usar Redis ou banco)
_mfa_login_challenges: dict[str, tuple[str, datetime]] = {}


def _store_mfa_login_challenge(
    user_id: str, challenge_token: str
) -> None:  # pragma: no cover - simple storage
    """Armazena desafio MFA para login com expiração de 5 minutos."""
    _mfa_login_challenges[challenge_token] = (user_id, now() + timedelta(minutes=5))


def _get_and_remove_mfa_login_challenge(
    challenge_token: str,
) -> str | None:  # pragma: no cover - simple storage
    """Recupera e remove desafio MFA para login se não expirado."""
    if challenge_token not in _mfa_login_challenges:
        return None
    user_id, expires_at = _mfa_login_challenges[challenge_token]
    if now() > expires_at:
        del _mfa_login_challenges[challenge_token]
        return None
    del _mfa_login_challenges[challenge_token]
    return user_id


@router.get("/config")
def config(db: Session = Depends(get_db, scope="function")):
    cfg = settings()
    return {
        "registration_open": cfg.registration_enabled
        and (cfg.registration_limit == 0 or user_count(db) < cfg.registration_limit)
    }


@router.post("/register", status_code=201)
def register(
    body: AuthInput,
    request: Request,
    response: Response,
    db: Session = Depends(get_db, scope="function"),
):
    throttle(db, "register:" + (request.client.host if request.client else "local"), 5)
    cfg = settings()
    if cfg.registration_limit:
        # Serialize the count-and-create boundary, including multiple API processes.
        if db.get_bind().dialect.name == "postgresql":
            # Use non-blocking advisory lock with retry to avoid deadlocks
            max_retries = 3
            for attempt in range(max_retries):
                result = db.execute(text("SELECT pg_try_advisory_xact_lock(1667330655)")).scalar()
                if result:
                    break
                if attempt == max_retries - 1:
                    raise HTTPException(
                        503, "Serviço temporariamente indisponível. Tente novamente."
                    )
                import time

                time.sleep(0.1 * (attempt + 1))
        else:
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    if not cfg.registration_enabled or (
        cfg.registration_limit and user_count(db) >= cfg.registration_limit
    ):
        raise HTTPException(403, "Cadastro fechado nesta instalação. Entre na conta existente.")
    email = str(body.email).lower()
    if not body.name.strip():
        raise HTTPException(422, "Informe seu nome.")
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Não foi possível criar a conta com este e-mail.")
    user = User(email=email, name=body.name.strip(), password_hash=hasher.hash(body.password))
    db.add(user)
    db.flush()
    db.add(Profile(user_id=user.id, data=DNA(name=user.name, email=user.email).model_dump()))
    return create_session(db, user, response)


@router.post("/login")
def login(
    body: AuthInput,
    request: Request,
    response: Response,
    db: Session = Depends(get_db, scope="function"),
):
    ip = request.client.host if request.client else "local"
    throttle(db, "login-ip:" + ip, 30)
    throttle(db, "login-email:" + str(body.email).lower(), 10)
    user = db.scalar(select(User).where(User.email == str(body.email).lower()))
    encoded = user.password_hash if user else DUMMY_HASH
    valid = check_password(encoded, body.password)
    if not user or not valid:
        raise HTTPException(401, "E-mail ou senha incorretos.")

    # Check if MFA is enabled
    if user.mfa_enabled:
        # Generate challenge token for MFA verification
        challenge_token = secrets.token_urlsafe(32)
        _store_mfa_login_challenge(user.id, challenge_token)

        # Get backup codes remaining
        from app.services.mfa import get_backup_codes_remaining

        backup_codes_remaining = get_backup_codes_remaining(db, user)

        # Return MFA challenge instead of creating session
        return MFALoginChallenge(
            user_id=user.id,
            mfa_totp_enabled=user.mfa_totp_enabled,
            mfa_webauthn_enabled=user.mfa_webauthn_enabled,
            backup_codes_remaining=backup_codes_remaining,
            challenge_token=challenge_token,
        )

    # No MFA required, create session directly
    return create_session(db, user, response)


@router.post("/login/mfa")
def login_mfa(
    body: MFALoginVerify,
    request: Request,
    response: Response,
    db: Session = Depends(get_db, scope="function"),
):
    """Complete MFA verification during login."""
    throttle(db, "login-mfa:" + (request.client.host if request.client else "local"), 10)

    # Validate challenge token
    user_id = _get_and_remove_mfa_login_challenge(body.challenge_token)
    if not user_id:
        raise HTTPException(400, "Desafio MFA inválido ou expirado. Tente fazer login novamente.")

    user = db.get(User, user_id)
    if not user:
        raise HTTPException(400, "Usuário não encontrado.")

    # Verify MFA based on method
    if body.method == "totp":
        if not body.code:
            raise HTTPException(400, "Código TOTP obrigatório.")
        totp_secret = db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).first()
        if not totp_secret or not totp_secret.confirmed_at:
            raise HTTPException(400, "TOTP não configurado.")
        if not verify_totp_code(totp_secret.secret, body.code):
            raise HTTPException(401, "Código TOTP inválido.")

    elif body.method == "backup":
        if not body.code:
            raise HTTPException(400, "Código de backup obrigatório.")
        if not verify_and_consume_backup_code(db, user, body.code):
            raise HTTPException(401, "Código de backup inválido ou já utilizado.")

    elif body.method == "webauthn":
        if not body.credential:
            raise HTTPException(400, "Credencial WebAuthn obrigatória.")
        cred = verify_webauthn_authentication(db, user, body.credential, body.challenge_token)
        if not cred:
            raise HTTPException(401, "Autenticação WebAuthn falhou.")

    else:
        raise HTTPException(400, "Método MFA inválido.")

    # MFA verified, create session
    return create_session(db, user, response)


@router.get("/me")
def me(request: Request, user=Depends(current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "csrf_token": request.state.session.csrf_token,
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    db.delete(request.state.session)
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.post("/password/reset-request")
def password_reset_request(
    body: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db, scope="function"),
):
    """Solicita recuperação de senha. Não enumera e-mail cadastrado."""
    throttle(db, "reset-request:" + (request.client.host if request.client else "local"), 5)
    throttle(db, "reset-request-email:" + str(body.email).lower(), 3)

    email = str(body.email).lower()
    user = db.scalar(select(User).where(User.email == email))

    # Sempre retorna sucesso para não enumerar e-mails
    if not user:
        return {"ok": True}

    # Invalida tokens anteriores não usados
    db.execute(
        delete(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id, PasswordResetToken.used.is_(False)
        )
    )

    # Cria novo token
    raw_token = secrets.token_urlsafe(32)
    token_hash = digest(raw_token)
    expires_at = now() + timedelta(hours=1)

    reset_token = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(reset_token)
    db.flush()

    # Gera URL de recuperação
    cfg = settings()
    reset_url = f"{cfg.app_origin}/reset-password?token={raw_token}"

    # Envia e-mail (loga em desenvolvimento)
    send_password_reset_email(email, reset_url)

    return {"ok": True}


@router.post("/password/reset-confirm")
def password_reset_confirm(
    body: PasswordResetConfirm,
    request: Request,
    response: Response,
    db: Session = Depends(get_db, scope="function"),
):
    """Confirma recuperação de senha com token.
    Se o usuário tem MFA habilitado, retorna desafio MFA em vez de criar sessão direta.
    """
    throttle(db, "reset-confirm:" + (request.client.host if request.client else "local"), 10)

    token_hash = digest(body.token)
    reset_token = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used.is_(False),
            PasswordResetToken.expires_at > now(),
        )
    )

    if not reset_token:
        raise HTTPException(400, "Token inválido ou expirado. Solicite nova recuperação.")

    user = db.get(User, reset_token.user_id)
    if not user:
        raise HTTPException(400, "Token inválido.")

    # Atualiza senha
    user.password_hash = hasher.hash(body.password)

    # Marca token como usado
    reset_token.used = True

    # Revoga todas as sessões do usuário
    db.execute(delete(SessionToken).where(SessionToken.user_id == user.id))

    # Se MFA habilitado, retorna desafio MFA (não cria sessão)
    if user.mfa_enabled:
        challenge_token = secrets.token_urlsafe(32)
        _store_mfa_login_challenge(user.id, challenge_token)

        backup_codes_remaining = get_backup_codes_remaining(db, user)

        return MFALoginChallenge(
            user_id=user.id,
            mfa_totp_enabled=user.mfa_totp_enabled,
            mfa_webauthn_enabled=user.mfa_webauthn_enabled,
            backup_codes_remaining=backup_codes_remaining,
            challenge_token=challenge_token,
        )

    # Sem MFA, cria sessão direta
    return create_session(db, user, response)


@router.post("/verification/send")
def verification_send(
    body: EmailVerificationRequest,
    request: Request,
    db: Session = Depends(get_db, scope="function"),
):
    """Envia e-mail de verificação. Não enumera e-mail cadastrado."""
    throttle(db, "verification-send:" + (request.client.host if request.client else "local"), 5)
    throttle(db, "verification-send-email:" + str(body.email).lower(), 3)

    email = str(body.email).lower()
    user = db.scalar(select(User).where(User.email == email))

    # Sempre retorna sucesso para não enumerar e-mails
    if not user:
        return {"ok": True}

    # Se já verificado, não precisa reenviar
    if user.email_verified:
        return {"ok": True, "already_verified": True}

    # Invalida tokens anteriores não usados
    db.execute(
        delete(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id, EmailVerificationToken.used.is_(False)
        )
    )

    # Cria novo token
    raw_token = secrets.token_urlsafe(32)
    token_hash = digest(raw_token)
    expires_at = now() + timedelta(hours=24)

    verification_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(verification_token)
    db.flush()

    # Gera URL de verificação
    cfg = settings()
    verification_url = f"{cfg.app_origin}/verify-email?token={raw_token}"

    # Envia e-mail (loga em desenvolvimento)
    send_verification_email(email, verification_url)

    return {"ok": True}


@router.post("/verification/confirm")
def verification_confirm(
    body: EmailVerificationConfirm,
    request: Request,
    db: Session = Depends(get_db, scope="function"),
):
    """Confirma verificação de e-mail com token."""
    throttle(db, "verification-confirm:" + (request.client.host if request.client else "local"), 10)

    token_hash = digest(body.token)
    verification_token = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_hash,
            EmailVerificationToken.used.is_(False),
            EmailVerificationToken.expires_at > now(),
        )
    )

    if not verification_token:
        raise HTTPException(400, "Token inválido ou expirado. Solicite novo e-mail de verificação.")

    user = db.get(User, verification_token.user_id)
    if not user:
        raise HTTPException(400, "Token inválido.")

    # Marca e-mail como verificado
    user.email_verified = True

    # Marca token como usado
    verification_token.used = True

    return {"ok": True, "email_verified": True}


@router.get("/verification/status")
def verification_status(user=Depends(current_user)):
    """Retorna status de verificação do e-mail do usuário autenticado."""
    return {"email_verified": user.email_verified}


@router.delete("/account")
def account_delete(
    body: AccountDeletionConfirm,
    request: Request,
    response: Response,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Exclui a conta do usuário autenticado (LGPD Art. 18).
    Requer confirmação de senha. Remove todos os dados em cascata e revoga a sessão.
    """
    # Verifica senha
    if not check_password(user.password_hash, body.password):
        raise HTTPException(401, "Senha incorreta. A exclusão da conta requer confirmação.")

    # Revoga a sessão atual
    db.delete(request.state.session)
    response.delete_cookie(COOKIE, path="/")

    # Exclui o usuário (CASCADE remove todos os dados owned)
    db.delete(user)

    return {
        "ok": True,
        "message": "Conta excluída permanentemente. Todos os seus dados foram removidos.",
    }
