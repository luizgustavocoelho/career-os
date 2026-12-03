"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, CheckCircle, Mail } from "lucide-react";
import { post } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

interface VerifyEmailFormProps {
  initialToken: string;
}

export default function VerifyEmailForm({ initialToken }: VerifyEmailFormProps) {
  const router = useRouter();
  const token = initialToken;

  const [step, setStep] = useState<"loading" | "success" | "error" | "already">("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    async function verify() {
      try {
        const result = await post<{ ok: boolean; already_verified?: boolean; email_verified?: boolean }>(
          "/auth/verification/confirm",
          { token }
        );
        if (result.already_verified) {
          setStep("already");
        } else if (result.email_verified) {
          setStep("success");
        } else {
          setStep("error");
          setError("Não foi possível verificar o e-mail. Tente novamente.");
        }
      } catch (e) {
        setStep("error");
        setError((e as Error).message);
      }
    }

    verify();
  }, [token, router]);

  if (step === "loading") {
    return (
      <div className="auth-page">
        <div className="auth-form-wrap">
          <div className="auth-form" style={{ textAlign: "center" }}>
            <Loader2 className="spin" size={32} style={{ margin: "0 auto 1rem" }} />
            <p>Verificando seu e-mail…</p>
          </div>
        </div>
      </div>
    );
  }

  if (step === "error") {
    return (
      <div className="auth-page">
        <div className="auth-form-wrap">
          <div className="auth-form">
            <span className="eyebrow">VERIFICAÇÃO DE E-MAIL</span>
            <h2>Não foi possível verificar</h2>
            <ErrorBox message={error} />
            <p>O link pode ter expirado (válido por 24 horas) ou já foi usado.</p>
            <button className="text-button full" onClick={() => router.push("/login")}>
              Solicitar novo e-mail de verificação
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (step === "already") {
    return (
      <div className="auth-page">
        <div className="auth-form-wrap">
          <div className="auth-form" style={{ textAlign: "center" }}>
            <span className="eyebrow">VERIFICAÇÃO DE E-MAIL</span>
            <CheckCircle size={48} className="text-success" style={{ marginBottom: "1rem" }} />
            <h2>E-mail já verificado</h2>
            <p>Este e-mail já foi verificado anteriormente.</p>
            <button className="primary button full" onClick={() => router.push("/login")}>
              Ir para o login
            </button>
          </div>
        </div>
      </div>
    );
  }

  // step === "success"
  return (
    <div className="auth-page">
      <div className="auth-story">
        <div className="brand light">
          <span className="brand-mark">
            <Mail />
          </span>
          career<span>os</span>
        </div>
        <div className="auth-pitch">
          <span className="eyebrow">VERIFICAÇÃO DE E-MAIL</span>
          <h1>E-mail verificado com sucesso</h1>
          <p>Sua conta está pronta para uso. Você será redirecionado para o login.</p>
        </div>
        <small>Segurança e transparência no seu workspace.</small>
      </div>
      <div className="auth-form-wrap">
        <div className="auth-form" style={{ textAlign: "center" }}>
          <CheckCircle size={48} className="text-success" style={{ marginBottom: "1rem" }} />
          <h2>Verificação concluída</h2>
          <p>Seu e-mail foi confirmado. Redirecionando para o login…</p>
          <script
            dangerouslySetInnerHTML={{
              __html: `setTimeout(() => { window.location.href = "/login"; }, 3000);`,
            }}
          />
          <button className="primary button full" onClick={() => router.push("/login")}>
            Ir para o login agora
          </button>
        </div>
      </div>
    </div>
  );
}