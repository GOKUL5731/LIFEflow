"use client";

import { useEffect, useState } from "react";
import QuickCaptureWidget from "@/components/QuickCaptureWidget";
import { loadVault } from "@/lib/driveVault";

export default function HomePage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = localStorage.getItem("lifeflow_drive_access_token");
    if (!token) return;
    loadVault(token)
      .then((vault) => setData({ tasks_pending: 0, reminders: vault.reminders.length, assets: vault.assets.length, active_warranties: vault.warranties.filter((item: any) => item.status === "ACTIVE").length }))
      .catch((err) => setError((err as Error).message));
  }, []);

  const handleCaptureComplete = () => {
    window.location.reload();
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      <div className="max-w-2xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-3xl font-semibold text-slate-800">LIFEflow</h1>
          <p className="mt-2 text-slate-600">What do you need?</p>
        </div>

        {/* Main Input Area */}
        <div className="bg-white rounded-2xl shadow-lg p-6 mb-8">
          <QuickCaptureWidget 
            onCaptureComplete={handleCaptureComplete}
            placeholder="Type something..."
            showScanButton={true}
          />
        </div>

        {error ? <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-700">{error}</div> : null}
        
        {data ? (
          <>
            {/* Needs Attention Section */}
            <div className="mb-8">
              <h2 className="text-lg font-semibold text-slate-800 mb-4">NEEDS ATTENTION</h2>
              {data.tasks_pending > 0 ? (
                <div className="bg-white rounded-xl p-4 shadow hover:shadow-md transition-shadow mb-3">
                  <div className="font-medium text-slate-800">You have {data.tasks_pending} pending task{data.tasks_pending === 1 ? "" : "s"}</div>
                </div>
              ) : null}
              
              {data.tasks_pending === 0 && (
                <div className="bg-white rounded-xl p-4 shadow">
                  <div className="text-slate-600 text-center">You're all caught up!</div>
                </div>
              )}
            </div>

            {/* Upcoming Section */}
            <div>
              <h2 className="text-lg font-semibold text-slate-800 mb-4">UPCOMING</h2>
              <div className="space-y-3">
                {data.reminders > 0 && (
                  <div className="bg-white rounded-xl p-4 shadow">
                    <div className="font-medium text-slate-800">{data.reminders} upcoming reminder{data.reminders === 1 ? "" : "s"}</div>
                  </div>
                )}
                {data.assets > 0 && (
                  <div className="bg-white rounded-xl p-4 shadow">
                    <div className="font-medium text-slate-800">{data.assets} asset{data.assets === 1 ? "" : "s"}</div>
                  </div>
                )}
                {data.active_warranties > 0 && (
                  <div className="bg-white rounded-xl p-4 shadow">
                    <div className="font-medium text-slate-800">{data.active_warranties} active warrant{data.active_warranties === 1 ? "y" : "ies"}</div>
                  </div>
                )}
                {data.reminders === 0 && data.assets === 0 && data.active_warranties === 0 && (
                  <div className="bg-white rounded-xl p-4 shadow">
                    <div className="text-slate-600 text-center">No upcoming items</div>
                  </div>
                )}
              </div>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
