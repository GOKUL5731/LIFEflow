"use client";

import { useEffect, useState } from "react";
import { LifeVault, loadVault } from "@/lib/driveVault";

export function useDriveVault() {
  const [vault, setVault] = useState<LifeVault | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function run() {
      try {
        const token = localStorage.getItem("lifeflow_drive_access_token");
        if (!token) throw new Error("Google Drive is not connected.");
        const data = await loadVault(token);
        if (active) setVault(data);
      } catch (err) {
        if (active) setError((err as Error).message || "Unable to load LIFEflow Vault.json.");
      } finally {
        if (active) setLoading(false);
      }
    }
    run();
    return () => { active = false; };
  }, []);

  return { vault, loading, error };
}
