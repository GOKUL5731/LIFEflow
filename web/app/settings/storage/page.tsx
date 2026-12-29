"use client";

import { useState, useEffect } from "react";
import Button from "@/components/ui/button";
import Switch from "@/components/ui/switch";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/ui/card";

export default function StorageSettingsPage() {
  const [settings, setSettings] = useState({
    mode: "LOCAL_ONLY",
    google_drive_connected: false,
    encrypt_cloud_backups: true,
    selective_sync: {
      "Certificates": true,
      "Receipts": true,
      "Bills": true,
      "Warranty": true,
      "Education": true,
      "Financial documents": false,
      "Identity documents": false,
      "Medical documents": false,
      "Personal documents": false
    }
  });

  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // In a real app this would fetch from /api/storage/settings
    // For now we simulate the load
    setTimeout(() => {
      setLoading(false);
    }, 500);
  }, []);

  const handleConnect = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/storage/google/connect");
      const data = await res.json();
      if (data.url) {
        window.location.href = data.url;
      }
    } catch (err) {
      console.error("Failed to initiate connection", err);
    }
  };

  const handleDisconnect = async () => {
    if (confirm("Disconnect Google Drive? Your local LIFEflow documents will remain safe.\n\nWhat should happen to existing cloud copies?\n- Click OK to delete LIFEflow-managed cloud copies\n- Click Cancel to leave them in Google Drive")) {
       await fetch("http://localhost:8000/api/storage/google/disconnect?delete_cloud_copies=true", { method: "POST" });
    } else {
       await fetch("http://localhost:8000/api/storage/google/disconnect?delete_cloud_copies=false", { method: "POST" });
    }
    setSettings({...settings, google_drive_connected: false, mode: "LOCAL_ONLY"});
  };

  const handleModeChange = async (mode: string) => {
    setSettings({...settings, mode});
    await fetch("http://localhost:8000/api/storage/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode })
    });
  };

  const toggleSync = async (category: string) => {
    const updated = {
      ...settings,
      selective_sync: {
        ...settings.selective_sync,
        [category]: !settings.selective_sync[category as keyof typeof settings.selective_sync]
      }
    };
    setSettings(updated);
    await fetch("http://localhost:8000/api/storage/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ selective_sync: updated.selective_sync })
    });
  };

  if (loading) return <div className="p-8">Loading storage settings...</div>;

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Storage & Privacy</h1>
        <p className="text-muted-foreground mt-2">
          Manage how your documents are stored and synced.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Google Drive</CardTitle>
            <CardDescription>
              {settings.google_drive_connected 
                ? "✓ Connected to Google Drive" 
                : "Status: Not connected"}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground mb-4">
              Connect to Google Drive to enable encrypted cloud backups. LIFEflow uses a dedicated folder and does not access your other files.
            </p>
            {settings.google_drive_connected ? (
              <Button variant="destructive" onClick={handleDisconnect}>Disconnect Google Drive</Button>
            ) : (
              <Button onClick={handleConnect}>Connect Google Drive</Button>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Storage Mode</CardTitle>
            <CardDescription>How LIFEflow stores your documents</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center space-x-2">
              <input type="radio" id="local" checked={settings.mode === "LOCAL_ONLY"} onChange={() => handleModeChange("LOCAL_ONLY")} />
              <label htmlFor="local" className="text-sm font-medium leading-none">Local Only</label>
            </div>
            <p className="text-xs text-muted-foreground ml-5">Documents stay on this device.</p>

            <div className="flex items-center space-x-2">
              <input type="radio" id="backup" checked={settings.mode === "GOOGLE_DRIVE_BACKUP"} onChange={() => handleModeChange("GOOGLE_DRIVE_BACKUP")} disabled={!settings.google_drive_connected} />
              <label htmlFor="backup" className="text-sm font-medium leading-none">Encrypted Backup</label>
            </div>
            <p className="text-xs text-muted-foreground ml-5">LIFEflow encrypts the backup before uploading it to Google Drive.</p>

            <div className="flex items-center space-x-2">
              <input type="radio" id="storage" checked={settings.mode === "GOOGLE_DRIVE_STORAGE"} onChange={() => handleModeChange("GOOGLE_DRIVE_STORAGE")} disabled={!settings.google_drive_connected} />
              <label htmlFor="storage" className="text-sm font-medium leading-none">Google Drive Storage</label>
            </div>
            <p className="text-xs text-muted-foreground ml-5">Documents are stored directly in Google Drive as the primary location.</p>
          </CardContent>
        </Card>
      </div>

      {settings.mode !== "LOCAL_ONLY" && (
        <Card>
          <CardHeader>
            <CardTitle>Selective Sync</CardTitle>
            <CardDescription>Choose which document categories to sync to the cloud.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {Object.entries(settings.selective_sync).map(([category, enabled]) => (
                <div key={category} className="flex items-center justify-between">
                  <span className="text-sm">{category}</span>
                  <Switch 
                    checked={enabled} 
                    onCheckedChange={() => toggleSync(category)}
                  />
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Data Export</CardTitle>
          <CardDescription>Download a copy of your LIFEflow data.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={() => window.open("http://localhost:8000/api/storage/export")}>
            Export My Data
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
