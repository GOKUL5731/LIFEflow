"use client";

import React, { useState, useEffect } from "react";

interface PermissionSetting {
  field: string;
  label: string;
  description: string;
  value: string;
}

const PERMISSION_LEVELS = {
  SAFE_AUTOMATION: "Automatic",
  CONFIRM_BEFORE_EXECUTION: "Ask every time",
  NEVER_AUTOMATE: "Never automatic",
};

export default function AutomationPermissions() {
  const [permissions, setPermissions] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const permissionSettings: PermissionSetting[] = [
    {
      field: "document_organization",
      label: "Document organization",
      description: "Automatically organize and rename documents",
      value: "SAFE_AUTOMATION",
    },
    {
      field: "reminder_creation",
      label: "Reminder creation",
      description: "Create reminders automatically",
      value: "SAFE_AUTOMATION",
    },
    {
      field: "pdf_generation",
      label: "PDF generation",
      description: "Generate PDFs automatically",
      value: "SAFE_AUTOMATION",
    },
    {
      field: "draft_messages",
      label: "Draft messages",
      description: "Draft messages automatically",
      value: "SAFE_AUTOMATION",
    },
    {
      field: "send_messages",
      label: "Send messages",
      description: "Send messages to external services",
      value: "CONFIRM_BEFORE_EXECUTION",
    },
    {
      field: "share_documents",
      label: "Share documents",
      description: "Share documents with others",
      value: "CONFIRM_BEFORE_EXECUTION",
    },
    {
      field: "submit_forms",
      label: "Submit forms",
      description: "Submit forms to external services",
      value: "NEVER_AUTOMATE",
    },
    {
      field: "payments",
      label: "Payments",
      description: "Make financial transactions",
      value: "NEVER_AUTOMATE",
    },
  ];

  useEffect(() => {
    fetchPermissions();
  }, []);

  const fetchPermissions = async () => {
    try {
      const response = await fetch("/api/intelligence/permissions", {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
      });
      if (response.ok) {
        const data = await response.json();
        setPermissions(data);
      }
    } catch (error) {
      console.error("Failed to fetch permissions:", error);
    } finally {
      setLoading(false);
    }
  };

  const updatePermission = async (field: string, value: string) => {
    setSaving(true);
    try {
      const response = await fetch(`/api/intelligence/permissions/${field}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
        body: JSON.stringify({ permission_level: value }),
      });

      if (response.ok) {
        setPermissions((prev) => ({ ...prev, [field]: value }));
      }
    } catch (error) {
      console.error("Failed to update permission:", error);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="animate-pulse">
          <div className="h-6 bg-gray-200 rounded w-1/3 mb-4"></div>
          <div className="space-y-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-20 bg-gray-200 rounded"></div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
      <div className="mb-6">
        <h2 className="text-xl font-semibold text-gray-900 mb-2">
          Automation Permissions
        </h2>
        <p className="text-sm text-gray-600">
          Control which actions LIFEflow can perform automatically
        </p>
      </div>

      <div className="space-y-4">
        {permissionSettings.map((setting) => (
          <div
            key={setting.field}
            className="border border-gray-200 rounded-lg p-4 hover:border-gray-300 transition-colors"
          >
            <div className="flex items-start justify-between mb-2">
              <div className="flex-1">
                <h3 className="text-sm font-medium text-gray-900 mb-1">
                  {setting.label}
                </h3>
                <p className="text-xs text-gray-500">{setting.description}</p>
              </div>
            </div>

            <div className="flex gap-2 mt-3">
              {Object.entries(PERMISSION_LEVELS).map(([level, label]) => (
                <button
                  key={level}
                  onClick={() => updatePermission(setting.field, level)}
                  disabled={saving}
                  className={`flex-1 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                    permissions[setting.field] === level
                      ? "bg-blue-600 text-white"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="mt-6 pt-6 border-t border-gray-200">
        <div className="flex items-start gap-3">
          <div className="flex-shrink-0">
            <svg
              className="w-5 h-5 text-yellow-500"
              fill="currentColor"
              viewBox="0 0 20 20"
            >
              <path
                fillRule="evenodd"
                d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z"
                clipRule="evenodd"
              />
            </svg>
          </div>
          <div>
            <p className="text-sm text-gray-600">
              <strong>Safe actions</strong> (document organization, reminders) can
              run automatically. <strong>Financial actions</strong> (payments) are
              never automatic and require explicit confirmation.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
