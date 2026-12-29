"use client";

import { useState, useRef } from "react";
import { api } from "@/lib/api";
import VoiceCapture from "./VoiceCapture";
import { loadVault, saveVault, uploadDriveFile } from "@/lib/driveVault";

interface QuickCaptureWidgetProps {
  onCaptureComplete?: () => void;
  placeholder?: string;
  showScanButton?: boolean;
}

export default function QuickCaptureWidget({ 
  onCaptureComplete, 
  placeholder = "Type something...",
  showScanButton = true 
}: QuickCaptureWidgetProps) {
  const [inputText, setInputText] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState("");
  const [showVoice, setShowVoice] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleTextSubmit = async () => {
    if (!inputText.trim()) return;
    setIsProcessing(true);
    setError("");
    
    try {
      await api.createTaskFromText(inputText);
      setInputText("");
      onCaptureComplete?.();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleVoiceTranscript = (text: string) => {
    setInputText(text);
  };

  const handleVoiceProcess = async (text: string) => {
    if (!text.trim()) return;
    setIsProcessing(true);
    setError("");
    
    try {
      await api.createTaskFromText(text);
      setInputText("");
      onCaptureComplete?.();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setIsProcessing(true);
    setError("");
    
    try {
      const token = localStorage.getItem("lifeflow_drive_access_token");
      if (!token) throw new Error("Sign in with Google before uploading documents.");
      const uploaded = await uploadDriveFile(token, file);
      const vault = await loadVault(token);
      vault.documents.push({ id: crypto.randomUUID(), title: file.name, fileName: file.name, mimeType: file.type, size: file.size, driveFileId: uploaded.id, createdAt: new Date().toISOString() });
      await saveVault(token, vault);
      onCaptureComplete?.();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsProcessing(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleCameraCapture = () => {
    fileInputRef.current?.click();
  };

  return (
    <div className="space-y-4">
      {showVoice ? (
        <VoiceCapture 
          onTranscript={handleVoiceTranscript}
          onProcess={handleVoiceProcess}
          autoCreate={true}
        />
      ) : (
        <div className="flex items-center gap-3">
          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyPress={(e) => e.key === "Enter" && !isProcessing && handleTextSubmit()}
            placeholder={placeholder}
            disabled={isProcessing}
            className="flex-1 px-4 py-3 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50"
          />
          <button
            onClick={() => setShowVoice(true)}
            disabled={isProcessing}
            className="p-3 rounded-xl transition-colors disabled:opacity-50 bg-slate-100 text-slate-600 hover:bg-slate-200"
            title="Voice input"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4 0V3" />
            </svg>
          </button>
          <button
            onClick={handleTextSubmit}
            disabled={isProcessing || !inputText.trim()}
            className="px-6 py-3 bg-blue-600 text-white rounded-xl font-medium hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isProcessing ? "Processing..." : "Send"}
          </button>
        </div>
      )}

      {showScanButton && (
        <button
          onClick={handleCameraCapture}
          disabled={isProcessing}
          className="w-full py-3 bg-gradient-to-r from-blue-500 to-blue-600 text-white rounded-xl font-medium hover:from-blue-600 hover:to-blue-700 transition-colors disabled:opacity-50"
        >
          {isProcessing ? "Processing..." : "📷 Scan Anything"}
        </button>
      )}

      <input
        ref={fileInputRef}
        type="file"
        accept="image/*,.pdf"
        capture="environment"
        onChange={handleFileUpload}
        className="hidden"
      />

      {error && (
        <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">
          {error}
        </div>
      )}
    </div>
  );
}
