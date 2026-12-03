import json
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.main import app
from app.models import ApplicationEvent, FollowUp, Task, now
from tests.conftest import account


def save_job(client, vacancy):
    response = client.post("/api/jobs", json=vacancy)
    assert response.status_code == 201, response.text
    return client.get("/api/jobs/" + response.json()["id"]).json()


def test_auth_csrf_and_logout(client, user):
    assert client.get("/api/auth/me").json()["email"] == user["email"]
    assert client.get("/api/jobs").status_code == 200
    token = client.headers.pop("X-CSRF-Token")
    assert client.post("/api/profile/skills", json={"name": "SQL"}).status_code == 403
    client.headers["X-CSRF-Token"] = token
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/jobs").status_code == 401
    assert (
        client.post(
            "/api/auth/login", json={"email": user["email"], "password": "testing-password-123!"}
        ).status_code
        == 200
    )


def test_first_account_limit_sqlite(client, monkeypatch):
    monkeypatch.setattr(settings(), "registration_limit", 1)
    assert client.get("/api/auth/config").json()["registration_open"]
    account(client)
    assert not client.get("/api/auth/config").json()["registration_open"]
    result = client.post(
        "/api/auth/register",
        json={
            "name": "Outra conta",
            "email": "second@example.com",
            "password": "testing-password-456!",
        },
    )
    assert result.status_code == 403


def test_registration_limit_two_accounts_and_isolation(client, monkeypatch, vacancy):
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 2)

    account(client, "primeira-conta@example.com")
    job = save_job(client, vacancy)

    assert client.get("/api/auth/config").json()["registration_open"] is True

    with TestClient(app) as other:
        account(other, "segunda-conta@example.com")

        assert other.get("/api/auth/me").json()["email"] == ("segunda-conta@example.com")

        assert other.get("/api/jobs").json()["total"] == 0
        assert other.get(f"/api/jobs/{job['id']}").status_code == 404

    assert client.get(f"/api/jobs/{job['id']}").status_code == 200
    assert client.get("/api/auth/config").json()["registration_open"] is False

    third = client.post(
        "/api/auth/register",
        json={
            "name": "Terceira conta",
            "email": "terceira-conta@example.com",
            "password": "testing-password-789!",
        },
    )
    assert third.status_code == 403


def test_tenant_isolation_every_domain(client, user, vacancy):
    job = save_job(client, vacancy)
    skill = client.post("/api/profile/skills", json={"name": "SQL"}).json()
    doc = client.post(
        "/api/documents", json={"name": "Privado", "text": "Meus dados privados"}
    ).json()
    with TestClient(app) as other:
        account(other, "other@example.com")
        assert other.get("/api/jobs").json()["total"] == 0
        assert other.get("/api/search?q=Empresa").json()["jobs"] == []
        assert other.get(f"/api/jobs/{job['id']}").status_code == 404
        assert other.get(f"/api/analyses/{job['analysis']['id']}").status_code == 404
        assert other.get(f"/api/documents/{doc['id']}/download").status_code == 404
        assert other.delete(f"/api/profile/skills/{skill['id']}").status_code == 404
        assert (
            other.post(
                f"/api/applications/{job['application']['id']}/notes", json={"body": "test"}
            ).status_code
            == 404
        )


def test_profile_versioning_and_recalculation(client, user, vacancy):
    job = save_job(client, vacancy)
    p = client.get("/api/profile").json()
    p["data"]["desired_roles"] = ["Engenheiro de Dados"]
    update = {"data": p["data"], "version": p["version"]}
    assert client.put("/api/profile", json=update).status_code == 200
    assert client.put("/api/profile", json=update).status_code == 409
    assert client.get(f"/api/jobs/{job['id']}").json()["analysis_stale"]
    assert client.post(f"/api/jobs/{job['id']}/analyze").status_code == 200
    assert not client.get(f"/api/jobs/{job['id']}").json()["analysis_stale"]


def test_pipeline_followups_history_and_conflict(client, user, vacancy, database):
    job = save_job(client, vacancy)
    application = job["application"]
    endpoint = f"/api/applications/{application['id']}/status"
    body = {"status": "applied", "version": 1}
    assert client.patch(endpoint, json=body).status_code == 200
    assert client.patch(endpoint, json=body).status_code == 409
    detail = client.get(f"/api/jobs/{job['id']}").json()
    assert detail["application"]["status"] == "applied"
    assert len([e for e in detail["events"] if e["kind"] == "status_changed"]) == 1
    assert detail["followups"][0]["status"] == "pending"
    with database() as db:
        follow = db.scalar(select(FollowUp))
        assert now() + timedelta(days=6) < follow.due_at < now() + timedelta(days=8)
        follow.due_at = now() - timedelta(days=1)
        db.commit()
    assert len(client.get("/api/dashboard").json()["followups"]) == 1
    assert len(client.get("/api/notifications").json()) == 1
    assert len(client.get("/api/notifications").json()) == 1
    assert (
        client.patch(
            endpoint,
            json={"status": "rejected", "version": 2, "rejection_reason": "Vaga encerrada"},
        ).status_code
        == 200
    )
    assert not client.get("/api/dashboard").json()["followups"]
    assert client.get("/api/analytics").json()["rejection_reasons"] == {"Vaga encerrada": 1}
    with database() as db:
        assert (
            len(
                db.scalars(
                    select(ApplicationEvent).where(ApplicationEvent.kind == "status_changed")
                ).all()
            )
            == 2
        )


def test_dedup_filters_and_pagination(client, user, vacancy):
    job = save_job(client, vacancy)
    again = client.post("/api/jobs", json=vacancy).json()
    assert not again["created"] and again["id"] == job["id"]
    save_job(
        client,
        {**vacancy, "title": "Analista de Dados", "url": "https://example.org/role?utm_source=a"},
    )
    again = client.post(
        "/api/jobs",
        json={**vacancy, "title": "Outro título", "url": "https://example.org/role?utm_source=b"},
    ).json()
    assert not again["created"]
    result = client.get("/api/jobs?per_page=1").json()
    assert result["total"] == 2 and len(result["items"]) == 1
    assert client.get("/api/jobs?q=Analista").json()["total"] == 1
    assert client.get("/api/jobs?skill=Python%203").json()["total"] == 2
    assert client.get("/api/jobs?work_model=onsite").json()["total"] == 0


def test_gaps_evidence_and_real_percentages(client, user, vacancy):
    p = client.get("/api/profile").json()
    p["data"].update(
        desired_roles=["Engenheiro de Dados"], seniority="junior", work_models=["remote"]
    )
    assert (
        client.put("/api/profile", json={"data": p["data"], "version": p["version"]}).status_code
        == 200
    )
    for name in ("Python", "SQL"):
        skill = client.post("/api/profile/skills", json={"name": name, "level": 3}).json()
        client.post(
            f"/api/profile/skills/{skill['id']}/evidence",
            json={
                "kind": "project",
                "title": "Pipeline real",
                "description": "Implementei um pipeline para analisar dados públicos.",
            },
        )
    job = save_job(client, vacancy)
    assert job["analysis"]["result"]["score"] > 60
    result = client.get("/api/gaps").json()
    assert result["sample_size"] == 1
    aws = next(s for s in result["skills"] if s["skill"] == "aws")
    assert aws["percentage"] == 100 and aws["count"] == 1 and aws["category"] == "missing"


def test_document_upload_and_real_workflow(client, user, vacancy, pdf_fixture):
    upload = client.post(
        "/api/documents/upload", files={"file": ("resume.pdf", pdf_fixture, "application/pdf")}
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    assert "Test Candidate" in doc["text"] and doc["extracted"]["skills"]
    assert client.get(f"/api/documents/{doc['id']}/download").content.startswith(b"%PDF-")
    assert (
        client.post(
            "/api/documents/upload", files={"file": ("evil.pdf", b"not a pdf", "application/pdf")}
        ).status_code
        == 422
    )
    job = save_job(client, vacancy)
    root = "/api/applications/" + job["application"]["id"]
    assert client.post(root + "/resume/" + doc["id"]).status_code == 200
    message = client.post(root + "/messages", json={"kind": "first_contact"}).json()
    assert vacancy["company"] in message["body"]
    assert (
        client.put(
            f"/api/messages/{message['id']}", json={"body": "Mensagem revisada com fatos reais."}
        ).status_code
        == 200
    )
    assert client.post(f"/api/messages/{message['id']}/sent").status_code == 200
    assert (
        client.put(f"/api/messages/{message['id']}", json={"body": "Alteração tardia"}).status_code
        == 409
    )
    interview = client.post(
        root + "/interviews",
        json={
            "title": "Entrevista técnica",
            "kind": "technical",
            "scheduled_at": (now() + timedelta(days=1)).isoformat() + "Z",
        },
    ).json()
    preparation = client.post(f"/api/interviews/{interview['id']}/prepare").json()
    assert vacancy["title"] in preparation["preparation"]["body"]
    assert "STAR" in preparation["preparation"]["body"]
    assert client.get("/api/analytics").json()["interview_count"] == 1


def test_origin_and_ai_unavailable_are_explicit(client, user):
    assert (
        client.post(
            "/api/profile/skills",
            headers={"Origin": "https://evil.example"},
            json={"name": "Python"},
        ).status_code
        == 403
    )
    # Grant consent for career_coach to test AI unavailable (503) not consent (403)
    client.post("/api/ai/consent", json={"kind": "career_coach", "granted": True})
    assert client.post("/api/coach", json={"body": "Qual meu próximo passo?"}).status_code == 503
    assert client.get("/api/coach/conversations").json() == []
    assert client.get("/api/ai/status").json()["configured"] is False


def test_url_import_blocks_arbitrary_fetches(client, user):
    for url in (
        "http://127.0.0.1/admin",
        "https://169.254.169.254/metadata",
        "https://evil.example/jobs",
        "https://github.com/x/y",
    ):
        assert client.post("/api/jobs/from-url", json={"url": url}).status_code == 422


def test_worker_recalculates_persisted_tasks(client, user, vacancy, database, monkeypatch):
    from app import worker

    monkeypatch.setattr(worker, "SessionLocal", database)
    job = save_job(client, vacancy)
    client.post("/api/profile/skills", json={"name": "Python"})
    assert worker.run_once()
    assert client.get(f"/api/jobs/{job['id']}").json()["score"] is not None
    with database() as db:
        assert db.scalar(select(Task)).status == "completed"


def test_ai_schema_cache_and_untrusted_citations(client, user, monkeypatch):
    from app.ai.provider import Advice, Citation, OpenAIProvider

    monkeypatch.setattr(settings(), "openai_api_key", "test-only-key")
    p = client.get("/api/profile").json()
    p["data"]["ai_consent"] = True
    client.put("/api/profile", json={"data": p["data"], "version": p["version"]})
    calls = []

    def fake(self, instruction, context, schema):
        calls.append(context)
        return Advice(
            body="Revise os objetivos do seu perfil.",
            citations=[Citation(source_id="profile", quote="Candidato de teste")],
            missing_information=[],
        ), 100

    monkeypatch.setattr(OpenAIProvider, "structured", fake)
    for _ in range(2):
        r = client.post("/api/coach", json={"body": "O que devo revisar?"})
        assert r.status_code == 200, r.text
    assert len(calls) == 1
    assert client.get("/api/ai/status").json()["usage"]["tokens"] == 100

    def invalid(self, instruction, context, schema):
        return Advice(
            body="Inventado",
            citations=[Citation(source_id="profile", quote="Fui CEO por 20 anos")],
            missing_information=[],
        ), 20

    monkeypatch.setattr(OpenAIProvider, "structured", invalid)
    assert client.post("/api/coach", json={"body": "Conte minha história."}).status_code == 502


def test_other_user_cannot_modify_or_delete_document(client, user):
    created = client.post(
        "/api/documents",
        json={
            "name": "Curriculo privado",
            "text": "Conteudo reservado da conta principal.",
        },
    )
    assert created.status_code == 201, created.text

    document_id = created.json()["id"]

    with TestClient(app) as other:
        account(other, "isolamento-documentos@example.com")

        assert other.get(f"/api/documents/{document_id}").status_code == 404

        assert other.delete(f"/api/documents/{document_id}").status_code == 404

        assert other.post(f"/api/documents/{document_id}/extract").status_code == 404

    # O documento precisa continuar acessivel ao dono.
    assert client.get(f"/api/documents/{document_id}").status_code == 200


def test_other_user_cannot_change_interview(client, user, vacancy):
    job = save_job(client, vacancy)

    created = client.post(
        f"/api/applications/{job['application']['id']}/interviews",
        json={
            "title": "Entrevista privada",
            "kind": "technical",
            "scheduled_at": (now() + timedelta(days=1)).isoformat() + "Z",
        },
    )
    assert created.status_code == 201, created.text

    endpoint = f"/api/interviews/{created.json()['id']}"

    with TestClient(app) as other:
        account(other, "isolation-interview@example.com")

        assert other.put(endpoint, json={"notes": "Tentativa indevida"}).status_code == 404

        assert other.post(endpoint + "/prepare").status_code == 404

    assert client.post(endpoint + "/prepare").status_code == 200


def test_password_minimum_nine_characters(client, monkeypatch):
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    def register(password):
        return client.post(
            "/api/auth/register",
            json={
                "name": "Usuario de teste",
                "email": "senha-nove@example.com",
                "password": password,
            },
        )

    assert register("Abc123!x").status_code == 422
    assert register("Abc123!xy").status_code == 201


def test_password_reset_flow(client, monkeypatch, database):
    """Testa fluxo completo de recuperação de senha."""
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    # Cria usuário
    email = "reset-test@example.com"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Reset", "email": email, "password": "senha-antiga-123!"},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]

    # Limpa log anterior para evitar tokens de execuções passadas

    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"reset_{email.replace('@', '_at_')}.log"
    if log_file.exists():
        log_file.unlink()

    # Solicita recuperação - não enumera e-mail
    r = client.post("/api/auth/password/reset-request", json={"email": "nao-existe@example.com"})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    # Solicita recuperação para e-mail real
    r = client.post("/api/auth/password/reset-request", json={"email": email})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    # Verifica se o e-mail foi logado (desenvolvimento)
    log_files = list(log_dir.glob(f"reset_{email.replace('@', '_at_')}.log"))
    assert len(log_files) == 1
    log_content = log_files[0].read_text(encoding="utf-8")
    assert "Recuperação de senha" in log_content
    assert "token=" in log_content

    # Extrai o token do log (agora só tem o token desta execução)
    import re

    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    assert token_match
    token = token_match.group(1)

    # Confirma recuperação com token válido
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": token, "password": "nova-senha-456!"},
    )
    assert r.status_code == 200
    assert "csrf_token" in r.json()

    # Verifica que a nova senha funciona
    r = client.post(
        "/api/auth/login",
        json={"email": email, "password": "nova-senha-456!"},
    )
    assert r.status_code == 200

    # Verifica que a senha antiga não funciona mais
    r = client.post(
        "/api/auth/login",
        json={"email": email, "password": "senha-antiga-123!"},
    )
    assert r.status_code == 401

    # Verifica que token usado não funciona mais
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": token, "password": "outra-senha-789!"},
    )
    assert r.status_code == 400


def test_password_reset_token_expiry(client, monkeypatch, database):
    """Testa expiração de token de recuperação."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.models import PasswordResetToken, User
    from app.security import now

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "expiry-test@example.com"
    client.post(
        "/api/auth/register",
        json={"name": "Usuario Expiry", "email": email, "password": "senha-123!"},
    )

    # Cria token expirado diretamente no banco
    with database() as db:
        from app.security import digest

        user = db.scalar(select(User).where(User.email == email))
        expired_token = PasswordResetToken(
            user_id=user.id,
            token_hash=digest("expired-token"),
            expires_at=now() - timedelta(hours=2),
        )
        db.add(expired_token)
        db.commit()

    # Tenta usar token expirado
    r = client.post(
        "/api/auth/password/reset-confirm",
        json={"token": "expired-token", "password": "nova-senha-456!"},
    )
    assert r.status_code == 400
    assert "expirado" in r.json()["detail"].lower()


def test_password_reset_rate_limits(client, monkeypatch):
    """Testa rate limits nos endpoints de recuperação."""
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "ratelimit@example.com"
    client.post(
        "/api/auth/register",
        json={"name": "Usuario RL", "email": email, "password": "senha-123!"},
    )

    # Limite por e-mail: 3 requisições (é mais restritivo que o limite por IP de 5)
    for i in range(3):
        r = client.post("/api/auth/password/reset-request", json={"email": email})
        assert r.status_code == 200

    r = client.post("/api/auth/password/reset-request", json={"email": email})
    assert r.status_code == 429

    # Limite por IP: 5 requisições (testa com e-mail diferente para não atingir limite de e-mail)
    # Nota: o TestClient compartilha o mesmo IP, então o primeiro cliente já fez 4 requisições
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as other:
        # O limite por IP é 5; o primeiro cliente fez 4, então só 1 mais deve passar
        r = other.post("/api/auth/password/reset-request", json={"email": "outro0@example.com"})
        assert r.status_code == 200
        # A 6ª requisição do mesmo IP deve falhar
        r = other.post("/api/auth/password/reset-request", json={"email": "outro1@example.com"})
        assert r.status_code == 429


def test_email_verification_flow(client, monkeypatch, database):
    """Testa fluxo completo de verificação de e-mail."""
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    # Cria usuário
    email = "verify-test@example.com"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Verify", "email": email, "password": "senha-123!"},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]

    # Verifica status inicial (não verificado)
    r = client.get("/api/auth/verification/status")
    assert r.status_code == 200
    assert r.json()["email_verified"] is False

    # Limpa log anterior para evitar tokens de execuções passadas

    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"verify_{email.replace('@', '_at_')}.log"
    if log_file.exists():
        log_file.unlink()

    # Solicita verificação - não enumera e-mail
    r = client.post("/api/auth/verification/send", json={"email": "nao-existe@example.com"})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    # Solicita verificação para e-mail real
    r = client.post("/api/auth/verification/send", json={"email": email})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    # Extrai o token do log
    log_file = log_dir / f"verify_{email.replace('@', '_at_')}.log"
    assert log_file.exists()
    log_content = log_file.read_text(encoding="utf-8")
    assert "Verifique seu e-mail" in log_content
    assert "token=" in log_content

    import re

    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    assert token_match
    token = token_match.group(1)

    # Confirma verificação com token válido
    r = client.post(
        "/api/auth/verification/confirm",
        json={"token": token},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["email_verified"] is True

    # Verifica status final (verificado)
    r = client.get("/api/auth/verification/status")
    assert r.status_code == 200
    assert r.json()["email_verified"] is True

    # Verifica que token usado não funciona mais
    r = client.post(
        "/api/auth/verification/confirm",
        json={"token": token},
    )
    assert r.status_code == 400


def test_email_verification_token_expiry(client, monkeypatch, database):
    """Testa expiração de token de verificação."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.models import EmailVerificationToken, User
    from app.security import now

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "verify-expiry@example.com"
    client.post(
        "/api/auth/register",
        json={"name": "Usuario Expiry", "email": email, "password": "senha-123!"},
    )

    # Cria token expirado diretamente no banco
    with database() as db:
        from app.security import digest

        user = db.scalar(select(User).where(User.email == email))
        expired_token = EmailVerificationToken(
            user_id=user.id,
            token_hash=digest("expired-token"),
            expires_at=now() - timedelta(hours=2),
        )
        db.add(expired_token)
        db.commit()

    # Tenta usar token expirado
    r = client.post(
        "/api/auth/verification/confirm",
        json={"token": "expired-token"},
    )
    assert r.status_code == 400
    assert "expirado" in r.json()["detail"].lower()


def test_email_verification_already_verified(client, monkeypatch):
    """Testa que não reenvia verificação se já verificado."""
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "verify-already@example.com"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Already", "email": email, "password": "senha-123!"},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]

    # Limpa log anterior

    log_dir = settings().data_dir / "email_logs"
    log_file = log_dir / f"verify_{email.replace('@', '_at_')}.log"
    if log_file.exists():
        log_file.unlink()

    # Primeiro solicita verificação
    r = client.post("/api/auth/verification/send", json={"email": email})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    # Extrai token e confirma
    log_file = log_dir / f"verify_{email.replace('@', '_at_')}.log"
    log_content = log_file.read_text(encoding="utf-8")

    import re

    token_match = re.search(r"token=([a-zA-Z0-9_-]+)", log_content)
    token = token_match.group(1)

    r = client.post("/api/auth/verification/confirm", json={"token": token})
    assert r.status_code == 200
    assert r.json()["email_verified"] is True

    # Tenta solicitar novamente - deve retornar already_verified
    r = client.post("/api/auth/verification/send", json={"email": email})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["already_verified"] is True


def test_email_verification_rate_limits(client, monkeypatch):
    """Testa rate limits nos endpoints de verificação."""
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "verify-ratelimit@example.com"
    client.post(
        "/api/auth/register",
        json={"name": "Usuario RL", "email": email, "password": "senha-123!"},
    )

    # Limite por e-mail: 3 requisições
    for i in range(3):
        r = client.post("/api/auth/verification/send", json={"email": email})
        assert r.status_code == 200

    r = client.post("/api/auth/verification/send", json={"email": email})
    assert r.status_code == 429

    # Limite por IP: 5 requisições (testa com e-mail diferente para não atingir limite de e-mail)
    # Nota: o primeiro cliente já fez 4 requisições (3 sucesso + 1 rate limited), então só 1 mais deve passar
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as other:
        # O limite por IP é 5; o primeiro cliente fez 4, então só 1 mais deve passar
        r = other.post("/api/auth/verification/send", json={"email": "verify-outro0@example.com"})
        assert r.status_code == 200
        # A 6ª requisição do mesmo IP deve falhar
        r = other.post("/api/auth/verification/send", json={"email": "verify-outro1@example.com"})
        assert r.status_code == 429


def test_account_deletion_flow(client, monkeypatch, database):
    """Testa fluxo completo de exclusão de conta (LGPD Art. 18)."""
    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    # Cria usuário
    email = "delete-test@example.com"
    password = "senha-para-deletar-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Delete", "email": email, "password": password},
    )
    assert r.status_code == 201
    csrf_token = r.json()["csrf_token"]
    client.headers["X-CSRF-Token"] = csrf_token
    user_id = r.json()["id"]

    # Cria alguns dados do usuário
    client.post("/api/profile/skills", json={"name": "Python", "level": 3})
    client.post("/api/profile/skills", json={"name": "SQL", "level": 2})
    client.post(
        "/api/documents", json={"name": "Meu CV", "text": "Conteúdo privado do usuário"}
    ).json()

    # Headers para requests com body (inclui CSRF token)
    delete_headers = {"Content-Type": "application/json", "X-CSRF-Token": csrf_token}

    # Tenta excluir com senha incorreta
    r = client.request(
        "DELETE",
        "/api/auth/account",
        content=json.dumps({"password": "senha-errada-456!"}),
        headers=delete_headers,
    )
    assert r.status_code == 401
    assert "incorreta" in r.json()["detail"].lower()

    # Verifica que o usuário ainda existe e dados estão intactos
    r = client.get("/api/profile")
    assert r.status_code == 200
    assert len(r.json()["data"]["desired_roles"]) == 0  # não alteramos desired_roles
    skills = r.json()["skills"]
    assert len(skills) == 2

    # Exclui a conta com senha correta
    r = client.request(
        "DELETE",
        "/api/auth/account",
        content=json.dumps({"password": password}),
        headers=delete_headers,
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert "excluída" in r.json()["message"].lower()

    # Verifica que a sessão foi revogada (cookie removido)
    assert "careeros_session" not in client.cookies

    # Tenta acessar endpoint autenticado - deve falhar com 401
    r = client.get("/api/auth/me")
    assert r.status_code == 401

    # Tenta fazer login com a conta excluída - deve falhar
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 401

    # Verifica no banco que o usuário e dados foram removidos em cascata
    with database() as db:
        from app.models import Document, ProfileSkill, User

        assert db.scalar(select(User).where(User.id == user_id)) is None
        assert db.scalars(select(ProfileSkill).where(ProfileSkill.user_id == user_id)).all() == []
        assert db.scalars(select(Document).where(Document.user_id == user_id)).all() == []


def test_account_deletion_isolation(client, monkeypatch, vacancy):
    """Testa que usuário não pode excluir conta de outro usuário."""
    from app.main import app

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    # Cria primeiro usuário com dados
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario 1", "email": "user1@example.com", "password": "senha-123!"},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    user1_id = r.json()["id"]

    # Cria vaga e aplicação do usuário 1
    job = client.post("/api/jobs", json=vacancy).json()
    job_id = job["id"]

    # Cria segundo usuário
    with TestClient(app) as other:
        r = other.post(
            "/api/auth/register",
            json={"name": "Usuario 2", "email": "user2@example.com", "password": "senha-456!"},
        )
        other.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        other_csrf = r.json()["csrf_token"]
        other_delete_headers = {"Content-Type": "application/json", "X-CSRF-Token": other_csrf}

        # Tenta excluir conta do usuário 1 (não autenticado como user1)
        # Isso não deveria ser possível pois o endpoint usa current_user
        # O usuário 2 só pode excluir a própria conta
        r = other.request(
            "DELETE",
            "/api/auth/account",
            content=json.dumps({"password": "senha-456!"}),
            headers=other_delete_headers,
        )
        assert r.status_code == 200
        assert r.json()["ok"] is True

        # Verifica que usuário 2 foi excluído
        r = other.get("/api/auth/me")
        assert r.status_code == 401

        # Verifica que usuário 1 NÃO foi afetado
        r = client.get("/api/auth/me")
        assert r.status_code == 200
        assert r.json()["id"] == user1_id
        assert client.get(f"/api/jobs/{job_id}").status_code == 200


# =============================================================================
# NC-009: Targeted Integration Tests for Audit Non-Conformities
# =============================================================================


def test_mfa_login_challenge_flow(client, monkeypatch, database):
    """Testa fluxo completo de login com MFA challenge (NC-001)."""
    import pyotp

    from app.models import TOTPSecret, User
    from app.security import now

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    # Cria usuário
    email = "mfa-login-test@example.com"
    password = "senha-mfa-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario MFA", "email": email, "password": password},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    user_id = r.json()["id"]

    # Configura TOTP
    secret = pyotp.random_base32()
    with database() as db:
        user = db.scalar(select(User).where(User.id == user_id))
        user.mfa_enabled = True
        user.mfa_totp_enabled = True
        # Salva secret criptografado (usa o serviço MFA)
        from app.services.mfa import encrypt_secret

        encrypted_secret = encrypt_secret(secret)
        totp = TOTPSecret(user_id=user_id, secret=encrypted_secret, confirmed_at=now())
        db.add(totp)
        db.commit()

    # 1. Login inicial deve retornar MFALoginChallenge
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    data = r.json()
    # O endpoint retorna MFALoginChallenge schema, não um dict com "type"
    assert "user_id" in data
    assert "mfa_totp_enabled" in data
    assert "mfa_webauthn_enabled" in data
    assert "backup_codes_remaining" in data
    assert "challenge_token" in data
    assert data["mfa_totp_enabled"] is True
    challenge_token = data["challenge_token"]

    # 2. Login MFA com código TOTP válido
    valid_code = pyotp.TOTP(secret).now()
    r = client.post(
        "/api/auth/login/mfa",
        json={"challenge_token": challenge_token, "method": "totp", "code": valid_code},
    )
    assert r.status_code == 200
    assert "csrf_token" in r.json()
    assert "careeros_session" in client.cookies

    # Verifica que está autenticado
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["email"] == email


def test_mfa_login_challenge_expiry(client, monkeypatch, database):
    """Testa expiração do challenge MFA (NC-001)."""
    from datetime import timedelta

    import pyotp

    from app.models import TOTPSecret, User
    from app.security import now

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "mfa-expiry-test@example.com"
    password = "senha-mfa-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario MFA Expiry", "email": email, "password": password},
    )
    user_id = r.json()["id"]

    secret = pyotp.random_base32()
    with database() as db:
        user = db.scalar(select(User).where(User.id == user_id))
        user.mfa_enabled = True
        user.mfa_totp_enabled = True
        from app.services.mfa import encrypt_secret

        encrypted_secret = encrypt_secret(secret)
        totp = TOTPSecret(user_id=user_id, secret=encrypted_secret, confirmed_at=now())
        db.add(totp)
        db.commit()

    # Login inicial
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    challenge_token = r.json()["challenge_token"]

    # Manipula o challenge para expirar (simula tempo passando)
    from app.api.auth import _mfa_login_challenges

    # challenge é uma tupla (user_id, expires_at) - não podemos modificar diretamente
    # Então testamos criando um challenge expirado manualmente
    _mfa_login_challenges[challenge_token] = (user_id, now() - timedelta(minutes=1))

    # Tenta usar challenge expirado
    valid_code = pyotp.TOTP(secret).now()
    r = client.post(
        "/api/auth/login/mfa",
        json={"challenge_token": challenge_token, "method": "totp", "code": valid_code},
    )
    assert r.status_code == 400
    assert "expirado" in r.json()["detail"].lower()


def test_ai_consent_revocation_precedence(client, monkeypatch, database):
    """Testa que revogação de consentimento granular tem precedência sobre flag global (NC-004)."""
    from app.models import AIConsent
    from app.schemas import AIConsentKind

    monkeypatch.setattr(settings(), "openai_api_key", "test-key")
    monkeypatch.setattr(settings(), "ai_daily_limit", 100)

    email = "consent-test@example.com"
    password = "senha-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Consent", "email": email, "password": password},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    user_id = r.json()["id"]

    # 1. Habilita consentimento global
    p = client.get("/api/profile").json()
    p["data"]["ai_consent"] = True
    r = client.put("/api/profile", json={"data": p["data"], "version": p["version"]})
    assert r.status_code == 200

    # 2. Cria registro de consentimento granular REVOGADO para career_coach
    with database() as db:
        consent = AIConsent(user_id=user_id, kind=AIConsentKind.CAREER_COACH, granted=False)
        db.add(consent)
        db.commit()

    # 3. Tenta usar career_coach - deve falhar por consentimento revogado
    from app.ai.provider import Advice, Citation, OpenAIProvider

    def fake_structured(self, instruction, context, schema):
        return (
            Advice(
                body="Teste",
                citations=[Citation(source_id="profile", quote="Usuario Consent")],
                missing_information=[],
            ),
            50,
        )

    monkeypatch.setattr(OpenAIProvider, "structured", fake_structured)

    r = client.post("/api/coach", json={"body": "Qual meu próximo passo?"})
    assert r.status_code == 403
    assert "consentimento" in r.json()["detail"].lower()


def test_ai_consent_revocation_immediate(client, monkeypatch, database):
    """Testa que revogação é imediata (NC-004)."""
    from app.models import AIConsent
    from app.schemas import AIConsentKind
    from app.security import now

    monkeypatch.setattr(settings(), "openai_api_key", "test-key")
    monkeypatch.setattr(settings(), "ai_daily_limit", 100)

    email = "consent-immediate@example.com"
    password = "senha-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Consent Immediate", "email": email, "password": password},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    user_id = r.json()["id"]

    # Habilita consentimento global
    p = client.get("/api/profile").json()
    p["data"]["ai_consent"] = True
    client.put("/api/profile", json={"data": p["data"], "version": p["version"]})

    # Cria consentimento granular CONCEDIDO
    with database() as db:
        consent = AIConsent(user_id=user_id, kind=AIConsentKind.CAREER_COACH, granted=True)
        db.add(consent)
        db.commit()

    # Primeiro deve funcionar
    from app.ai.provider import Advice, Citation, OpenAIProvider

    def fake_structured(self, instruction, context, schema):
        # O contexto inclui "profile" como source com o nome do usuário
        return (
            Advice(
                body="Teste",
                citations=[Citation(source_id="profile", quote="Usuario Consent Immediate")],
                missing_information=[],
            ),
            50,
        )

    monkeypatch.setattr(OpenAIProvider, "structured", fake_structured)

    r = client.post("/api/coach", json={"body": "Teste 1"})
    assert r.status_code == 200

    # Revoga consentimento
    with database() as db:
        consent = db.scalar(
            select(AIConsent).where(
                AIConsent.user_id == user_id, AIConsent.kind == AIConsentKind.CAREER_COACH
            )
        )
        consent.granted = False
        consent.revoked_at = now()
        db.commit()

    # Segundo deve falhar imediatamente
    r = client.post("/api/coach", json={"body": "Teste 2"})
    assert r.status_code == 403
    assert "consentimento" in r.json()["detail"].lower()


def test_totp_secret_encryption_at_rest(client, database):
    """Testa que segredos TOTP são criptografados em repouso (NC-003)."""
    from app.models import User
    from app.services.mfa import create_totp_secret, decrypt_secret

    email = "encryption-test@example.com"
    password = "senha-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Encryption", "email": email, "password": password},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    user_id = r.json()["id"]

    # Cria segredo TOTP diretamente via service (bypassa API para testar criptografia)
    with database() as db:
        user = db.scalar(select(User).where(User.id == user_id))
        totp_secret = create_totp_secret(db, user)
        db.commit()
        secret = decrypt_secret(totp_secret.secret)
        assert secret is not None
        assert totp_secret.secret != secret  # Deve estar criptografado no banco

        # Deve conseguir descriptografar
        decrypted = decrypt_secret(totp_secret.secret)
        assert decrypted == secret


def test_ai_gateway_quota_admin_only(client, monkeypatch, database):
    """Testa que atualização de quota requer admin (NC-006)."""
    from app.main import app
    from app.models import User

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    # Cria usuário regular
    email = "quota-user@example.com"
    password = "senha-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Quota", "email": email, "password": password},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]

    # Tenta atualizar quota como usuário regular - deve falhar com 403
    r = client.put(
        "/api/ai/gateway/quotas/career_coach/daily",
        json={"max_calls": 50, "max_tokens": 200000},
    )
    assert r.status_code == 403

    # Cria usuário admin SEPARADO e faz login como admin
    with TestClient(app) as admin_client:
        r = admin_client.post(
            "/api/auth/register",
            json={
                "name": "Admin User",
                "email": "admin@example.com",
                "password": "admin-pass-123!",
            },
        )
        assert r.status_code == 201
        admin_client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        admin_id = r.json()["id"]

        # Define como admin no banco
        with database() as db:
            user = db.scalar(select(User).where(User.id == admin_id))
            user.is_admin = True
            db.commit()

        # Faz login novamente para pegar a flag de admin na sessão
        r = admin_client.post(
            "/api/auth/login", json={"email": "admin@example.com", "password": "admin-pass-123!"}
        )
        assert r.status_code == 200
        admin_client.headers["X-CSRF-Token"] = r.json()["csrf_token"]

        # Como admin, deve conseguir acessar o endpoint (pode falhar com 404 se quota não existe, mas não 403)
        r = admin_client.put(
            "/api/ai/gateway/quotas/career_coach/daily",
            json={"max_calls": 50, "max_tokens": 200000},
        )
        assert r.status_code != 403  # Não deve ser 403 (acesso negado)


def test_document_handling_isolation(client, user, vacancy):
    """Testa isolamento de documentos entre usuários (NC-009)."""
    from app.main import app

    # Cria documento do usuário 1 (documento de texto)
    doc = client.post(
        "/api/documents", json={"name": "CV Privado", "text": "Conteúdo sensível do usuário 1"}
    ).json()
    doc_id = doc["id"]

    # Verifica acesso do dono
    r = client.get(f"/api/documents/{doc_id}")
    assert r.status_code == 200
    assert "Conteúdo sensível" in r.json()["text"]

    r = client.get(f"/api/documents/{doc_id}/download")
    assert r.status_code == 200
    # Para documentos de texto, download retorna o texto codificado
    assert b"Conte" in r.content  # "Conte" from "Conteúdo"

    # Tenta acesso como outro usuário
    with TestClient(app) as other:
        account(other, "other-docs@example.com")

        # Não deve conseguir acessar
        assert other.get(f"/api/documents/{doc_id}").status_code == 404
        assert other.get(f"/api/documents/{doc_id}/download").status_code == 404
        assert other.delete(f"/api/documents/{doc_id}").status_code == 404
        assert other.post(f"/api/documents/{doc_id}/extract").status_code == 404

        # Não deve ver na listagem
        assert len(other.get("/api/documents").json()) == 0

    # Verifica que o dono ainda acessa
    assert client.get(f"/api/documents/{doc_id}").status_code == 200


def test_document_upload_and_extraction_workflow(client, user, pdf_fixture, database):
    """Testa fluxo completo de upload e extração de documento (NC-009)."""
    user_id = user["id"]

    # Check initial profile state
    with database() as db:
        from app.models import Profile

        profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
        print(
            f"Initial profile ai_consent: {profile.data.get('ai_consent') if profile else 'NO PROFILE'}"
        )

    # Testa sem consentimento IA - deve falhar com 403
    upload = client.post(
        "/api/documents/upload", files={"file": ("resume.pdf", pdf_fixture, "application/pdf")}
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    doc_id = doc["id"]

    # Verifica extração local (sem IA)
    assert "Test Candidate" in doc["text"]
    assert doc["extracted"]["skills"]
    assert len(doc["extracted"]["skills"]) > 0

    # Download deve retornar PDF válido
    download = client.get(f"/api/documents/{doc_id}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF-")

    # Check profile state before extract
    with database() as db:
        from app.models import AIConsent, Profile

        profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
        print(
            f"Profile ai_consent before extract: {profile.data.get('ai_consent') if profile else 'NO PROFILE'}"
        )
        consents = db.scalars(select(AIConsent).where(AIConsent.user_id == user_id)).all()
        print(f"Explicit consents before extract: {[(c.kind, c.granted) for c in consents]}")

    # Set dummy API key to test consent flow (not API key availability)
    from app.config import settings as settings_func

    cfg = settings_func()
    original_key = cfg.openai_api_key
    cfg.openai_api_key = "dummy-key-for-testing"

    try:
        # Re-extraction sem consentimento IA - deve falhar com 403
        extract = client.post(f"/api/documents/{doc_id}/extract")
        print(f"Extract response: {extract.status_code} - {extract.text}")
        assert extract.status_code == 403, (
            f"Expected 403, got {extract.status_code}: {extract.text}"
        )
        assert "consentimento" in extract.json()["detail"].lower()
    finally:
        cfg.openai_api_key = original_key

    # Agora habilita consentimento IA via API (usa mesma sessão do client) e testa que o erro muda para 503 (IA não configurada)
    profile_resp = client.get("/api/profile")
    profile_data = profile_resp.json()
    profile_data["data"]["ai_consent"] = True
    client.put(
        "/api/profile", json={"data": profile_data["data"], "version": profile_data["version"]}
    )

    # Re-extraction com consentimento mas sem IA configurada - deve falhar com 503
    extract = client.post(f"/api/documents/{doc_id}/extract")
    assert extract.status_code == 503
    assert "não configurada" in extract.json()["detail"].lower()


def test_ai_consent_status_endpoint(client, monkeypatch, database):
    """Testa endpoint de status de consentimento IA (NC-004/008)."""
    from app.models import AIConsent
    from app.schemas import AIConsentKind

    monkeypatch.setattr(settings(), "registration_enabled", True)
    monkeypatch.setattr(settings(), "registration_limit", 0)

    email = "consent-status@example.com"
    password = "senha-123!"
    r = client.post(
        "/api/auth/register",
        json={"name": "Usuario Consent Status", "email": email, "password": password},
    )
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    user_id = r.json()["id"]

    # Consentimento global habilitado
    p = client.get("/api/profile").json()
    p["data"]["ai_consent"] = True
    client.put("/api/profile", json={"data": p["data"], "version": p["version"]})

    # Verifica status inicial (sem registros granulares, o endpoint retorna granted=False para todos)
    # O endpoint get_consent_status retorna apenas o que está no banco
    r = client.get("/api/ai/consent")
    assert r.status_code == 200
    data = r.json()
    assert "consents" in data
    # Sem registros no banco, todos vêm como granted=False (o fallback global é verificado em check_ai_consent)
    for kind, consent in data["consents"].items():
        assert consent["kind"] == kind
        assert consent["granted"] is False
        assert consent["granted_at"] is None
        assert consent["revoked_at"] is None

    # Cria registro granular revogado para um kind
    with database() as db:
        consent = AIConsent(
            user_id=user_id, kind=AIConsentKind.PREPARE_INTERVIEW, granted=False, revoked_at=now()
        )
        db.add(consent)
        db.commit()

    # Verifica status atualizado
    r = client.get("/api/ai/consent")
    assert r.status_code == 200
    data = r.json()

    prepare_interview = data["consents"]["prepare_interview"]
    assert prepare_interview["granted"] is False
    assert prepare_interview["revoked_at"] is not None

    career_coach = data["consents"]["career_coach"]
    assert career_coach["granted"] is False  # sem registro explícito
