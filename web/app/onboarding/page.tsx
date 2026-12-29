"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Button from "@/components/ui/button";

interface IntegrationStatus {
  google_account: {
    connected: boolean;
    email: string;
    name: string | null;
    picture: string | null;
  };
  google_drive: {
    configured: boolean;
    connected: boolean;
    status: string;
  };
  gmail: {
    configured: boolean;
    connected: boolean;
    status: string;
  };
  photos: {
    configured: boolean;
    connected: boolean;
    status: string;
  };
}

export default function OnboardingPage() {
  const router = useRouter();
  const [status, setStatus] = useState<IntegrationStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const checkAuth = async () => {
      const urlParams = new URLSearchParams(window.location.search);
      const accessToken = urlParams.get("access_token");
      
      if (accessToken) {
        localStorage.setItem("token", accessToken);
        window.history.replaceState({}, "", "/onboarding");
      }

      const token = localStorage.getItem("token");
      if (!token) {
        router.push("/login");
        return;
      }

      await fetchStatus();
    };

    checkAuth();
  }, [router]);

  const fetchStatus = async () => {
    const token = localStorage.getItem("token");
    try {
      const response = await fetch("http://localhost:8000/api/integrations/status", {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (response.ok) {
        const data = await response.json();
        setStatus(data);
      }
    } catch (err) {
      console.error("Failed to fetch status", err);
    } finally {
      setLoading(false);
    }
  };

  const handleConnect = async (service: string) => {
    try {
      const response = await fetch(`http://localhost:8000/api/integrations/google/auth?service=${service}`, {
        method: "POST",
      });
      const data = await response.json();
      if (data.authorization_url) {
        window.location.href = data.authorization_url;
      }
    } catch (err) {
      console.error("Failed to initiate connection", err);
    }
  };

  const handleSkip = () => {
    router.push("/");
  };

  if (loading) return <div className="p-8">Loading...</div>;

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 flex items-center justify-center">
      <div className="max-w-2xl w-full mx-4">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-semibold text-slate-800">Connect your services</h1>
          <p className="mt-2 text-slate-600">
            Choose which Google services to connect. You can skip and connect later in Settings.
          </p>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                Google Account
                {status?.google_account.connected && (
                  <span className="text-green-600 text-sm">✓ Connected</span>
                )}
              </CardTitle>
              <CardDescription>
                {status?.google_account.connected
                  ? `Signed in as ${status.google_account.email}`
                  : "Not connected"}
              </CardDescription>
            </CardHeader>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                Google Drive
                {status?.google_drive.connected && (
                  <span className="text-green-600 text-sm">✓ Connected</span>
                )}
              </CardTitle>
              <CardDescription>
                Primary document storage with encrypted backups
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground mb-4">
                LIFEflow creates a dedicated folder in your Drive for all your documents.
                Uses narrow scope for LIFEflow-managed files only.
              </p>
              {status?.google_drive.connected ? (
                <Button variant="outline" disabled>Connected</Button>
              ) : (
                <Button onClick={() => handleConnect("drive")} disabled={!status?.google_drive.configured}>
                  Connect Drive
                </Button>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                Gmail
                {status?.gmail.connected && (
                  <span className="text-green-600 text-sm">✓ Connected</span>
                )}
              </CardTitle>
              <CardDescription>
                Automatic deadline detection from emails
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground mb-4">
                LIFEflow reads your emails to detect deadlines, tasks, and actionable items.
                Read-only access - does not send or modify emails.
              </p>
              {status?.gmail.connected ? (
                <Button variant="outline" disabled>Connected</Button>
              ) : (
                <Button onClick={() => handleConnect("gmail")} disabled={!status?.gmail.configured}>
                  Connect Gmail
                </Button>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                Google Photos
                {status?.photos.connected && (
                  <span className="text-green-600 text-sm">✓ Connected</span>
                )}
              </CardTitle>
              <CardDescription>
                Import and analyze document photos
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground mb-4">
                Import photos of receipts, certificates, and bills for OCR and classification.
                Read-only access - does not modify your Photos library.
              </p>
              {status?.photos.connected ? (
                <Button variant="outline" disabled>Connected</Button>
              ) : (
                <Button onClick={() => handleConnect("photos")} disabled={!status?.photos.configured}>
                  Connect Photos
                </Button>
              )}
            </CardContent>
          </Card>

          <div className="flex gap-4 pt-4">
            <Button onClick={handleSkip} variant="outline" className="flex-1">
              Skip for now
            </Button>
            <Button onClick={() => router.push("/")} className="flex-1">
              Continue to LIFEflow
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
