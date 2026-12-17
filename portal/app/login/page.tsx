import { redirect } from "next/navigation";
import { LoginForm } from "@/components/LoginForm";
import { Card } from "@/components/ui/Card";
import { safeRedirectPath } from "@/lib/safeUrl";

export const dynamic = "force-dynamic";

const ALLOWED_REASONS = new Set(["expired", "signed_out"]);

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ redirect_to?: string; reason?: string }>;
}) {
  const params = await searchParams;
  const redirectTo = safeRedirectPath(params.redirect_to, "http://localhost") ?? "/";

  if (process.env.SSO_ENABLED === "true") {
    const target = redirectTo === "/" ? "/api/auth/login" : `/api/auth/login?redirect_to=${encodeURIComponent(redirectTo)}`;
    redirect(target);
  }

  if (process.env.COMPLIANCE_PROFILE) {
    return (
      <div className="max-w-md mx-auto mt-12">
        <Card className="p-6">
          <h1 className="text-lg font-semibold mb-2">SSO required</h1>
          <p className="text-sm text-red-700 dark:text-red-400">
            Local sign-in is disabled under a compliance profile. Configure SSO_ENABLED=true.
          </p>
        </Card>
      </div>
    );
  }

  const reason = params.reason && ALLOWED_REASONS.has(params.reason) ? params.reason : null;
  return (
    <div className="max-w-md mx-auto mt-12">
      <LoginForm redirectTo={redirectTo} reason={reason} />
    </div>
  );
}
