import { RegisterForm } from "@/components/auth/auth-forms";

export const instant = false;

export default async function RegisterPage({
  searchParams,
}: {
  searchParams: Promise<{ type?: string | string[] }>;
}) {
  const params = await searchParams;
  const requested = Array.isArray(params.type) ? params.type[0] : params.type;
  const initialType = requested === "business" ? "business" : "individual";
  return <RegisterForm initialType={initialType} />;
}
