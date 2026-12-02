import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import TOTPSecret
from app.schemas import (
    MFADisable,
    MFASetupTOTPResponse,
    MFAStatus,
    MFATOTPVerify,
    MFAWebAuthnAuthenticateBegin,
    MFAWebAuthnAuthenticateComplete,
    MFAWebAuthnRegisterBegin,
    MFAWebAuthnRegisterComplete,
)
from app.security import (
    check_password,
    current_user,
    now,
    throttle,
)
from app.services.mfa import (
    confirm_totp_secret,
    create_backup_codes,
    create_totp_secret,
    create_webauthn_authentication_options,
    create_webauthn_registration_options,
    decrypt_secret,
    disable_all_mfa,
    disable_totp,
    disable_webauthn,
    get_totp_uri,
    verify_totp_code,
    verify_webauthn_authentication,
    verify_webauthn_registration,
)

router = APIRouter(prefix="/auth/mfa", tags=["mfa"])

# Armazenamento temporário de desafios WebAuthn (em produção usar Redis ou banco)
_webauthn_challenges: dict[str, tuple[str, datetime]] = {}


def _store_challenge(user_id: str, challenge: str) -> None:
    """Armazena desafio WebAuthn com expiração de 5 minutos."""
    _webauthn_challenges[user_id] = (challenge, now() + timedelta(minutes=5))


def _get_and_remove_challenge(user_id: str) -> str | None:
    """Recupera e remove desafio WebAuthn se não expirado."""
    if user_id not in _webauthn_challenges:
        return None
    challenge, expires_at = _webauthn_challenges[user_id]
    if now() > expires_at:
        del _webauthn_challenges[user_id]
        return None
    del _webauthn_challenges[user_id]
    return challenge


@router.get("/status")
def mfa_status(user=Depends(current_user)):
    """Retorna status de MFA do usuário autenticado."""
    return MFAStatus(
        mfa_enabled=user.mfa_enabled,
        mfa_totp_enabled=user.mfa_totp_enabled,
        mfa_webauthn_enabled=user.mfa_webauthn_enabled,
        backup_codes_remaining=0,  # Será preenchido pelo frontend se necessário
    )


@router.post("/totp/setup", response_model=MFASetupTOTPResponse)
def totp_setup(
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Inicia configuração de TOTP. Retorna segredo, QR code e códigos de backup."""
    throttle(db, "mfa-totp-setup:" + (request.client.host if request.client else "local"), 5)

    # Cria segredo TOTP
    totp_secret = create_totp_secret(db, user)
    # Retorna o segredo em plaintext para o usuário configurar no autenticador
    # O segredo armazenado no banco já está criptografado (totp_secret.secret)
    plaintext_secret = decrypt_secret(totp_secret.secret)
    qr_code_url = get_totp_uri(totp_secret.secret, user.email)

    # Gera códigos de backup
    backup_codes = create_backup_codes(db, user)

    return MFASetupTOTPResponse(
        secret=plaintext_secret,
        qr_code_url=qr_code_url,
        backup_codes=backup_codes,
    )


@router.post("/totp/verify")
def totp_verify(
    body: MFATOTPVerify,
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Verifica código TOTP e confirma configuração."""
    throttle(db, "mfa-totp-verify:" + (request.client.host if request.client else "local"), 10)

    totp_secret = db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).first()
    if not totp_secret:
        raise HTTPException(400, "Configuração TOTP não iniciada. Use /totp/setup primeiro.")

    if not verify_totp_code(totp_secret.secret, body.code):
        raise HTTPException(400, "Código TOTP inválido.")

    # Confirma segredo
    confirm_totp_secret(db, user)

    return {"ok": True, "message": "TOTP configurado com sucesso."}


@router.post("/totp/disable")
def totp_disable(
    body: MFADisable,
    request: Request,
    response: Response,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Desabilita TOTP. Requer senha."""
    throttle(db, "mfa-totp-disable:" + (request.client.host if request.client else "local"), 5)

    if not check_password(user.password_hash, body.password):
        raise HTTPException(401, "Senha incorreta.")

    disable_totp(db, user)

    return {"ok": True, "message": "TOTP desabilitado."}


@router.post("/webauthn/register/begin")
def webauthn_register_begin(
    body: MFAWebAuthnRegisterBegin,
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Inicia registro de credencial WebAuthn (passkey)."""
    throttle(db, "mfa-webauthn-register:" + (request.client.host if request.client else "local"), 5)

    options = create_webauthn_registration_options(user)
    challenge = json.loads(options)["challenge"]
    _store_challenge(user.id, challenge)

    return {"options": options, "name": body.name}


@router.post("/webauthn/register/complete")
def webauthn_register_complete(
    body: MFAWebAuthnRegisterComplete,
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Completa registro de credencial WebAuthn."""
    throttle(
        db,
        "mfa-webauthn-register-complete:" + (request.client.host if request.client else "local"),
        10,
    )

    challenge = _get_and_remove_challenge(user.id)
    if not challenge:
        raise HTTPException(400, "Desafio expirado ou inválido. Tente novamente.")

    try:
        verify_webauthn_registration(db, user, body.model_dump(), challenge)
    except Exception as e:
        raise HTTPException(400, f"Falha ao registrar passkey: {str(e)}")

    return {"ok": True, "message": "Passkey registrada com sucesso."}


@router.post("/webauthn/authenticate/begin")
def webauthn_authenticate_begin(
    body: MFAWebAuthnAuthenticateBegin,
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Inicia autenticação WebAuthn."""
    throttle(
        db, "mfa-webauthn-authenticate:" + (request.client.host if request.client else "local"), 10
    )

    if not user.mfa_webauthn_enabled:
        raise HTTPException(400, "WebAuthn não configurado.")

    options = create_webauthn_authentication_options(db, user)
    challenge = json.loads(options)["challenge"]
    _store_challenge(user.id, challenge)

    return {"options": options}


@router.post("/webauthn/authenticate/complete")
def webauthn_authenticate_complete(
    body: MFAWebAuthnAuthenticateComplete,
    request: Request,
    response: Response,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Completa autenticação WebAuthn (para login com passkey)."""
    throttle(
        db,
        "mfa-webauthn-authenticate-complete:"
        + (request.client.host if request.client else "local"),
        10,
    )

    challenge = _get_and_remove_challenge(user.id)
    if not challenge:
        raise HTTPException(400, "Desafio expirado ou inválido. Tente novamente.")

    cred = verify_webauthn_authentication(db, user, body.model_dump(), challenge)
    if not cred:
        raise HTTPException(401, "Autenticação WebAuthn falhou.")

    # Cria sessão
    from app.security import create_session

    return create_session(db, user, response)


@router.post("/webauthn/disable")
def webauthn_disable(
    body: MFADisable,
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Desabilita WebAuthn. Requer senha."""
    throttle(db, "mfa-webauthn-disable:" + (request.client.host if request.client else "local"), 5)

    if not check_password(user.password_hash, body.password):
        raise HTTPException(401, "Senha incorreta.")

    disable_webauthn(db, user)

    return {"ok": True, "message": "WebAuthn desabilitado."}


@router.post("/backup-codes/regenerate")
def backup_codes_regenerate(
    request: Request,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Regenera códigos de backup. Requer autenticação MFA ativa."""
    throttle(db, "mfa-backup-regenerate:" + (request.client.host if request.client else "local"), 3)

    if not user.mfa_enabled:
        raise HTTPException(400, "MFA não está habilitado.")

    backup_codes = create_backup_codes(db, user)

    return {
        "backup_codes": backup_codes,
        "message": "Novos códigos de backup gerados. Guarde-os em local seguro.",
    }


@router.post("/disable")
def mfa_disable(
    body: MFADisable,
    request: Request,
    response: Response,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Desabilita todo MFA. Requer senha."""
    throttle(db, "mfa-disable:" + (request.client.host if request.client else "local"), 5)

    if not check_password(user.password_hash, body.password):
        raise HTTPException(401, "Senha incorreta.")

    disable_all_mfa(db, user)

    return {"ok": True, "message": "MFA desabilitado completamente."}
