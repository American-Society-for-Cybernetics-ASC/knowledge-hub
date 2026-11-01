"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { register, confirmTOTP, checkEmailVerified } from "@/lib/api/auth";
import InlineError from "@/components/layout/InlineError";
import { getErrorMessage } from "@/lib/errors";

// OWASP password requirements
interface PasswordCheck {
  label: string;
  test: (pw: string) => boolean;
}

const PASSWORD_CHECKS: PasswordCheck[] = [
  { label: "At least 8 characters", test: (pw) => pw.length >= 8 },
  { label: "One uppercase letter (A–Z)", test: (pw) => /[A-Z]/.test(pw) },
  { label: "One lowercase letter (a–z)", test: (pw) => /[a-z]/.test(pw) },
  { label: "One number (0–9)", test: (pw) => /\d/.test(pw) },
  {
    label: "One special character (!@#$%…)",
    test: (pw) => /[!@#$%^&*()_+\-=\[\]{};'\":\\|,.<>\/?`~]/.test(pw),
  },
];

function PasswordStrengthHints({ password }: { password: string }) {
  if (!password) return null;

  return (
    <ul className="mt-2 space-y-1">
      {PASSWORD_CHECKS.map(({ label, test }) => {
        const passed = test(password);
        return (
          <li key={label} className="flex items-center gap-1.5 text-xs">
            <span
              className={
                passed ? "text-green-600" : "text-gray-400"
              }
            >
              {passed ? "✓" : "○"}
            </span>
            <span className={passed ? "text-green-700" : "text-gray-500"}>
              {label}
            </span>
          </li>
        );
      })}
    </ul>
  );
}


export default function RegisterPage() {
  const router = useRouter();
  const [step, setStep] = useState<"register" | "check-email" | "totp-choice" | "totp">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [confirmPassword, setConfirmPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [qrUri, setQrUri] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const allChecksPassed = PASSWORD_CHECKS.every(({ test }) => test(password)) && password === confirmPassword;
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Poll for email verification
  useEffect(() => {
    if (step !== "check-email") return;

    pollRef.current = setInterval(async () => {
      try {
        const result = await checkEmailVerified(email);
        if (result.verified) {
          clearInterval(pollRef.current!);
          setStep("totp-choice");
        }
      } catch {
        // silently ignore poll errors
      }
    }, 3000);

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [step, email]);

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const response = await register({
        email,
        password,
        display_name: displayName,
      });
      setQrUri(response.qr_uri);
      setStep("check-email");
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Registration failed. Please try again."));
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmTOTP(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      await confirmTOTP({ email, code: totpCode });
      router.push("/auth/login");
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Invalid code. Please try again."));
    } finally {
      setLoading(false);
    }
  }

  //step === "register"
  if (step === "register") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="max-w-md w-full bg-white rounded-lg shadow p-8">
          <h1 className="text-2xl font-bold text-center mb-6">
            Create your account
          </h1>

          <InlineError message={error} />

          <form onSubmit={handleRegister} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Display Name
              </label>
              <input
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                required
                className="w-full border border-gray-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="John Doe"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="w-full border border-gray-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="you@example.com"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="w-full border border-gray-300 rounded px-3 py-2 pr-10 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 text-xs"
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>
              <PasswordStrengthHints password={password} />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Confirm Password
              </label>
              <input
                type={showPassword ? "text" : "password"}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                className="w-full border border-gray-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="••••••••"
              />
              {confirmPassword && password !== confirmPassword && (
                <p className="text-xs text-red-500 mt-1">Passwords do not match</p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading || !allChecksPassed}
              className="w-full bg-blue-600 text-white py-2 rounded font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "Creating account..." : "Create account"}
            </button>
          </form>

          <p className="text-center text-sm text-gray-600 mt-4">
            Already have an account?
            <Link
              href="/auth/login"
              className="text-blue-600 hover:underline ml-1"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    );
  }

  if (step === "check-email") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="max-w-md w-full bg-white rounded-lg shadow p-8 text-center">
          <h1 className="text-2xl font-bold mb-2">
            Check your email
          </h1>
          <p className="text-sm text-gray-600 mb-4">
            We sent a verification link to <strong>{email}</strong>. Click the link to verify your email address.
          </p>
          <p className="text-sm text-gray-500">
            This page will automatically continue once your email is verified.
          </p>
          <div className="mt-6 flex justify-center">
            <div className="w-6 h-6 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
          </div>
        </div>
      </div>
    );
  }

  // step === "totp-choice"
  if (step === "totp-choice") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="max-w-md w-full bg-white rounded-lg shadow p-8">
          <h1 className="text-2xl font-bold text-center mb-2">
            Two-Factor Authentication
          </h1>
          <p className="text-sm text-gray-600 text-center mb-6">
            Would you like to enable two-factor authentication? You can always
            enable it later from your profile settings.
          </p>
          <div className="space-y-3">
            <button
              onClick={() => setStep("totp")}
              className="w-full bg-blue-600 text-white py-2 rounded font-medium hover:bg-blue-700"
            >
              Yes, enable 2FA
            </button>
            <button
              onClick={() => router.push("/auth/login")}
              className="w-full bg-gray-200 text-gray-700 py-2 rounded font-medium hover:bg-gray-300"
            >
              No, skip for now
            </button>
          </div>
        </div>
      </div>
    );
  }

  //step === "totp"
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="max-w-md w-full bg-white rounded-lg shadow p-8">
        <h1 className="text-2xl font-bold text-center mb-2">
          Set up Two-Factor Authentication
        </h1>
        <p className="text-sm text-gray-600 text-center mb-6">
          Scan the QR code below with your authenticator app
        </p>

        <InlineError message={error} />

        <div className="flex justify-center mb-6">
          <img
            src={`https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=${encodeURIComponent(qrUri)}`}
            alt="TOTP QR Code"
            width={200}
            height={200}
          />
        </div>

        <form onSubmit={handleConfirmTOTP} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Enter the 6-digit code from your authenticator app
            </label>
            <input
              type="text"
              value={totpCode}
              onChange={(e) => setTotpCode(e.target.value)}
              required
              maxLength={6}
              className="w-full border border-gray-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 text-center text-lg tracking-widest"
              placeholder="000000"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-blue-600 text-white py-2 rounded font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? "Verifying..." : "Confirm"}
          </button>
        </form>
      </div>
    </div>
  );
}
