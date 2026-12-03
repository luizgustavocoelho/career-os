"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Lock, Loader2, CheckCircle } from "lucide-react";
import { post } from "@/lib/api";
import { ErrorBox, Field } from "@/components/ui";

const resetSchema = z.object({
  password: z.string().min(9, "Use pelo menos 9 caracteres.").max(128),
  confirmPassword: z.string().min(1, "Confirme a senha."),
}).refine((data) => data.password === data.confirmPassword, {
  message: "As senhas não coincidem.",
  path: ["confirmPassword"],
});
type ResetForm = z.infer<typeof resetSchema>;

interface ResetPasswordFormProps {
  initialToken: string;
}

export default function ResetPasswordForm({ initialToken }: ResetPasswordFormProps) {
  const router = useRouter();
  const token = initialToken;

  const [step, setStep] = useState<"form" | "success" | "error">("form");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetForm>({
    resolver: zodResolver(resetSchema),
    defaultValues: { password: "", confirmPassword: "" },
  });

  async function onSubmit(data: ResetForm) {
    setError("");
    setIsSubmitting(true);
    try {
      await post("/auth/password/reset-confirm", {
        token,
        password: data.password,
      });
      setStep("success");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setIsSubmitting(false);
    }
  }

  if (step === "error") {
    return (
      <div className="auth-page">
        <div className="auth-form-wrap">
          <div className="auth-form">
            <span className="eyebrow">RECUPERAÇÃO DE SENHA</span>
            <h2>Token inválido</h2>
            <ErrorBox message={error} />
            <p>O link de recuperação pode ter expirado ou já foi usado.</p>
            <button className="text-button full" onClick={() => router.push("/login")}>
              Solicitar nova recuperação
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (step === "success") {
    return (
      <div className="auth-page">
        <div className="auth-form-wrap">
          <div className="auth-form" style={{ textAlign: "center" }}>
            <CheckCircle size={48} className="text-success" style={{ marginBottom: "1rem" }} />
            <h2>Senha alterada com sucesso</h2>
            <p>Sua nova senha foi definida. Você será redirecionado para o login.</p>
            <script
              dangerouslySetInnerHTML={{
                __html: `setTimeout(() => { window.location.href = "/login"; }, 3000);`,
              }}
            />
            <button className="text-button full" onClick={() => router.push("/login")}>
              Ir para o login agora
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <div className="auth-story">
        <div className="brand light">
          <span className="brand-mark">
            <Lock />
          </span>
          career<span>os</span>
        </div>
        <div className="auth-pitch">
          <span className="eyebrow">RECUPERAÇÃO DE SENHA</span>
          <h1>Defina sua nova senha</h1>
          <p>Sua senha deve ter pelo menos 9 caracteres. Use uma combinação única e segura.</p>
        </div>
        <small>Seu workspace, sua segurança.</small>
      </div>
      <div className="auth-form-wrap">
        <form className="auth-form" onSubmit={handleSubmit(onSubmit)}>
          <ErrorBox message={error} />
          <Field label="Nova senha" hint="Pelo menos 9 caracteres.">
            <input
              type="password"
              autoComplete="new-password"
              {...register("password")}
              disabled={isSubmitting}
            />
            {errors.password && <small className="text-danger">{errors.password.message}</small>}
          </Field>
          <Field label="Confirmar senha">
            <input
              type="password"
              autoComplete="new-password"
              {...register("confirmPassword")}
              disabled={isSubmitting}
            />
            {errors.confirmPassword && (
              <small className="text-danger">{errors.confirmPassword.message}</small>
            )}
          </Field>
          <button className="primary button full" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 size={18} className="spin" /> : "Definir nova senha"}
          </button>
          <small className="auth-privacy">
            A recuperação de senha invalida todas as sessões anteriores. Se você tem MFA
            habilitado, precisará completá-lo no próximo login.
          </small>
        </form>
      </div>
    </div>
  );
}