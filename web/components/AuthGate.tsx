"use client";

import { useEffect, useState } from "react";
import { onAuthStateChanged, User } from "firebase/auth";
import { getFirebaseAuth, signInWithGoogleDrive } from "@/lib/firebase";
import { loadVault, saveVault, scanDriveFiles } from "@/lib/driveVault";

type AuthStep = "idle" | "signin" | "scan" | "save";

function AuthScreen({ onGoogle, error, step }: { onGoogle: () => Promise<void>; error: string; step: AuthStep }) {
  const busy = step !== "idle";
  const status =
    step === "signin" ? "Opening Google sign-in..." :
    step === "scan" ? "Scanning your Google Drive..." :
    step === "save" ? "Saving LIFEflow Vault.json..." :
    "";

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f5f8f7] px-4">
      <section className="w-full max-w-[440px] rounded-lg border border-[#dbe6e1] bg-white p-7 shadow-sm">
        <div className="mb-7">
          <p className="text-sm font-medium text-trust">LIFEflow AI</p>
          <h1 className="mt-2 text-3xl font-semibold text-slate-900">Sign in or register</h1>
          <p className="mt-3 text-sm leading-6 text-slate-600">
            Use your Google account to create the app session, approve Drive access, and build your LIFEflow vault.
          </p>
        </div>

        <button
          type="button"
          onClick={onGoogle}
          disabled={busy}
          className="flex w-full items-center justify-center gap-3 rounded-md bg-trust px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#23676b] disabled:cursor-wait disabled:opacity-70"
        >
          {busy ? status : "Continue with Google"}
        </button>

        <div className="mt-5 rounded-md border border-[#dbe6e1] bg-[#f9fbfa] p-4 text-xs leading-5 text-slate-600">
          LIFEflow asks Google for Drive permission so it can create <span className="font-medium">LIFEflow Vault.json</span>, upload scanned documents, and index your authorized Drive files.
        </div>

        {error ? <p className="mt-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p> : null}
      </section>
    </main>
  );
}

export default function AuthGate({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [step, setStep] = useState<AuthStep>("idle");
  const [error, setError] = useState("");
  const [driveConnected, setDriveConnected] = useState(false);

  useEffect(() => {
    let active = true;
    let revision = 0;
    let unsubscribe: (() => void) | undefined;
    async function restore(nextUser: User | null) {
      const current = ++revision;
      setUser(nextUser);
      setDriveConnected(false);
      setLoading(false);
      const token = window.localStorage.getItem("lifeflow_drive_access_token");
      if (!nextUser || !token || localStorage.getItem("lifeflow_drive_uid") !== nextUser.uid) {
        return;
      }
      try {
        await loadVault(token);
        if (active && current === revision && localStorage.getItem("lifeflow_drive_access_token") === token) setDriveConnected(true);
      } catch {
        if (!active || current !== revision || localStorage.getItem("lifeflow_drive_access_token") !== token) return;
        window.localStorage.removeItem("lifeflow_drive_access_token");
        window.localStorage.removeItem("lifeflow_drive_uid");
        window.localStorage.removeItem("lifeflow_vault_file_id");
        setDriveConnected(false);
        setError("Your Google Drive connection expired. Please sign in again.");
      }
    }
    getFirebaseAuth().then(auth => {
      if (active) unsubscribe = onAuthStateChanged(auth, restore);
    }).catch(err => {
      if (active) {
        setError(err.message);
        setLoading(false);
      }
    });
    return () => { active = false; unsubscribe?.(); };
  }, []);

  async function connectGoogleDrive() {
    setError("");
    setStep("signin");
    try {
      const result = await signInWithGoogleDrive();

      setStep("scan");
      const vault = await loadVault(result.accessToken);
      const known = new Set(vault.documents.map((item: any) => item.driveFileId).filter(Boolean));
      const files = await scanDriveFiles(result.accessToken);
      const now = new Date().toISOString();

      for (const file of files) {
        if (!file.id || known.has(file.id)) continue;
        vault.documents.push({
          id: crypto.randomUUID(),
          title: file.name,
          fileName: file.name,
          type: file.mimeType,
          mimeType: file.mimeType,
          size: file.size ? Number(file.size) : undefined,
          driveFileId: file.id,
          googleDriveFileId: file.id,
          modifiedTime: file.modifiedTime,
          webViewLink: file.webViewLink,
          createdAt: now,
          indexedAt: now,
          source: "drive-scan",
          processingStatus: "metadata_indexed",
          confidence: 1,
        });
        known.add(file.id);
      }

      setStep("save");
      await saveVault(result.accessToken, vault);
      localStorage.setItem("lifeflow_drive_uid", result.user.uid);
      localStorage.setItem("lifeflow_drive_access_token", result.accessToken);
      setDriveConnected(true);
      setUser(result.user);
    } catch (err) {
      setError((err as Error).message || "Google sign-in or Drive scan was not completed.");
    } finally {
      setStep("idle");
    }
  }

  if (loading) {
    return <main className="flex min-h-screen items-center justify-center bg-[#f5f8f7] text-sm text-slate-600">Loading LIFEflow...</main>;
  }

  if (!user || !driveConnected || step !== "idle") {
    return <AuthScreen onGoogle={connectGoogleDrive} error={error} step={step} />;
  }

  return <>{children}</>;
}
