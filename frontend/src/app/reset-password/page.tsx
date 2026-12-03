import { Metadata } from "next";
import { notFound } from "next/navigation";
import ResetPasswordForm from "./ResetPasswordForm";

export const metadata: Metadata = {
  title: "Recuperação de senha | CareerOS",
  description: "Defina uma nova senha para sua conta CareerOS.",
};

export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const params = await searchParams;
  const token = params.token;

  if (!token) {
    notFound();
  }

  return <ResetPasswordForm initialToken={token} />;
}