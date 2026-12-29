"use client";

import React, { useState, useEffect } from "react";

const PRIVACY_MODES = {
  DEVICE_ONLY: "Private / On-device",
  HYBRID: "Balanced",
  CLOUD_ALLOWED: "Cloud-assisted",
};

export default function PrivacySettings() {
  const [settings, setSettings] = useState({
    privacy_mode: "HYBRID",
    ambient_voice_enabled: false,
    ambient_voice_auto_save: false,
    min_prediction_samples: 3,
    confidence_threshold_high: 0.85,
    confidence_threshold_medium: 0.6,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    fetchSettings();
  }, []);

  const fetchSettings = async () => {
    try {
      const response = await fetch("/api/intelligence/settings", {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
      });
      if (response.ok) {
        const data = await response.json();
        setSettings(data);
      }
    } catch (error) {
      console.error("Failed to fetch settings:", error);
    } finally {
      setLoading(false);
    }
  };

  const updateSettings = async (updates: Partial<typeof settings>) => {
    setSaving(true);
    try {
      const response = await fetch("/api/intelligence/settings", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
        body: JSON.stringify(updates),
      });

      if (response.ok) {
        setSettings((prev) => ({ ...prev, ...updates }));
      }
    } catch (error) {
      console.error("Failed to update settings:", error);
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
          Privacy & Processing Settings
        </h2>
        <p className="text-sm text-gray-600">
          Control how LIFEflow processes your data
        </p>
      </div>

      <div className="space-y-6">
        {/* Privacy Mode */}
        <div>
          <label className="block text-sm font-medium text-gray-900 mb-2">
            AI Processing Mode
          </label>
          <select
            value={settings.privacy_mode}
            onChange={(e) => updateSettings({ privacy_mode: e.target.value })}
            disabled={saving}
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          >
            {Object.entries(PRIVACY_MODES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <p className="text-xs text-gray-500 mt-1">
            {settings.privacy_mode === "DEVICE_ONLY" &&
              "All processing runs locally on your device."}
            {settings.privacy_mode === "HYBRID" &&
              "Balance between local processing and cloud assistance."}
            {settings.privacy_mode === "CLOUD_ALLOWED" &&
              "Allow cloud services for better accuracy."}
          </p>
        </div>

        {/* Ambient Voice */}
        <div className="border-t border-gray-200 pt-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-medium text-gray-900">
                Ambient Voice Capture
              </h3>
              <p className="text-xs text-gray-500">
                Capture voice for obligation detection (requires explicit activation)
              </p>
            </div>
            <button
              onClick={() =>
                updateSettings({
                  ambient_voice_enabled: !settings.ambient_voice_enabled,
                })
              }
              disabled={saving}
              className={`relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 ${
                settings.ambient_voice_enabled ? "bg-blue-600" : "bg-gray-200"
              }`}
            >
              <span
                className={`inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                  settings.ambient_voice_enabled
                    ? "translate-x-5"
                    : "translate-x-0"
                }`}
              />
            </button>
          </div>

          {settings.ambient_voice_enabled && (
            <div className="ml-4 border-l-2 border-gray-200 pl-4">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <p className="text-sm text-gray-900">
                    Auto-save detected obligations
                  </p>
                  <p className="text-xs text-gray-500">
                    Automatically save detected obligations without confirmation
                  </p>
                </div>
                <button
                  onClick={() =>
                    updateSettings({
                      ambient_voice_auto_save: !settings.ambient_voice_auto_save,
                    })
                  }
                  disabled={saving}
                  className={`relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 ${
                    settings.ambient_voice_auto_save
                      ? "bg-blue-600"
                      : "bg-gray-200"
                  }`}
                >
                  <span
                    className={`inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                      settings.ambient_voice_auto_save
                        ? "translate-x-5"
                        : "translate-x-0"
                    }`}
                  />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Prediction Settings */}
        <div className="border-t border-gray-200 pt-6">
          <h3 className="text-sm font-medium text-gray-900 mb-4">
            Prediction Settings
          </h3>

          <div className="space-y-4">
            <div>
              <label className="block text-sm text-gray-700 mb-1">
                Minimum samples for predictions
              </label>
              <input
                type="number"
                min="1"
                max="10"
                value={settings.min_prediction_samples}
                onChange={(e) =>
                  updateSettings({
                    min_prediction_samples: parseInt(e.target.value) || 3,
                  })
                }
                disabled={saving}
                className="w-24 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
              <p className="text-xs text-gray-500 mt-1">
                Number of completed obligations before making predictions
              </p>
            </div>

            <div>
              <label className="block text-sm text-gray-700 mb-1">
                High confidence threshold
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="range"
                  min="0.5"
                  max="1.0"
                  step="0.05"
                  value={settings.confidence_threshold_high}
                  onChange={(e) =>
                    updateSettings({
                      confidence_threshold_high: parseFloat(e.target.value),
                    })
                  }
                  disabled={saving}
                  className="flex-1"
                />
                <span className="text-sm font-medium w-12">
                  {Math.round(settings.confidence_threshold_high * 100)}%
                </span>
              </div>
            </div>

            <div>
              <label className="block text-sm text-gray-700 mb-1">
                Medium confidence threshold
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="range"
                  min="0.3"
                  max="0.8"
                  step="0.05"
                  value={settings.confidence_threshold_medium}
                  onChange={(e) =>
                    updateSettings({
                      confidence_threshold_medium: parseFloat(e.target.value),
                    })
                  }
                  disabled={saving}
                  className="flex-1"
                />
                <span className="text-sm font-medium w-12">
                  {Math.round(settings.confidence_threshold_medium * 100)}%
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-6 pt-6 border-t border-gray-200">
        <div className="flex items-start gap-3">
          <div className="flex-shrink-0">
            <svg
              className="w-5 h-5 text-blue-500"
              fill="currentColor"
              viewBox="0 0 20 20"
            >
              <path
                fillRule="evenodd"
                d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
                clipRule="evenodd"
              />
            </svg>
          </div>
          <div>
            <p className="text-sm text-gray-600">
              <strong>Privacy note:</strong> On-device mode keeps all processing
              local. Cloud-assisted mode may send data to external services for
              improved accuracy. Your data is never shared with third parties.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
