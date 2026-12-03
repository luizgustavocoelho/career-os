import { Metadata } from "next";
import { notFound } from "next/navigation";
import VerifyEmailForm from "./VerifyEmailForm";

export const metadata: Metadata = {
  title: "Verificação de e-mail | CareerOS",
  description: "Confirme seu endereço de e-mail para ativar sua conta CareerOS.",
};

export default async function VerifyEmailPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const params = await searchParams;
  const token = params.token;

  if (!token) {
    notFound();
  }

  return <VerifyEmailForm initialToken={token} />;
}