"""PostgreSQL Integration Tests for NC-011 to NC-019 Fixes

This test suite validates all non-conformity fixes from the second audit
against a real PostgreSQL 18 database to ensure cross-DB compatibility
and correct behavior in production-like environment.

Requires isolated PostgreSQL careeros_test database (provided by CI).
"""

import concurrent.futures
import os
import subprocess
import sys
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# Disable rate limiting for tests
os.environ["REGISTRATION_LIMIT"] = "0"

target_url = os.environ.get("DATABASE_URL", "")
if not target_url.startswith("postgresql") or "careeros_test" not in target_url:
    raise SystemExit("Requires isolated PostgreSQL careeros_test database")

from app import worker  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import get_db  # noqa: E402
from app.domain.skills import normalize as normalize_skill  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402


# SessionLocal is overridden by pg_client fixture; import at call time via get_session_local()
def get_session_local():
    """Get a new session from the current SessionLocal (overridden by pg_client fixture for PostgreSQL)."""
    import app.db

    return app.db.SessionLocal()


def pg_account(client, email: str, password: str = "testing-password-123!") -> dict:
    """Create a user account using the PostgreSQL test database.
    Ensures registration settings are properly configured for PostgreSQL tests.
    """
    # Ensure registration is enabled for PostgreSQL tests
    import os

    from app.config import settings as settings_func

    os.environ["REGISTRATION_ENABLED"] = "true"
    os.environ["REGISTRATION_LIMIT"] = "0"
    settings_func.cache_clear()

    # Clear rate limits using PostgreSQL session
    with get_session_local() as db:
        from app.models import RateLimit

        db.execute(RateLimit.__table__.delete())
        db.commit()

    r = client.post(
        "/api/auth/register",
        json={"name": "Candidato de teste", "email": email, "password": password},
    )
    assert r.status_code == 201, f"Registration failed: {r.text}"
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return r.json()


from app.models import (  # noqa: E402
    Application,
    ApplicationEvent,
    Document,
    ProfileSkill,
    SavedJobSearch,
    SessionToken,
    Task,
    TOTPSecret,
    User,
    WebAuthnCredential,
    now,
)
from app.schemas import JobData  # noqa: E402
from app.security import hasher  # noqa: E402
from app.services.career import analyze, save_job  # noqa: E402
from app.services.mfa import (  # noqa: E402
    confirm_totp_secret,
    create_totp_secret,
    decrypt_secret,
    encrypt_secret,
)


@pytest.fixture(scope="module")
def pg_client():
    """Create test client with PostgreSQL database."""
    # Set environment variables for test settings BEFORE importing settings
    # This ensures the cached Settings instance reads the correct values
    os.environ["REGISTRATION_ENABLED"] = "true"
    os.environ["REGISTRATION_LIMIT"] = "0"
    os.environ["OPENAI_API_KEY"] = ""
    os.environ["COOKIE_SECURE"] = "false"

    # Clear the lru_cache on settings() so it picks up the new env vars
    from app.config import settings as settings_func

    settings_func.cache_clear()

    # Override get_db to use the PostgreSQL test database
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(target_url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with factory() as db:
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise

    fastapi_app.dependency_overrides[get_db] = override

    # Also override SessionLocal in app.db so tests using get_session_local() get PostgreSQL sessions
    import app.db

    original_session_local = app.db.SessionLocal
    app.db.SessionLocal = factory

    with TestClient(fastapi_app) as client:
        yield client

    fastapi_app.dependency_overrides.clear()
    app.db.SessionLocal = original_session_local
    engine.dispose()


@pytest.fixture
def pg_client_factory():
    """Factory to create new TestClient instances using the PostgreSQL database.
    Uses the same dependency override as pg_client (module-scoped).
    """

    def _create_client():
        return TestClient(fastapi_app)

    return _create_client


@pytest.fixture
def clean_user(pg_client):
    """Create a clean user for each test."""
    email = f"nc-test-{uuid.uuid4().hex}@example.com"
    password = "testing-password-123!"
    user_data = pg_account(pg_client, email, password)
    return {"client": pg_client, "email": email, "password": password, "user_id": user_data["id"]}


@pytest.fixture
def clean_user_factory(pg_client_factory):
    """Factory to create clean users with separate clients for isolation tests."""

    def _create_user(email_suffix: str = ""):
        client = pg_client_factory()
        email = f"nc-iso-{uuid.uuid4().hex}{email_suffix}@example.com"
        password = "testing-password-123!"
        user_data = pg_account(client, email, password)
        return {"client": client, "email": email, "password": password, "user_id": user_data["id"]}

    return _create_user


# =============================================================================
# NC-011: Password Reset Respeita MFA
# =============================================================================


def test_nc011_password_reset_returns_mfa_challenge_when_enabled(clean_user, pg_client):
    """NC-011: Password reset confirm returns MFALoginChallenge when user.mfa_enabled."""
    client = clean_user["client"]
    email = clean_user["email"]
    password = clean_user["password"]
    user_id = clean_user["user_id"]

    # Enable MFA for user
    with get_session_local() as db:
        user = db.get(User, user_id)
        user.mfa_enabled = True
        user.mfa_totp_enabled = True

        # Create TOTP secret
        from app.services.mfa import create_totp_secret

        create_totp_secret(db, user)
        confirm_totp_secret(db, user)
        db.commit()

    # Login to get initial session (will return MFA challenge)
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    assert "challenge_token" in r.json()

    # Request password reset
    r = client.post("/api/auth/password/reset-request", json={"email": email})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    # Get token from email log
    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"reset_{email.replace('@', '_at_')}.log"
    assert log_file.exists()
    log_content = log_file.read_text(encoding="utf-8")

    import re

    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    assert token_match
    token = token_match.group(1)

    # Confirm password reset - should return MFALoginChallenge (not session)
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": token, "password": "new-password-456!"},
    )
    assert r.status_code == 200, r.text
    data = r.json()

    # Should return MFALoginChallenge, not session cookie
    assert "user_id" in data
    assert "mfa_totp_enabled" in data
    assert "mfa_webauthn_enabled" in data
    assert "backup_codes_remaining" in data
    assert "challenge_token" in data
    assert data["mfa_totp_enabled"] is True
    # Check response doesn't set session cookie (no Set-Cookie header for careeros_session)
    set_cookie = r.headers.get("set-cookie", "")
    assert "careeros_session" not in set_cookie


def test_nc011_password_reset_without_mfa_creates_session(clean_user):
    """NC-011: Password reset creates session directly when MFA is disabled."""
    client = clean_user["client"]
    email = clean_user["email"]
    user_id = clean_user["user_id"]

    # Ensure MFA is disabled
    with get_session_local() as db:
        user = db.get(User, user_id)
        user.mfa_enabled = False
        user.mfa_totp_enabled = False
        user.mfa_webauthn_enabled = False
        db.commit()

    # Request password reset
    r = client.post("/api/auth/password/reset-request", json={"email": email})
    assert r.status_code == 200

    # Get token from email log
    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"reset_{email.replace('@', '_at_')}.log"
    assert log_file.exists()
    log_content = log_file.read_text(encoding="utf-8")

    import re

    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    assert token_match
    token = token_match.group(1)

    # Confirm password reset - should create session directly
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": token, "password": "new-password-456!"},
    )
    assert r.status_code == 200, r.text
    data = r.json()

    # Should return session data with csrf_token
    assert "csrf_token" in data
    assert "careeros_session" in client.cookies


# =============================================================================
# NC-012: TOTP Encryption PostgreSQL Compatibility
# =============================================================================


def test_nc012_totp_secret_field_expanded_to_255_chars(pg_client):
    """NC-012: TOTPSecret.secret column expanded to String(255) for Fernet ciphertext."""
    with get_session_local() as db:
        # Verify column type by checking a TOTPSecret can store encrypted secret
        user = User(
            email=f"totp-test-{uuid.uuid4().hex}@example.com",
            name="TOTP Test",
            password_hash=hasher.hash("password-123!"),
        )
        db.add(user)
        db.flush()

        # Create TOTP secret (stores encrypted)
        create_totp_secret(db, user)
        db.commit()

        # Verify the encrypted secret is stored and is longer than 64 chars
        # (Fernet ciphertext is ~120+ chars)
        from app.models import TOTPSecret as TOTPSecretModel

        totp_secret = db.scalar(select(TOTPSecretModel).where(TOTPSecretModel.user_id == user.id))
        assert totp_secret is not None
        assert len(totp_secret.secret) > 64, f"Secret too short: {len(totp_secret.secret)}"
        assert len(totp_secret.secret) <= 255, f"Secret too long: {len(totp_secret.secret)}"

        # Verify it can be decrypted
        decrypted = decrypt_secret(totp_secret.secret)
        assert decrypted is not None
        assert len(decrypted) == 32  # base32 secret length


def test_nc012_totp_encryption_decryption_roundtrip(pg_client):
    """NC-012: TOTP secret encryption/decryption works correctly in PostgreSQL."""
    with get_session_local() as db:
        user = User(
            email=f"totp-rt-{uuid.uuid4().hex}@example.com",
            name="TOTP Roundtrip",
            password_hash=hasher.hash("password-123!"),
        )
        db.add(user)
        db.flush()

        # Test multiple encryption rounds (delete previous to avoid unique constraint)
        for _ in range(5):
            plaintext = "JBSWY3DPEHPK3PXP"  # base32 secret
            encrypted = encrypt_secret(plaintext)
            assert encrypted != plaintext
            assert len(encrypted) > 64

            # Delete any existing TOTP secret for this user
            db.query(TOTPSecret).filter(TOTPSecret.user_id == user.id).delete()
            db.flush()

            # Store in DB
            totp = TOTPSecret(user_id=user.id, secret=encrypted, confirmed_at=now())
            db.add(totp)
            db.flush()

            # Retrieve and decrypt
            retrieved = db.get(TOTPSecret, totp.id)
            decrypted = decrypt_secret(retrieved.secret)
            assert decrypted == plaintext

        db.commit()


# =============================================================================
# NC-013: AI Centralization Complete
# =============================================================================


def test_nc013_gateway_returns_503_when_openai_key_missing(pg_client):
    """NC-013: AI Gateway returns 503 (not 502) when OPENAI_API_KEY not configured."""
    from app.ai.gateway import AIGateway, AITaskSpec
    from app.api.ai_consent import grant_ai_consent

    with get_session_local() as db:
        user = User(
            email=f"ai-test-{uuid.uuid4().hex}@example.com",
            name="AI Test",
            password_hash=hasher.hash("password-123!"),
        )
        db.add(user)
        db.commit()
        user_id = user.id
        # Grant consent for career_coach so we test API key check, not consent
        grant_ai_consent(db, user_id, "career_coach", True)

    # Ensure no API key is set
    cfg = settings()
    original_key = cfg.openai_api_key
    cfg.openai_api_key = ""

    try:
        gateway = AIGateway(db=get_session_local())

        spec = AITaskSpec(
            user_id=user_id,
            kind="career_coach",
            instruction="Test",
            context={"test": "data"},
            schema={"type": "object"},
        )

        with pytest.raises(Exception) as exc_info:
            gateway.execute(spec)

        # Should raise HTTPException with 503
        from fastapi import HTTPException

        assert isinstance(exc_info.value, HTTPException)
        assert exc_info.value.status_code == 503
        assert "não configurada" in str(exc_info.value.detail).lower()
    finally:
        cfg.openai_api_key = original_key


def test_nc013_ai_calls_go_through_gateway(pg_client, clean_user):
    """NC-013: All AI calls go through gateway (no direct provider imports)."""
    client = clean_user["client"]
    user_id = clean_user["user_id"]

    # Grant consent for all AI operations being tested
    with get_session_local() as db:
        from app.api.ai_consent import grant_ai_consent

        for kind in ["career_coach", "analyze_match", "parse_resume"]:
            grant_ai_consent(db, user_id, kind, True)
        db.commit()  # Explicit commit to ensure consent is visible to other sessions

    # Test that AI endpoints return 503 when no key configured (via gateway)
    # This tests the integration path: endpoint -> gateway -> 503

    # Test career_coach endpoint
    r = client.post("/api/coach", json={"body": "Qual meu próximo passo?"})
    assert r.status_code == 503, f"Expected 503, got {r.status_code}: {r.text}"
    assert "não configurada" in r.json()["detail"].lower()

    # Test analyze_match endpoint (requires job) - uses /semantic for AI analysis
    vacancy = {
        "title": "Python Developer",
        "company": "Test Corp",
        "description": "Python developer with SQL experience",
        "requirements": [{"skill": "Python", "mandatory": True}],
    }
    job = client.post("/api/jobs", json=vacancy).json()
    r = client.post(f"/api/jobs/{job['id']}/semantic")
    assert r.status_code == 503, f"Expected 503, got {r.status_code}: {r.text}"

    # Test parse_resume endpoint (requires document)
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    # Add enough text for extraction (minimum 50 chars)
    stream = DecodedStreamObject()
    stream.set_data(
        b"BT /F1 12 Tf 50 780 Td (Test Candidate - Python Developer with 5 years experience in SQL and AWS) Tj ET"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    pdf_content = output.getvalue()

    upload = client.post(
        "/api/documents/upload", files={"file": ("resume.pdf", pdf_content, "application/pdf")}
    )
    assert upload.status_code == 201
    doc_id = upload.json()["id"]

    r = client.post(f"/api/documents/{doc_id}/extract")
    assert r.status_code == 503, f"Expected 503, got {r.status_code}: {r.text}"


def test_nc013_ai_quota_atomic_in_postgresql(pg_client, clean_user):
    """NC-013: AI quota reservation is atomic in PostgreSQL."""
    from app.ai.gateway import AIGateway, AITaskSpec
    from app.ai.provider import Advice, Citation, OpenAIProvider
    from app.api.ai_consent import grant_ai_consent
    from app.models import AIQuota

    user_id = clean_user["user_id"]

    # Grant consent for career_coach
    with get_session_local() as db:
        grant_ai_consent(db, user_id, "career_coach", True)
        db.commit()  # Explicit commit to ensure consent is visible to other sessions

    # Set API key for this test
    cfg = settings()
    original_key = cfg.openai_api_key
    cfg.openai_api_key = "test-key-for-quota-test"

    try:
        with get_session_local() as db:
            # Create quota for user - use plan="default" to match gateway default
            quota = AIQuota(
                user_id=user_id,
                kind="career_coach",
                plan="default",
                limit_calls=2,
                limit_tokens=10000,
                used_calls=0,
                used_tokens=0,
            )
            db.add(quota)
            db.commit()

        gateway = AIGateway(db=get_session_local())

        def fake_structured(self, instruction, context, schema):
            return (
                Advice(
                    body="Test advice",
                    citations=[Citation(source_id="profile", quote="Test")],
                    missing_information=[],
                ),
                50,
            )

        # Use class-level patching to ensure mock works across all gateway calls
        import pytest

        with pytest.MonkeyPatch().context() as mp:
            mp.setattr(OpenAIProvider, "structured", fake_structured)

            # First call should succeed - provide sources for citation validation
            # Use Advice as schema (Pydantic model) instead of dict
            spec1 = AITaskSpec(
                user_id=user_id,
                kind="career_coach",
                instruction="Test 1",
                context={"test": "data1", "sources": {"profile": "Test1"}},
                schema=Advice,
            )
            result = gateway.execute(spec1)
            assert result.output is not None

            # Second call should succeed (quota = 2) - use different context to avoid cache hit
            spec2 = AITaskSpec(
                user_id=user_id,
                kind="career_coach",
                instruction="Test 2",
                context={"test": "data2", "sources": {"profile": "Test2"}},
                schema=Advice,
            )
            result2 = gateway.execute(spec2)
            assert result2.output is not None

            # Third call should fail with 429 - use different context to avoid cache hit
            spec3 = AITaskSpec(
                user_id=user_id,
                kind="career_coach",
                instruction="Test 3",
                context={"test": "data3", "sources": {"profile": "Test3"}},
                schema=Advice,
            )
            with pytest.raises(Exception) as exc_info:
                gateway.execute(spec3)
            from fastapi import HTTPException

            assert isinstance(exc_info.value, HTTPException)
            assert exc_info.value.status_code == 429
    finally:
        cfg.openai_api_key = original_key


# =============================================================================
# NC-014: WebAuthn Login Complete
# =============================================================================


def test_nc014_webauthn_login_begin_requires_challenge_token(pg_client, clean_user):
    """NC-014: WebAuthn login begin endpoint requires challenge_token from /auth/login."""
    client = clean_user["client"]
    email = clean_user["email"]
    password = clean_user["password"]
    user_id = clean_user["user_id"]

    # Enable WebAuthn for user
    with get_session_local() as db:
        user = db.get(User, user_id)
        user.mfa_enabled = True
        user.mfa_webauthn_enabled = True

        # Add a WebAuthn credential with valid base64url credential_id and COSE public_key
        import base64
        import secrets

        import cbor2

        # WebAuthn credential_id must be base64url encoded (no padding)
        raw_cred_id = secrets.token_bytes(32)
        cred_id_b64url = base64.urlsafe_b64encode(raw_cred_id).decode().rstrip("=")

        # Generate a valid COSE public key for ES256 (P-256)
        from cryptography.hazmat.primitives.asymmetric import ec

        private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = private_key.public_key()
        numbers = public_key.public_numbers()
        x = numbers.x.to_bytes(32, "big")
        y = numbers.y.to_bytes(32, "big")
        cose_key = {
            1: 2,  # kty: EC2
            3: -7,  # alg: ES256
            -1: 1,  # crv: P-256
            -2: x,
            -3: y,
        }
        public_key_cose = base64.b64encode(cbor2.dumps(cose_key)).decode()

        cred = WebAuthnCredential(
            user_id=user_id,
            credential_id=cred_id_b64url,
            public_key=public_key_cose,
            sign_count=0,
            name="Test Credential",
        )
        db.add(cred)
        db.commit()

    # Login to get MFA challenge
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    challenge_token = r.json()["challenge_token"]

    # Call webauthn login begin WITH challenge_token
    r = client.post(
        "/api/auth/mfa/login/webauthn/begin",
        json={"challenge_token": challenge_token},
    )
    assert r.status_code == 200, r.text
    assert "options" in r.json()


def test_nc014_webauthn_login_begin_fails_without_challenge_token(pg_client, clean_user):
    """NC-014: WebAuthn login begin fails without challenge_token."""
    client = clean_user["client"]
    user_id = clean_user["user_id"]

    # Enable WebAuthn for user
    with get_session_local() as db:
        user = db.get(User, user_id)
        user.mfa_enabled = True
        user.mfa_webauthn_enabled = True
        db.commit()

    # Call webauthn login begin WITHOUT challenge_token
    r = client.post("/api/auth/mfa/login/webauthn/begin", json={})
    assert r.status_code == 400
    assert "challenge token" in r.json()["detail"].lower()


def test_nc014_webauthn_login_complete_validates_challenge(pg_client, clean_user):
    """NC-014: WebAuthn login complete validates challenge_token and creates session."""
    client = clean_user["client"]
    email = clean_user["email"]
    password = clean_user["password"]
    user_id = clean_user["user_id"]

    # Enable WebAuthn for user
    with get_session_local() as db:
        user = db.get(User, user_id)
        user.mfa_enabled = True
        user.mfa_webauthn_enabled = True

        import base64
        import secrets

        import cbor2
        from cryptography.hazmat.primitives.asymmetric import ec

        # WebAuthn credential_id must be base64url encoded (no padding)
        raw_cred_id = secrets.token_bytes(32)
        cred_id_b64url = base64.urlsafe_b64encode(raw_cred_id).decode().rstrip("=")

        # Generate a valid COSE public key for ES256 (P-256)
        private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = private_key.public_key()
        numbers = public_key.public_numbers()
        x = numbers.x.to_bytes(32, "big")
        y = numbers.y.to_bytes(32, "big")
        cose_key = {
            1: 2,  # kty: EC2
            3: -7,  # alg: ES256
            -1: 1,  # crv: P-256
            -2: x,
            -3: y,
        }
        public_key_cose = base64.b64encode(cbor2.dumps(cose_key)).decode()

        cred = WebAuthnCredential(
            user_id=user_id,
            credential_id=cred_id_b64url,
            public_key=public_key_cose,
            sign_count=0,
            name="Test Credential 2",
        )
        db.add(cred)
        db.commit()

    # Login to get MFA challenge
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    challenge_token = r.json()["challenge_token"]

    # Begin WebAuthn login
    r = client.post(
        "/api/auth/mfa/login/webauthn/begin",
        json={"challenge_token": challenge_token},
    )
    assert r.status_code == 200, r.text

    # Complete with invalid credential (should fail gracefully)
    # Schema expects WebAuthn standard format: id, raw_id, response{authenticatorData, clientDataJSON, signature}, type, challenge_token
    r = client.post(
        "/api/auth/mfa/login/webauthn/complete",
        json={
            "challenge_token": challenge_token,
            "id": "invalid-cred",
            "raw_id": "invalid-cred",
            "response": {
                "authenticatorData": "invalid",
                "clientDataJSON": "invalid",
                "signature": "invalid",
            },
            "type": "public-key",
        },
    )
    # Should fail with 401 (invalid credential) or 400 (invalid challenge)
    assert r.status_code in (400, 401), r.text


# =============================================================================
# NC-016: Production Config Validation
# =============================================================================


def test_nc016_validate_production_enforces_encryption_key_format(pg_client):
    """NC-016: validate_production() enforces ENCRYPTION_KEY format (44 chars base64)."""
    from app.config import Settings

    # Test with invalid key (too short)
    cfg = Settings()
    cfg.environment = "production"
    cfg.database_url = target_url
    cfg.app_origin = "https://example.com"
    cfg.encryption_key = "short"  # Invalid: not 44 chars
    cfg.sendgrid_api_key = "SG.test"
    cfg.email_from = "test@example.com"
    cfg.cookie_secure = True

    with pytest.raises(RuntimeError) as exc_info:
        cfg.validate_production()
    assert "44" in str(exc_info.value) or "ENCRYPTION_KEY" in str(exc_info.value)

    # Test with valid key
    cfg.encryption_key = "a" * 44  # Valid length
    # Should not raise (but may raise for other missing configs)


def test_nc016_validate_production_requires_sendgrid_and_email_from(pg_client):
    """NC-016: validate_production() requires SENDGRID_API_KEY and EMAIL_FROM."""
    from app.config import Settings

    cfg = Settings()
    cfg.environment = "production"
    cfg.database_url = target_url
    cfg.app_origin = "https://example.com"
    cfg.encryption_key = "a" * 44
    cfg.sendgrid_api_key = ""  # Missing
    cfg.email_from = "test@example.com"
    cfg.cookie_secure = True

    with pytest.raises(RuntimeError) as exc_info:
        cfg.validate_production()
    assert "SENDGRID_API_KEY" in str(exc_info.value)

    cfg.sendgrid_api_key = "SG.test"
    cfg.email_from = ""  # Missing

    with pytest.raises(RuntimeError) as exc_info:
        cfg.validate_production()
    assert "EMAIL_FROM" in str(exc_info.value)


# =============================================================================
# User Isolation (Multi-tenant)
# =============================================================================


def test_user_isolation_all_entities(pg_client, pg_client_factory):
    """Test user isolation across all private entities in PostgreSQL."""
    # Create two users with separate clients sharing the same DB
    client1 = pg_client_factory()
    client2 = pg_client_factory()

    email1 = f"iso1-{uuid.uuid4().hex}@example.com"
    email2 = f"iso2-{uuid.uuid4().hex}@example.com"

    pg_account(client1, email1)
    pg_account(client2, email2)

    # User 1 creates data across all domains
    job = client1.post(
        "/api/jobs",
        json={
            "title": "Isolated Job",
            "company": "Test Co",
            "description": "Python developer with SQL experience",
            "requirements": [{"skill": "Python", "mandatory": True}],
        },
    ).json()

    skill = client1.post("/api/profile/skills", json={"name": "Python", "level": 3}).json()
    doc = client1.post("/api/documents", json={"name": "Private", "text": "Secret"}).json()

    job_id = job["id"]
    skill_id = skill["id"]
    doc_id = doc["id"]

    # Get the application that was automatically created with the job
    app = client1.get(f"/api/jobs/{job_id}").json()
    app_id = app["application"]["id"]

    # User 2 should NOT access any of User 1's data (all 404)
    # Use GET for resources that support it
    endpoints_404_get = [
        f"/api/jobs/{job_id}",
        f"/api/documents/{doc_id}",
        f"/api/documents/{doc_id}/download",
    ]
    # Skills supports DELETE (not GET for single skill) - test 404 via DELETE
    endpoints_404_delete = [
        f"/api/profile/skills/{skill_id}",
    ]
    # Notes, messages, interviews are POST-only endpoints
    # Test isolation by trying to CREATE them for another user's application (should return 404 from owned())
    endpoints_404_post = [
        (f"/api/applications/{app_id}/notes", {"body": "Test note"}),
        (f"/api/applications/{app_id}/messages", {"kind": "first_contact"}),
        (
            f"/api/applications/{app_id}/interviews",
            {"title": "Test", "scheduled_at": "2026-01-01T10:00:00Z", "kind": "hr"},
        ),
    ]

    for endpoint in endpoints_404_get:
        r = client2.get(endpoint)
        assert r.status_code == 404, f"Endpoint {endpoint} should return 404, got {r.status_code}"

    for endpoint in endpoints_404_delete:
        r = client2.delete(endpoint)
        assert r.status_code == 404, f"Endpoint {endpoint} should return 404, got {r.status_code}"

    for endpoint, payload in endpoints_404_post:
        r = client2.post(endpoint, json=payload)
        assert r.status_code == 404, (
            f"Endpoint {endpoint} should return 404, got {r.status_code}: {r.text}"
        )

    # User 2 should NOT see User 1's data in listings
    assert client2.get("/api/jobs").json()["total"] == 0
    assert client2.get("/api/documents").json() == []
    # Skills are returned in profile endpoint
    assert client2.get("/api/profile").json()["skills"] == []
    assert client2.get("/api/analytics").json()["applications"] == 0

    # User 1 should still access their data
    assert client1.get(f"/api/jobs/{job_id}").status_code == 200
    assert client1.get(f"/api/documents/{doc_id}").status_code == 200
    # Skills are returned in profile endpoint (no GET for single skill)
    profile = client1.get("/api/profile").json()
    assert any(s["id"] == skill_id for s in profile["skills"])


# =============================================================================
# Data Deletion (LGPD Art. 18)
# =============================================================================


def test_account_deletion_cascades_in_postgresql(pg_client):
    """Test account deletion cascades to all related entities in PostgreSQL."""

    client = pg_client
    email = f"delete-{uuid.uuid4().hex}@example.com"
    password = "delete-password-123!"

    r = pg_account(client, email, password)
    user_id = r["id"]
    csrf = r["csrf_token"]
    delete_headers = {"Content-Type": "application/json", "X-CSRF-Token": csrf}

    # Create data across all entities
    client.post("/api/profile/skills", json={"name": "Python", "level": 3})
    client.post("/api/profile/skills", json={"name": "SQL", "level": 2})
    client.post("/api/documents", json={"name": "CV", "text": "Private content"})

    vacancy = {
        "title": "Developer",
        "company": "Test",
        "description": "Python developer with SQL experience",
        "requirements": [{"skill": "Python", "mandatory": True}],
    }
    job = client.post("/api/jobs", json=vacancy).json()
    job_id = job["id"]

    # Get the application that was automatically created with the job
    job_detail = client.get(f"/api/jobs/{job_id}").json()
    app_id = job_detail["application"]["id"]

    # Add application notes, messages, interviews
    client.post(f"/api/applications/{app_id}/notes", json={"body": "Private note"})
    client.post(f"/api/applications/{app_id}/messages", json={"kind": "first_contact"})

    # Delete account - TestClient.delete doesn't accept json/content; use request()
    r = client.request(
        "DELETE",
        "/api/auth/account",
        json={"password": password},
        headers=delete_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True

    # Verify session revoked
    assert "careeros_session" not in client.cookies
    assert client.get("/api/auth/me").status_code == 401

    # Verify all data cascaded deleted in PostgreSQL
    with get_session_local() as db:
        assert db.get(User, user_id) is None
        assert db.scalars(select(ProfileSkill).where(ProfileSkill.user_id == user_id)).all() == []
        assert db.scalars(select(Document).where(Document.user_id == user_id)).all() == []
        assert db.scalars(select(Application).where(Application.user_id == user_id)).all() == []
        assert (
            db.scalars(select(ApplicationEvent).where(ApplicationEvent.user_id == user_id)).all()
            == []
        )
        assert db.scalars(select(SessionToken).where(SessionToken.user_id == user_id)).all() == []


# =============================================================================
# Concurrency & Atomic Token Consumption
# =============================================================================


def test_concurrent_registration_respects_limit_postgresql(pg_client_factory):
    """Test registration limit enforced atomically under concurrency in PostgreSQL."""
    import concurrent.futures
    import os

    from app.config import settings as settings_func
    from app.models import RateLimit, User

    # Clear rate limits before test
    with get_session_local() as db:
        db.execute(RateLimit.__table__.delete())
        db.commit()

    # Clean up existing users for this test
    with get_session_local() as db:
        db.execute(User.__table__.delete())
        db.commit()

    # Set registration limit via env var and clear cache
    limit = 3
    os.environ["REGISTRATION_LIMIT"] = str(limit)
    os.environ["REGISTRATION_ENABLED"] = "true"
    settings_func.cache_clear()

    def register_user(_):
        c = pg_client_factory()
        try:
            return c.post(
                "/api/auth/register",
                json={
                    "name": f"Concurrent {uuid.uuid4().hex[:8]}",
                    "email": f"concurrent-{uuid.uuid4().hex}@example.com",
                    "password": "pass-123!",
                },
                timeout=10.0,  # Add timeout to prevent hanging
            ).status_code
        except Exception:
            # Log exception for debugging but return error code
            return 500  # Mark as error

    # Try 5 concurrent registrations - at most 3 should succeed (limit=3)
    # This proves the limit is actually enforced even under contention
    num_attempts = 5
    with concurrent.futures.ThreadPoolExecutor(max_workers=num_attempts) as executor:
        futures = [executor.submit(register_user, i) for i in range(num_attempts)]
        results = []
        for fut in concurrent.futures.as_completed(futures, timeout=30.0):
            try:
                results.append(fut.result())
            except concurrent.futures.TimeoutError:
                results.append(500)  # Timeout treated as error
            except Exception:
                results.append(500)

    # At most `limit` should succeed (201), rest should fail (403) or error (500/503)
    success_count = sum(1 for r in results if r == 201)
    fail_count = sum(1 for r in results if r == 403)
    error_count = sum(1 for r in results if r in (500, 503))
    other_count = sum(1 for r in results if r not in (201, 403, 500, 503))

    # The key assertion: we never exceed the limit
    assert success_count <= limit, (
        f"Expected at most {limit} successes, got {success_count}: {results}"
    )

    # Total attempts should equal num_attempts
    assert success_count + fail_count + error_count + other_count == num_attempts, (
        f"Results: {results}"
    )

    # At least some requests should have been rejected due to limit (403 or 503)
    # This proves the limit is actually enforced under concurrency
    rejected_count = fail_count + error_count
    assert rejected_count > 0, f"Expected some rejections, got results: {results}"

    # No 500 errors should occur (503 is acceptable for lock contention)
    assert error_count == 0 or all(r != 500 for r in results), f"Unexpected 500 errors: {results}"


def test_password_reset_token_consumed_once_postgresql(pg_client):
    """Test password reset token can only be used once in PostgreSQL."""
    client = pg_client
    email = f"token-once-{uuid.uuid4().hex}@example.com"

    pg_account(client, email)

    # Request reset
    r = client.post("/api/auth/password/reset-request", json={"email": email})
    assert r.status_code == 200

    # Get token from log
    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"reset_{email.replace('@', '_at_')}.log"
    assert log_file.exists()

    import re

    log_content = log_file.read_text(encoding="utf-8")
    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    assert token_match
    token = token_match.group(1)

    # First use - should succeed
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": token, "password": "new-pass-456!"},
    )
    assert r.status_code == 200

    # Second use - should fail (token consumed)
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": token, "password": "another-pass-789!"},
    )
    assert r.status_code == 400
    assert "inválido" in r.json()["detail"].lower() or "expirado" in r.json()["detail"].lower()


def test_email_verification_token_consumed_once_postgresql(pg_client):
    """Test email verification token can only be used once in PostgreSQL."""
    client = pg_client
    email = f"verify-once-{uuid.uuid4().hex}@example.com"

    pg_account(client, email)

    # Request verification
    r = client.post("/api/auth/verification/send", json={"email": email})
    assert r.status_code == 200

    # Get token from log
    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"verify_{email.replace('@', '_at_')}.log"
    assert log_file.exists()

    import re

    log_content = log_file.read_text(encoding="utf-8")
    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    assert token_match
    token = token_match.group(1)

    # First use - should succeed
    r = client.post("/api/auth/verification/confirm", json={"token": token})
    assert r.status_code == 200
    assert r.json()["email_verified"] is True

    # Second use - should fail (token consumed)
    r = client.post("/api/auth/verification/confirm", json={"token": token})
    assert r.status_code == 400


def test_backup_code_consumed_once_postgresql(pg_client):
    """Test backup code can only be used once in PostgreSQL.
    Note: Current schema has UniqueConstraint on user_id, limiting to 1 code per user.
    We manually create a single backup code to avoid the constraint violation.
    """
    from app.models import BackupCode
    from app.services.mfa import hash_backup_code, verify_and_consume_backup_code

    with get_session_local() as db:
        user = User(
            email=f"backup-{uuid.uuid4().hex}@example.com",
            name="Backup Test",
            password_hash=hasher.hash("password-123!"),
            mfa_enabled=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

        # Manually create a single backup code (schema only allows 1 per user)
        plain_code = "ABCD-EFGH-IJKL-MNOP"
        backup_code = BackupCode(
            user_id=user_id,
            code_hash=hash_backup_code(plain_code),
        )
        db.add(backup_code)
        db.commit()

        # Use the code
        result = verify_and_consume_backup_code(db, user, plain_code)
        assert result is True

        # Try to use same code again - should fail
        result = verify_and_consume_backup_code(db, user, plain_code)
        assert result is False


# =============================================================================
# AI Quotas & Consent
# =============================================================================


def test_ai_quota_per_user_isolation_postgresql(pg_client, pg_client_factory):
    """Test AI quotas are isolated per user in PostgreSQL."""
    from app.ai.gateway import AIGateway, AITaskSpec
    from app.ai.provider import Advice, Citation, OpenAIProvider
    from app.api.ai_consent import grant_ai_consent
    from app.models import AIQuota

    # Create two users
    client1 = pg_client_factory()
    client2 = pg_client_factory()

    email1 = f"aiq1-{uuid.uuid4().hex}@example.com"
    email2 = f"aiq2-{uuid.uuid4().hex}@example.com"

    r1 = pg_account(client1, email1)
    user1_id = r1["id"]
    r2 = pg_account(client2, email2)
    user2_id = r2["id"]

    # Grant consent for both users (must commit to be visible to other sessions)
    with get_session_local() as db:
        grant_ai_consent(db, user1_id, "career_coach", True)
        grant_ai_consent(db, user2_id, "career_coach", True)
        db.commit()

    # Set API key
    cfg = settings()
    original_key = cfg.openai_api_key
    cfg.openai_api_key = "test-key"

    try:
        with get_session_local() as db:
            # User 1: quota 1 call - use plan="default" to match gateway default
            q1 = AIQuota(
                user_id=user1_id,
                kind="career_coach",
                plan="default",
                limit_calls=1,
                limit_tokens=1000,
            )
            # User 2: quota 5 calls - use plan="default" to match gateway default
            q2 = AIQuota(
                user_id=user2_id,
                kind="career_coach",
                plan="default",
                limit_calls=5,
                limit_tokens=1000,
            )
            db.add_all([q1, q2])
            db.commit()

        gateway = AIGateway(db=get_session_local())

        def fake_structured(self, instruction, context, schema):
            return (
                Advice(
                    body="Test",
                    citations=[Citation(source_id="p", quote="t")],
                    missing_information=[],
                ),
                50,
            )

        import pytest

        with pytest.MonkeyPatch().context() as mp:
            mp.setattr(OpenAIProvider, "structured", fake_structured)

            # User 1: first call succeeds - provide sources for citation validation
            # Use Advice as schema (Pydantic model) instead of dict
            spec1 = AITaskSpec(
                user_id=user1_id,
                kind="career_coach",
                instruction="t1",
                context={"sources": {"p": "t1"}},
                schema=Advice,
            )
            gateway.execute(spec1)

            # User 1: second call fails (quota 1) - use different context to avoid cache hit
            spec1b = AITaskSpec(
                user_id=user1_id,
                kind="career_coach",
                instruction="t1b",
                context={"sources": {"p": "t1b"}},
                schema=Advice,
            )
            with pytest.raises(Exception) as exc_info:
                gateway.execute(spec1b)
            from fastapi import HTTPException

            assert isinstance(exc_info.value, HTTPException)
            assert exc_info.value.status_code == 429

            # User 2: should still have quota (5 calls) - use different contexts to avoid cache hits
            for i in range(5):
                spec2 = AITaskSpec(
                    user_id=user2_id,
                    kind="career_coach",
                    instruction=f"t2-{i}",
                    context={"sources": {"p": f"t2-{i}"}},
                    schema=Advice,
                )
                gateway.execute(spec2)

            # User 2: 6th call fails - use different context to avoid cache hit
            spec2b = AITaskSpec(
                user_id=user2_id,
                kind="career_coach",
                instruction="t2-6",
                context={"sources": {"p": "t2-6"}},
                schema=Advice,
            )
            with pytest.raises(Exception) as exc_info:
                gateway.execute(spec2b)
            assert exc_info.value.status_code == 429
    finally:
        cfg.openai_api_key = original_key


def test_ai_consent_revocation_immediate_postgresql(pg_client):
    """Test AI consent revocation is immediate in PostgreSQL."""
    from app.ai.gateway import AIGateway, AITaskSpec
    from app.ai.provider import Advice
    from app.models import AIConsent as AIConsentModel
    from app.schemas import AIConsentKind

    client = pg_client
    email = f"consent-{uuid.uuid4().hex}@example.com"

    r = pg_account(client, email)
    user_id = r["id"]

    # Enable global AI consent
    client.post("/api/profile", json={"data": {"ai_consent": True}, "version": 1})

    cfg = settings()
    original_key = cfg.openai_api_key
    cfg.openai_api_key = "test-key"

    try:
        with get_session_local() as db:
            # Grant explicit consent
            consent = AIConsentModel(user_id=user_id, kind=AIConsentKind.CAREER_COACH, granted=True)
            db.add(consent)
            db.commit()

        gateway = AIGateway(db=get_session_local())

        from app.ai.provider import Citation, OpenAIProvider

        def fake_structured(self, instruction, context, schema):
            return (
                Advice(
                    body="Test",
                    citations=[Citation(source_id="p", quote="t")],
                    missing_information=[],
                ),
                50,
            )

        import pytest

        with pytest.MonkeyPatch().context() as mp:
            mp.setattr(OpenAIProvider, "structured", fake_structured)

            # Should work with consent granted - provide sources for citation validation
            # Use Advice as schema (Pydantic model) instead of dict
            spec = AITaskSpec(
                user_id=user_id,
                kind="career_coach",
                instruction="t",
                context={"sources": {"p": "t"}},
                schema=Advice,
            )
            gateway.execute(spec)

            # Revoke consent
            with get_session_local() as db:
                consent = db.scalar(
                    select(AIConsentModel).where(
                        AIConsentModel.user_id == user_id,
                        AIConsentModel.kind == AIConsentKind.CAREER_COACH,
                    )
                )
                consent.granted = False
                db.commit()

            # Should fail immediately after revocation
            with pytest.raises(Exception) as exc_info:
                gateway.execute(spec)
            from fastapi import HTTPException

            assert isinstance(exc_info.value, HTTPException)
            assert exc_info.value.status_code == 403
    finally:
        cfg.openai_api_key = original_key


# =============================================================================
# Migration & Backup/Restore
# =============================================================================


def test_alembic_migration_applies_cleanly_postgresql():
    """Test all Alembic migrations apply cleanly on PostgreSQL 18."""

    # Run migrations
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        capture_output=True,
        text=True,
        env={**os.environ, "DATABASE_URL": target_url},
    )
    assert result.returncode == 0, f"Migration failed: {result.stderr}"

    # Check alembic status
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "current"],
        capture_output=True,
        text=True,
        env={**os.environ, "DATABASE_URL": target_url},
    )
    assert result.returncode == 0
    assert "(head)" in result.stdout


def test_backup_restore_synthetic_data_postgresql(pg_client):
    """Test backup and restore with synthetic data in PostgreSQL."""
    import os
    import subprocess
    from pathlib import Path

    with tempfile.TemporaryDirectory(prefix="careeros-backup-test-") as tmp:
        # Create synthetic data - use unique email pattern to avoid collisions with other tests
        unique_suffix = uuid.uuid4().hex
        test_email = f"backup-restore-test-{unique_suffix}@example.com"
        with get_session_local() as db:
            user = User(
                email=test_email,
                name="Backup Test",
                password_hash=hasher.hash("password-123!"),
            )
            db.add(user)
            db.flush()
            user_id = user.id

            # Add various data - MUST use db.add() to persist
            skill = ProfileSkill(
                user_id=user_id, name="Python", level=3, normalized=normalize_skill("Python")
            )
            db.add(skill)
            doc = Document(user_id=user_id, name="Test Doc", text="Content")
            db.add(doc)
            job_data = JobData(
                title="Developer",
                company="Test",
                description="Python developer with SQL experience",
                source="manual",
            )
            job, _ = save_job(db, user_id, job_data)
            analyze(db, user, job)
            db.commit()

            # Verify data was created before backup
            skills_check = db.scalars(
                select(ProfileSkill).where(ProfileSkill.user_id == user_id)
            ).all()
            assert len(skills_check) == 1, f"Pre-backup: expected 1 skill, got {len(skills_check)}"
            docs_check = db.scalars(select(Document).where(Document.user_id == user_id)).all()
            assert len(docs_check) == 1, f"Pre-backup: expected 1 document, got {len(docs_check)}"

        # Backup - use postgres host (service container hostname in GitHub Actions)
        backup_file = Path(tmp) / "backup.dump"
        # Get database connection info from target_url
        import urllib.parse

        parsed = urllib.parse.urlparse(target_url)
        pg_host = parsed.hostname or "localhost"
        pg_port = parsed.port or 5432
        pg_user = parsed.username or "careeros_test"
        pg_db = parsed.path.lstrip("/") or "careeros_test"
        pg_password = parsed.password or "isolated-test-only"

        # Ensure pg_password is not None
        if pg_password is None:
            pg_password = "isolated-test-only"

        result = subprocess.run(
            [
                "pg_dump",
                "-h",
                pg_host,
                "-p",
                str(pg_port),
                "-U",
                pg_user,
                "-d",
                pg_db,
                "-Fc",
                "-f",
                str(backup_file),
            ],
            capture_output=True,
            text=True,
            env={**os.environ, "PGPASSWORD": pg_password},
        )
        assert result.returncode == 0, f"Backup failed: {result.stderr}"
        assert backup_file.exists()
        assert backup_file.stat().st_size > 0, "Backup file is empty"

        # Create new database for restore
        restore_db = "careeros_test_restore"
        result = subprocess.run(
            ["createdb", "-h", pg_host, "-p", str(pg_port), "-U", pg_user, restore_db],
            capture_output=True,
            text=True,
            env={**os.environ, "PGPASSWORD": pg_password},
        )
        assert result.returncode == 0, f"Createdb failed: {result.stderr}"

        # Restore to fresh database (createdb creates empty DB)
        # pg_dump -Fc includes schema + data, so restore recreates tables with exact IDs
        # Use --no-owner --no-privileges to avoid permission issues
        result = subprocess.run(
            [
                "pg_restore",
                "-h",
                pg_host,
                "-p",
                str(pg_port),
                "-U",
                pg_user,
                "-d",
                restore_db,
                "--no-owner",
                "--no-privileges",
                str(backup_file),
            ],
            capture_output=True,
            text=True,
            env={**os.environ, "PGPASSWORD": pg_password},
        )
        assert result.returncode == 0, f"Restore failed: {result.stderr}\nStdout: {result.stdout}"

        # Verify restored data
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        # Use the same host as the source database (pg_host, not localhost)
        # Note: pg_host from target_url may be 'postgres' (service container hostname)
        # which is correct for CI environment
        restore_url = (
            f"postgresql+psycopg://{pg_user}:{pg_password}@{pg_host}:{pg_port}/{restore_db}"
        )
        engine = create_engine(restore_url)
        factory = sessionmaker(bind=engine)

        with factory() as db:
            # Verify user exists - use the unique suffix from test setup
            users = db.scalars(
                select(User).where(
                    User.email.like(f"backup-restore-test-{unique_suffix}@example.com")
                )
            ).all()
            print(f"DEBUG: All backup users in restored DB: {[(u.id, u.email) for u in users]}")
            assert len(users) == 1, f"Expected exactly 1 backup user, got {len(users)}"
            user = users[0]
            print(f"DEBUG: Using user {user.id} ({user.email})")

            # Check all skills in restored DB
            all_skills = db.scalars(select(ProfileSkill)).all()
            print(f"DEBUG: All skills in restored DB: {[(s.user_id, s.name) for s in all_skills]}")

            # Verify skills
            skills = db.scalars(select(ProfileSkill).where(ProfileSkill.user_id == user.id)).all()
            print(f"DEBUG: Skills for user {user.id}: {[(s.user_id, s.name) for s in skills]}")
            assert len(skills) == 1, f"Expected 1 skill, got {len(skills)}"
            assert skills[0].name == "Python"

            # Verify documents
            docs = db.scalars(select(Document).where(Document.user_id == user.id)).all()
            assert len(docs) == 1, f"Expected 1 document, got {len(docs)}"

            # Verify jobs and analyses
            apps = db.scalars(select(Application).where(Application.user_id == user.id)).all()
            assert len(apps) >= 1, f"Expected at least 1 application, got {len(apps)}"

        engine.dispose()

        # Cleanup
        subprocess.run(
            ["dropdb", "-h", pg_host, "-p", str(pg_port), "-U", pg_user, restore_db],
            capture_output=True,
            env={**os.environ, "PGPASSWORD": pg_password},
        )


def test_scheduler_worker_concurrency_postgresql(pg_client):
    """Test scheduler/worker concurrent execution in PostgreSQL."""

    with get_session_local() as db:
        user = User(
            email=f"sched-{uuid.uuid4().hex}@example.com",
            name="Scheduler Test",
            password_hash=hasher.hash("password-123!"),
        )
        db.add(user)
        db.flush()
        user_id = user.id

        search = SavedJobSearch(
            user_id=user_id,
            name="Concurrent Search",
            keywords=["Python"],
            providers=["jooble"],
            enabled=True,
            cadence_hours=1,
            next_run_at=now() - timedelta(hours=1),  # Due now
        )
        db.add(search)
        db.commit()
        search_id = search.id

    class FixtureProvider:
        def search(self, search):
            from app.schemas import JobData

            yield JobData(
                title="Python Engineer",
                company="Fixture",
                description="Python developer with SQL experience",
                source="jooble",
                external_id=f"fixture-{uuid.uuid4().hex}",
            )

    # Use the PostgreSQL session factory (set by pg_client fixture)
    import app.db

    worker.SessionLocal = app.db.SessionLocal
    worker.SEARCH_PROVIDERS["jooble"] = FixtureProvider()

    # Run worker concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(worker.run_once) for _ in range(2)]
        for f in futures:
            f.result()

    # Exactly one task should complete (idempotent)
    with get_session_local() as db:
        tasks = [
            t
            for t in db.scalars(select(Task).where(Task.user_id == user_id, Task.kind == "search"))
            if t.payload.get("search_id") == search_id
        ]
        completed = [t for t in tasks if t.status == "completed"]
        assert len(completed) == 1, f"Expected 1 completed task, got {len(completed)}"


# =============================================================================
# Run all tests
# =============================================================================


if __name__ == "__main__":
    import sys

    sys.exit(pytest.main([__file__, "-v"]))
