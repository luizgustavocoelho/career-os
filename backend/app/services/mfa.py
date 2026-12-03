import base64
import secrets

import pyotp
from sqlalchemy.orm import Session
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    COSEAlgorithmIdentifier,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.config import settings
from app.models import BackupCode, TOTPSecret, User, WebAuthnCredential
from app.security import now
from app.security.auth import digest
from app.security.encryption import decrypt_secret, encrypt_secret


def generate_totp_secret() -> str:
    """Gera um segredo TOTP codificado em base32."""
    return pyotp.random_base32()


def get_totp_uri(encrypted_secret: str, email: str) -> str:
    """Gera a URI TOTP para QR code usando segredo criptografado."""
    secret = decrypt_secret(encrypted_secret)
    cfg = settings()
    return pyotp.totp.TOTP(secret).provisioning_uri(
        name=email,
        issuer_name=cfg.app_name or "CareerOS",
    )


def verify_totp_code(encrypted_secret: str, code: str) -> bool:
    """Verifica um código TOTP usando segredo criptografado."""
    secret = decrypt_secret(encrypted_secret)
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def generate_backup_codes(count: int = 10) -> list[str]:
    """Gera códigos de backup."""
    return [secrets.token_urlsafe(8) for _ in range(count)]


def hash_backup_code(code: str) -> str:
    """Faz hash de um código de backup (SHA-256)."""
    return digest(code)


def verify_backup_code(hashed: str, code: str) -> bool:
    """Verifica um código de backup contra seu hash SHA-256."""
    return secrets.compare_digest(hashed, digest(code))


def create_totp_secret(db: Session, user: User) -> TOTPSecret:
    """Cria ou atualiza segredo TOTP para o usuário."""
    # Remove segredo anterior não confirmado
    db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).delete()

    secret = generate_totp_secret()
    encrypted_secret = encrypt_secret(secret)
    totp_secret = TOTPSecret(user_id=user.id, secret=encrypted_secret)
    db.add(totp_secret)
    db.flush()
    return totp_secret


def confirm_totp_secret(db: Session, user: User) -> TOTPSecret | None:
    """Confirma o segredo TOTP após verificação bem-sucedida."""
    totp_secret = db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).first()
    if totp_secret:
        totp_secret.confirmed_at = now()
        user.mfa_totp_enabled = True
        user.mfa_enabled = True
        db.flush()
    return totp_secret


def disable_totp(db: Session, user: User) -> None:
    """Desabilita TOTP para o usuário."""
    db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).delete()
    user.mfa_totp_enabled = False
    if not user.mfa_webauthn_enabled:
        user.mfa_enabled = False
    db.flush()


def create_webauthn_registration_options(user: User) -> dict:
    """Cria opções de registro WebAuthn."""
    cfg = settings()
    options = generate_registration_options(
        rp_id=cfg.webauthn_rp_id or "localhost",
        rp_name=cfg.app_name or "CareerOS",
        user_id=user.id.encode(),
        user_name=user.email,
        user_display_name=user.name,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        attestation=AttestationConveyancePreference.NONE,
        supported_pub_key_algs=[
            COSEAlgorithmIdentifier.ECDSA_SHA_256,
            COSEAlgorithmIdentifier.RSASSA_PKCS1_v1_5_SHA_256,
        ],
        exclude_credentials=[],
    )
    return options_to_json(options)


def verify_webauthn_registration(
    db: Session,
    user: User,
    credential: dict,
    challenge: str,
) -> WebAuthnCredential:
    """Verifica e armazena credencial WebAuthn."""
    cfg = settings()
    verification = verify_registration_response(
        credential=credential,
        expected_challenge=challenge,
        expected_rp_id=cfg.webauthn_rp_id or "localhost",
        expected_origin=cfg.app_origin,
        require_user_verification=True,
    )

    # Store credential_id as base64url string (without padding)
    cred_id_b64url = base64.urlsafe_b64encode(verification.credential_id).decode().rstrip("=")

    webauthn_cred = WebAuthnCredential(
        user_id=user.id,
        credential_id=cred_id_b64url,
        public_key=verification.credential_public_key,
        sign_count=verification.sign_count,
        aaguid=verification.aaguid,
        name=credential.get("name", "Passkey"),
    )
    db.add(webauthn_cred)
    user.mfa_webauthn_enabled = True
    user.mfa_enabled = True
    db.flush()
    return webauthn_cred


def create_webauthn_authentication_options(db: Session, user: User) -> dict:
    """Cria opções de autenticação WebAuthn."""
    import logging
    import sys
    import traceback

    log = logging.getLogger("careeros")

    # Also print to stderr for CI visibility
    def debug_print(msg):
        print(f"[MFA DEBUG] {msg}", file=sys.stderr, flush=True)

    cfg = settings()
    credentials = db.query(WebAuthnCredential).filter(WebAuthnCredential.user_id == user.id).all()
    debug_print(f"Found {len(credentials)} WebAuthn credentials for user {user.id}")
    log.info(
        "create_webauthn_authentication_options: Found %d WebAuthn credentials for user %s",
        len(credentials),
        user.id,
    )
    # WebAuthn library expects credential_id as bytes, but we store as base64url string
    # PublicKeyCredentialDescriptor defaults type to PublicKeyCredentialType.PUBLIC_KEY
    allow_credentials = []
    for c in credentials:
        try:
            # Decode base64url (add padding if needed)
            cred_id_b64 = c.credential_id + "=" * (-len(c.credential_id) % 4)
            debug_print(f"Decoding credential_id: {c.credential_id} (len={len(c.credential_id)})")
            cred_id_bytes = base64.urlsafe_b64decode(cred_id_b64)
            debug_print(f"Decoded to {len(cred_id_bytes)} bytes: {cred_id_bytes!r}")
            log.info(
                "create_webauthn_authentication_options: Decoded credential_id %s to %d bytes",
                c.credential_id,
                len(cred_id_bytes),
            )
            # Use default type (PublicKeyCredentialType.PUBLIC_KEY) by omitting the parameter
            desc = PublicKeyCredentialDescriptor(id=cred_id_bytes)
            debug_print(f"Created descriptor: {desc}")
            log.info("create_webauthn_authentication_options: Created descriptor %s", desc)
            allow_credentials.append(desc)
        except Exception as e:
            # Log and skip invalid credential_ids
            debug_print(f"Failed to process WebAuthn credential {c.credential_id}: {e}")
            log.warning(
                "create_webauthn_authentication_options: Failed to process WebAuthn credential %s: %s",
                c.credential_id,
                e,
            )
            pass

    debug_print(
        f"Calling generate_authentication_options with {len(allow_credentials)} credentials"
    )
    log.info(
        "create_webauthn_authentication_options: Calling generate_authentication_options with %d credentials",
        len(allow_credentials),
    )
    try:
        options = generate_authentication_options(
            rp_id=cfg.webauthn_rp_id or "localhost",
            allow_credentials=allow_credentials if allow_credentials else None,
            user_verification=UserVerificationRequirement.REQUIRED,
        )
        debug_print("Generated authentication options successfully")
        log.info(
            "create_webauthn_authentication_options: Generated authentication options successfully"
        )
    except UnboundLocalError as e:
        # Re-raise with more context for debugging
        debug_print(f"UnboundLocalError in generate_authentication_options: {e}")
        debug_print(f"allow_credentials: {allow_credentials}")
        debug_print(f"Traceback: {traceback.format_exc()}")
        log.error(
            "UnboundLocalError in generate_authentication_options: %s\nallow_credentials=%s\nTraceback:\n%s",
            e,
            allow_credentials,
            traceback.format_exc(),
        )
        raise
    except Exception as e:
        debug_print(f"Error in generate_authentication_options: {e}")
        debug_print(f"Traceback: {traceback.format_exc()}")
        log.error(
            "Error in generate_authentication_options: %s\nTraceback:\n%s",
            e,
            traceback.format_exc(),
        )
        raise

    debug_print("Calling options_to_json")
    log.info("create_webauthn_authentication_options: Calling options_to_json")
    try:
        result = options_to_json(options)
        debug_print("Converted options to JSON successfully")
        log.info("create_webauthn_authentication_options: Converted options to JSON successfully")
        return result
    except UnboundLocalError as e:
        debug_print(f"UnboundLocalError in options_to_json: {e}")
        debug_print(f"Traceback: {traceback.format_exc()}")
        log.error(
            "UnboundLocalError in options_to_json: %s\nTraceback:\n%s",
            e,
            traceback.format_exc(),
        )
        raise
    except Exception as e:
        debug_print(f"Error in options_to_json: {e}")
        debug_print(f"Traceback: {traceback.format_exc()}")
        log.error(
            "Error in options_to_json: %s\nTraceback:\n%s",
            e,
            traceback.format_exc(),
        )
        raise


def verify_webauthn_authentication(
    db: Session,
    user: User,
    credential: dict,
    challenge: str,
) -> WebAuthnCredential | None:
    """Verifica autenticação WebAuthn."""
    cfg = settings()
    # The credential["id"] from the client is base64url encoded (string)
    # We need to match it with our stored base64url string
    cred_id = credential["id"]

    stored_cred = (
        db.query(WebAuthnCredential)
        .filter(
            WebAuthnCredential.user_id == user.id,
            WebAuthnCredential.credential_id == cred_id,
        )
        .first()
    )

    if not stored_cred:
        return None

    try:
        verification = verify_authentication_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=cfg.webauthn_rp_id or "localhost",
            expected_origin=cfg.app_origin,
            credential_public_key=stored_cred.public_key,
            credential_current_sign_count=stored_cred.sign_count,
            require_user_verification=True,
        )
    except Exception:
        return None

    # Atualiza contador de assinatura
    stored_cred.sign_count = verification.new_sign_count
    stored_cred.last_used_at = now()
    db.flush()
    return stored_cred


def create_backup_codes(db: Session, user: User) -> list[str]:
    """Cria novos códigos de backup para o usuário."""
    # Remove códigos anteriores
    db.query(BackupCode).filter(BackupCode.user_id == user.id).delete()

    codes = generate_backup_codes(10)
    for code in codes:
        backup_code = BackupCode(
            user_id=user.id,
            code_hash=hash_backup_code(code),
        )
        db.add(backup_code)
    db.flush()
    return codes


def verify_and_consume_backup_code(db: Session, user: User, code: str) -> bool:
    """Verifica e consome um código de backup."""
    backup_codes = (
        db.query(BackupCode)
        .filter(
            BackupCode.user_id == user.id,
            BackupCode.used_at.is_(None),
        )
        .all()
    )

    for backup_code in backup_codes:
        if verify_backup_code(backup_code.code_hash, code):
            backup_code.used_at = now()
            db.flush()
            return True
    return False


def get_backup_codes_remaining(db: Session, user: User) -> int:
    """Retorna número de códigos de backup não utilizados."""
    return (
        db.query(BackupCode)
        .filter(
            BackupCode.user_id == user.id,
            BackupCode.used_at.is_(None),
        )
        .count()
    )


def disable_webauthn(db: Session, user: User) -> None:
    """Desabilita WebAuthn para o usuário."""
    db.query(WebAuthnCredential).filter(WebAuthnCredential.user_id == user.id).delete()
    user.mfa_webauthn_enabled = False
    if not user.mfa_totp_enabled:
        user.mfa_enabled = False
    db.flush()


def disable_all_mfa(db: Session, user: User) -> None:
    """Desabilita todo MFA para o usuário."""
    db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).delete()
    db.query(WebAuthnCredential).filter(WebAuthnCredential.user_id == user.id).delete()
    db.query(BackupCode).filter(BackupCode.user_id == user.id).delete()
    user.mfa_enabled = False
    user.mfa_totp_enabled = False
    user.mfa_webauthn_enabled = False
    db.flush()
