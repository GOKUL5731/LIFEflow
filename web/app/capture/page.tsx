"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import QuickCaptureWidget from "@/components/QuickCaptureWidget";
import { ErrorState } from "@/components/states";
import { loadVault, saveVault, uploadDriveFile } from "@/lib/driveVault";

export default function CapturePage() {
  const router = useRouter();
  const [scanResult, setScanResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [isScanning, setIsScanning] = useState(false);

  const handleCaptureComplete = () => {
    router.refresh();
  };

  const handleScanAnything = async (file: File) => {
    setIsScanning(true);
    setError("");
    setScanResult(null);
    
    try {
      const token = localStorage.getItem("lifeflow_drive_access_token");
      if (!token) throw new Error("Sign in with Google before scanning documents.");
      const uploaded = await uploadDriveFile(token, file);
      const vault = await loadVault(token);
      const document = {
        id: crypto.randomUUID(),
        title: file.name,
        fileName: file.name,
        mimeType: file.type,
        size: file.size,
        driveFileId: uploaded.id,
        createdAt: new Date().toISOString(),
        source: "google-drive-upload",
      };
      vault.documents.push(document);
      await saveVault(token, vault);
      setScanResult({ document_type: "Document", confidence: 1, ocr_status: "stored-in-drive", drive_file_id: uploaded.id });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsScanning(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-semibold mb-6">Capture</h1>
      
      {error ? <ErrorState message={error} /> : null}
      
      <div className="bg-white rounded-2xl shadow-lg p-6 mb-6">
        <QuickCaptureWidget 
          onCaptureComplete={handleCaptureComplete}
          placeholder="Type, speak, or capture anything..."
          showScanButton={true}
        />
      </div>

      {scanResult && (
        <div className="bg-white rounded-2xl shadow-lg p-6 mb-6">
          <h2 className="text-lg font-semibold mb-4">Scan Result</h2>
          <div className="space-y-3">
            <div>
              <span className="text-sm text-slate-600">Document Type:</span>
              <span className="ml-2 font-medium">{scanResult.document_type}</span>
            </div>
            <div>
              <span className="text-sm text-slate-600">Confidence:</span>
              <span className="ml-2 font-medium">{(scanResult.confidence * 100).toFixed(1)}%</span>
            </div>
            <div>
              <span className="text-sm text-slate-600">OCR Status:</span>
              <span className="ml-2 font-medium">{scanResult.ocr_status}</span>
            </div>
            {scanResult.extracted_fields && Object.keys(scanResult.extracted_fields).length > 0 && (
              <div>
                <span className="text-sm text-slate-600">Extracted Fields:</span>
                <pre className="mt-2 text-xs bg-slate-50 p-3 rounded-lg overflow-auto">
                  {JSON.stringify(scanResult.extracted_fields, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="bg-white rounded-2xl shadow-lg p-6">
        <h2 className="text-lg font-semibold mb-4">Supported Capture Methods</h2>
        <ul className="space-y-2 text-slate-600">
          <li>• Text input for quick notes and reminders</li>
          <li>• Voice input using speech recognition</li>
          <li>• Camera capture for photos and documents</li>
          <li>• File upload for PDFs and images</li>
          <li>• Automatic OCR and document classification</li>
        </ul>
      </div>
    </div>
  );
}
