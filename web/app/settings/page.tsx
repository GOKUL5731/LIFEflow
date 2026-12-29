"use client";

import React from "react";
import AutomationPermissions from "@/components/AutomationPermissions";
import PrivacySettings from "@/components/PrivacySettings";

export default function SettingsPage() {
  return (
    <div className="max-w-4xl mx-auto p-6">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Settings</h1>

      <div className="space-y-6">
        <PrivacySettings />
        <AutomationPermissions />
      </div>
    </div>
  );
}
