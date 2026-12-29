"use client";

import React, { useState, useRef, useEffect } from "react";

interface VoiceCaptureProps {
  onTranscript: (text: string) => void;
  onProcess?: (text: string) => void;
  autoCreate?: boolean;
}

export default function VoiceCapture({
  onTranscript,
  onProcess,
  autoCreate = false,
}: VoiceCaptureProps) {
  const [status, setStatus] = useState<"IDLE" | "REQUESTING" | "LISTENING" | "TRANSCRIBING" | "SUCCESS" | "ERROR">("IDLE");
  const [transcript, setTranscript] = useState("");
  const [error, setError] = useState("");
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const startRecording = async () => {
    setStatus("REQUESTING");
    setError("");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        setStatus("TRANSCRIBING");
        
        const audioBlob = new Blob(audioChunksRef.current, { type: "audio/wav" });
        const formData = new FormData();
        formData.append("audio", audioBlob, "recording.wav");
        formData.append("language", "en");
        formData.append("auto_create", autoCreate.toString());

        try {
          const response = await fetch("/api/speech/process", {
            method: "POST",
            headers: {
              Authorization: `Bearer ${localStorage.getItem("token")}`,
            },
            body: formData,
          });

          if (!response.ok) {
            throw new Error("Transcription failed");
          }

          const result = await response.json();
          setTranscript(result.text);
          onTranscript(result.text);
          
          if (onProcess) {
            onProcess(result.text);
          }

          setStatus("SUCCESS");
          
          // Stop all tracks
          stream.getTracks().forEach((track) => track.stop());
        } catch (err) {
          setError("Failed to transcribe audio");
          setStatus("ERROR");
        }
      };

      mediaRecorder.start();
      setStatus("LISTENING");
    } catch (err) {
      setError("Microphone access denied or not available");
      setStatus("ERROR");
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
      mediaRecorderRef.current.stop();
    }
  };

  const reset = () => {
    setStatus("IDLE");
    setTranscript("");
    setError("");
    audioChunksRef.current = [];
  };

  const getStatusMessage = () => {
    switch (status) {
      case "IDLE":
        return "Tap to speak";
      case "REQUESTING":
        return "Requesting microphone...";
      case "LISTENING":
        return "Listening...";
      case "TRANSCRIBING":
        return "Transcribing...";
      case "SUCCESS":
        return "Done";
      case "ERROR":
        return error || "Error";
      default:
        return "";
    }
  };

  const getStatusColor = () => {
    switch (status) {
      case "IDLE":
        return "bg-gray-100 text-gray-700";
      case "REQUESTING":
        return "bg-yellow-100 text-yellow-700";
      case "LISTENING":
        return "bg-red-100 text-red-700 animate-pulse";
      case "TRANSCRIBING":
        return "bg-blue-100 text-blue-700";
      case "SUCCESS":
        return "bg-green-100 text-green-700";
      case "ERROR":
        return "bg-red-100 text-red-700";
      default:
        return "bg-gray-100 text-gray-700";
    }
  };

  return (
    <div className="space-y-3">
      <div className={`rounded-lg p-4 ${getStatusColor()}`}>
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium">{getStatusMessage()}</span>
          {status === "LISTENING" && (
            <div className="flex space-x-1">
              <div className="w-2 h-2 bg-red-500 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
              <div className="w-2 h-2 bg-red-500 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
              <div className="w-2 h-2 bg-red-500 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
            </div>
          )}
        </div>

        {transcript && (
          <div className="mt-3 p-3 bg-white rounded border border-gray-200">
            <p className="text-sm text-gray-900">{transcript}</p>
          </div>
        )}
      </div>

      <div className="flex gap-2">
        {status === "IDLE" || status === "ERROR" || status === "SUCCESS" ? (
          <button
            onClick={status === "SUCCESS" ? reset : startRecording}
            className="flex-1 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors"
          >
            {status === "SUCCESS" ? "New Recording" : "Start Recording"}
          </button>
        ) : (
          <button
            onClick={stopRecording}
            disabled={status !== "LISTENING"}
            className="flex-1 bg-red-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-red-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Stop
          </button>
        )}
      </div>
    </div>
  );
}
