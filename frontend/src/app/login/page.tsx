"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, Dna, ShieldCheck, Target, Smartphone, Key, RotateCcw } from "lucide-react";
import { api, post } from "@/lib/api";
import { User } from "@/lib/types";
import { useSession } from "@/components/session";
import { ErrorBox, Field } from "@/components/ui";

const loginSchema = z.object({
  name: z.string().max(160),
  email: z.email("Informe um e-mail válido."),
  password: z.string().min(9, "Use pelo menos 9 caracteres.").max(128),
});
type LoginForm = z.infer<typeof loginSchema>;

const mfaTotpSchema = z.object({
  code: z.string().length(6, "Código deve ter 6 dígitos.").regex(/^\d{6}$/, "Apenas números."),
});
type MFATotpForm = z.infer<typeof mfaTotpSchema>;

const mfaBackupSchema = z.object({
  code: z.string().min(1, "Informe o código de backup."),
});
type MFABackupForm = z.infer<typeof mfaBackupSchema>;

type MFAChallenge = {
  mfa_required: boolean;
  user_id: string;
  mfa_totp_enabled: boolean;
  mfa_webauthn_enabled: boolean;
  backup_codes_remaining: number;
  challenge_token: string;
};

export default function Login() {
  const [registering, setRegistering] = useState(false);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const { user, setUser } = useSession();
  const router = useRouter();
  const [destination, setDestination] = useState("/");

  // MFA state
  const [mfaChallenge, setMfaChallenge] = useState<MFAChallenge | null>(null);
  const [mfaMethod, setMfaMethod] = useState<"totp" | "webauthn" | "backup">("totp");
  const [mfaSubmitting, setMfaSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { name: "", email: "", password: "" },
  });

  const {
    register: registerMfaTotp,
    handleSubmit: handleSubmitMfaTotp,
    formState: { errors: mfaTotpErrors, isSubmitting: mfaTotpSubmitting },
  } = useForm<MFATotpForm>({
    resolver: zodResolver(mfaTotpSchema),
    defaultValues: { code: "" },
  });

  const {
    register: registerMfaBackup,
    handleSubmit: handleSubmitMfaBackup,
    formState: { errors: mfaBackupErrors, isSubmitting: mfaBackupSubmitting },
  } = useForm<MFABackupForm>({
    resolver: zodResolver(mfaBackupSchema),
    defaultValues: { code: "" },
  });

  useEffect(() => {
    api<{ registration_open: boolean }>("/auth/config")
      .then((c) => {
        setOpen(c.registration_open);
        setRegistering(c.registration_open);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user) router.replace(destination);
  }, [user, router, destination]);

  async function submit(data: LoginForm) {
    setError("");
    try {
      const response = await post<MFAChallenge | User>(
        registering ? "/auth/register" : "/auth/login",
        data,
      );

      // Check if MFA challenge returned
      if ("mfa_required" in response && response.mfa_required) {
        setMfaChallenge(response);
        return;
      }

      // Normal login success
      setDestination(registering ? "/profile" : "/");
      setUser(response as User);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function submitMfaTotp(data: MFATotpForm) {
    if (!mfaChallenge) return;
    setError("");
    setMfaSubmitting(true);
    try {
      const u = await post<User>("/auth/login/mfa", {
        challenge_token: mfaChallenge.challenge_token,
        method: "totp",
        code: data.code,
      });
      setMfaChallenge(null);
      setDestination(registering ? "/profile" : "/");
      setUser(u);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setMfaSubmitting(false);
    }
  }

  async function submitMfaBackup(data: MFABackupForm) {
    if (!mfaChallenge) return;
    setError("");
    setMfaSubmitting(true);
    try {
      const u = await post<User>("/auth/login/mfa", {
        challenge_token: mfaChallenge.challenge_token,
        method: "backup",
        code: data.code,
      });
      setMfaChallenge(null);
      setDestination(registering ? "/profile" : "/");
      setUser(u);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setMfaSubmitting(false);
    }
  }

  async function submitMfaWebAuthn() {
    if (!mfaChallenge) return;
    setError("");
    setMfaSubmitting(true);
    try {
      // Use the new WebAuthn login flow (challenge_token-based, not current_user)
      const optionsRes = await post<{ options: string }>("/auth/mfa/login/webauthn/begin", {
        challenge_token: mfaChallenge.challenge_token,
      });
      const options = JSON.parse(optionsRes.options);
      const credential = await navigator.credentials.get({ publicKey: options });
      if (!credential) throw new Error("Autenticação WebAuthn cancelada.");

      // Narrow to PublicKeyCredential which has rawId, response, etc.
      const pkCredential = credential as PublicKeyCredential;
      const assertionResponse = pkCredential.response as AuthenticatorAssertionResponse;

      const credentialData = {
        id: pkCredential.id,
        rawId: Array.from(new Uint8Array(pkCredential.rawId)),
        response: {
          authenticatorData: Array.from(new Uint8Array(assertionResponse.authenticatorData)),
          clientDataJSON: Array.from(new Uint8Array(assertionResponse.clientDataJSON)),
          signature: Array.from(new Uint8Array(assertionResponse.signature)),
          userHandle: assertionResponse.userHandle
            ? Array.from(new Uint8Array(assertionResponse.userHandle))
            : undefined,
        },
        type: pkCredential.type,
      };

      const u = await post<User>("/auth/mfa/login/webauthn/complete", {
        challenge_token: mfaChallenge.challenge_token,
        credential: credentialData,
      });
      setMfaChallenge(null);
      setDestination(registering ? "/profile" : "/");
      setUser(u);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setMfaSubmitting(false);
    }
  }

  function backToLogin() {
    setMfaChallenge(null);
    setError("");
  }

  return (
    <div className="auth-page">
      <div className="auth-story">
        <div className="brand light">
          <span className="brand-mark">
            <Dna />
          </span>
          career<span>os</span>
        </div>
        <div className="auth-pitch">
          <span className="eyebrow">SUA CARREIRA, COM DIREÇÃO</span>
          <h1>
            O próximo passo
            <br />
            merece mais
            <br />
            <em>clareza.</em>
          </h1>
          <p>
            Conecte quem você é às oportunidades que fazem sentido. Organize sua
            busca, encontre evidências e avance com intenção.
          </p>
          <div className="auth-principles">
            <span>
              <Target size={18} />
              Oportunidades com contexto
            </span>
            <span>
              <ShieldCheck size={18} />
              Sua história, sem invenções
            </span>
          </div>
        </div>
        <small>Um workspace pessoal. Um novo capítulo.</small>
      </div>
      <div className="auth-form-wrap">
        {!mfaChallenge ? (
          <form className="auth-form" onSubmit={handleSubmit(submit)}>
            <span className="eyebrow">BEM-VINDO AO SEU WORKSPACE</span>
            <h2>
              {registering
                ? "Comece pela sua história."
                : "Bom ter você de volta."}
            </h2>
            <p>
              {registering
                ? "Crie sua conta para construir seu Career DNA."
                : "Entre para continuar de onde parou."}
            </p>
            <ErrorBox message={error} />
            {registering && (
              <Field label="Seu nome">
                <input autoComplete="name" {...register("name")} required />
              </Field>
            )}
            <Field label="E-mail">
              <input type="email" autoComplete="email" {...register("email")} />
              {errors.email && (
                <small className="text-danger">{errors.email.message}</small>
              )}
            </Field>
            <Field label="Senha" hint="Pelo menos 9 caracteres.">
              <input
                type="password"
                autoComplete={registering ? "new-password" : "current-password"}
                {...register("password")}
              />
              {errors.password && (
                <small className="text-danger">{errors.password.message}</small>
              )}
            </Field>
            <button className="primary button full" disabled={isSubmitting}>
              {isSubmitting
                ? "Aguarde…"
                : registering
                  ? "Criar meu workspace"
                  : "Entrar no workspace"}
              <ArrowRight size={18} />
            </button>
            {open && (
              <button
                type="button"
                className="text-button full"
                onClick={() => setRegistering(!registering)}
              >
                {registering ? "Já tenho conta. Entrar" : "Criar uma conta"}
              </button>
            )}
            <small className="auth-privacy">
              Seus dados ficam nesta instalação. O envio de contexto para IA
              depende da sua autorização no perfil.
            </small>
          </form>
        ) : (
          <div className="auth-form">
            <span className="eyebrow">AUTENTICAÇÃO DE DOIS FATORES</span>
            <h2>Complete o login</h2>
            <p>Sua conta tem autenticação de dois fatores habilitada. Escolha um método para continuar.</p>
            <ErrorBox message={error} />

            <div className="mfa-methods" role="radiogroup" aria-label="Método de autenticação">
              {mfaChallenge.mfa_totp_enabled && (
                <button
                  type="button"
                  role="radio"
                  aria-checked={mfaMethod === "totp"}
                  className={`mfa-method ${mfaMethod === "totp" ? "selected" : ""}`}
                  onClick={() => setMfaMethod("totp")}
                >
                  <Smartphone size={20} />
                  <div>
                    <strong>App autenticador (TOTP)</strong>
                    <small>Código de 6 dígitos do Google Authenticator, Authy, etc.</small>
                  </div>
                </button>
              )}
              {mfaChallenge.mfa_webauthn_enabled && (
                <button
                  type="button"
                  role="radio"
                  aria-checked={mfaMethod === "webauthn"}
                  className={`mfa-method ${mfaMethod === "webauthn" ? "selected" : ""}`}
                  onClick={() => setMfaMethod("webauthn")}
                >
                  <Key size={20} />
                  <div>
                    <strong>Passkey / Chave de segurança</strong>
                    <small>Face ID, Touch ID, Windows Hello ou chave física.</small>
                  </div>
                </button>
              )}
              {mfaChallenge.backup_codes_remaining > 0 && (
                <button
                  type="button"
                  role="radio"
                  aria-checked={mfaMethod === "backup"}
                  className={`mfa-method ${mfaMethod === "backup" ? "selected" : ""}`}
                  onClick={() => setMfaMethod("backup")}
                >
                  <RotateCcw size={20} />
                  <div>
                    <strong>Código de backup</strong>
                    <small>{mfaChallenge.backup_codes_remaining} código(s) restante(s).</small>
                  </div>
                </button>
              )}
            </div>

            {mfaMethod === "totp" && (
              <form onSubmit={handleSubmitMfaTotp(submitMfaTotp)}>
                <Field label="Código TOTP (6 dígitos)">
                  <input
                    type="text"
                    autoComplete="one-time-code"
                    inputMode="numeric"
                    maxLength={6}
                    {...registerMfaTotp("code")}
                    disabled={mfaSubmitting || mfaTotpSubmitting}
                  />
                  {mfaTotpErrors.code && (
                    <small className="text-danger">{mfaTotpErrors.code.message}</small>
                  )}
                </Field>
                <button className="primary button full" disabled={mfaSubmitting || mfaTotpSubmitting}>
                  {mfaSubmitting ? "Verificando…" : "Verificar código"}
                  <ArrowRight size={18} />
                </button>
              </form>
            )}

            {mfaMethod === "backup" && (
              <form onSubmit={handleSubmitMfaBackup(submitMfaBackup)}>
                <Field label="Código de backup">
                  <input
                    type="text"
                    autoComplete="one-time-code"
                    {...registerMfaBackup("code")}
                    disabled={mfaSubmitting || mfaBackupSubmitting}
                  />
                  {mfaBackupErrors.code && (
                    <small className="text-danger">{mfaBackupErrors.code.message}</small>
                  )}
                </Field>
                <button className="primary button full" disabled={mfaSubmitting || mfaBackupSubmitting}>
                  {mfaSubmitting ? "Verificando…" : "Verificar código"}
                  <ArrowRight size={18} />
                </button>
              </form>
            )}

            {mfaMethod === "webauthn" && (
              <div className="mfa-webauthn">
                <p>Toque no sensor biométrico ou insira sua chave de segurança.</p>
                <button
                  className="primary button full"
                  disabled={mfaSubmitting}
                  onClick={submitMfaWebAuthn}
                >
                  {mfaSubmitting ? "Aguardando…" : "Usar passkey"}
                  <ArrowRight size={18} />
                </button>
              </div>
            )}

            <button type="button" className="text-button full" onClick={backToLogin}>
              Voltar ao login
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
