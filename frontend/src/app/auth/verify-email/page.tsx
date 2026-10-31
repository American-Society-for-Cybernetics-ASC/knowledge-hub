"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { backendFetch } from "@/lib/api/client";

async function verifyEmail(token: string): Promise<void> {
  await backendFetch<void>("/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    const token = searchParams.get("token");

    if (!token) {
      setStatus("error");
      setErrorMessage("No verification token found. Please check your email link.");
      return;
    }

    verifyEmail(token)
      .then(() => {
        setStatus("success");
      })
      .catch((err) => {
        setStatus("error");
        setErrorMessage(err?.message || "Verification failed. The link may have expired.");
      });
  }, [searchParams, router]);

  return (
    <div className="flex min-h-screen items-center justify-center">
      <div className="w-full max-w-md rounded-lg border p-8 shadow-sm text-center">
        {status === "loading" && (
          <>
            <h1 className="text-2xl font-semibold mb-2">Verifying your email...</h1>
            <p className="text-muted-foreground">Please wait.</p>
          </>
        )}
        {status === "success" && (
          <>
            <h1 className="text-2xl font-semibold mb-2">Email verified!</h1>
            <p className="text-muted-foreground">
              Your email has been verified. You can close this tab and return to finish setting up your account.
            </p>
          </>
        )}
        {status === "error" && (
          <>
            <h1 className="text-2xl font-semibold mb-2">Verification failed</h1>
            <p className="text-muted-foreground mb-4">{errorMessage}</p>
            <a href="/auth/login" className="text-primary underline">
              Back to login
            </a>
          </>
        )}
      </div>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense>
      <VerifyEmailContent />
    </Suspense>
  );
}