"use client";

import React from "react";

interface ConfidenceDisplayProps {
  confidence: number;
  explanation?: string;
  matchedFields?: string[];
  unmatchedFields?: string[];
  breakdown?: {
    visual_similarity?: number;
    text_similarity?: number;
    metadata_similarity?: number;
    temporal_match?: boolean;
    graph_context?: number;
  };
  showDetails?: boolean;
}

export default function ConfidenceDisplay({
  confidence,
  explanation,
  matchedFields = [],
  unmatchedFields = [],
  breakdown,
  showDetails = false,
}: ConfidenceDisplayProps) {
  const confidencePercent = Math.round(confidence * 100);
  const confidenceLevel = confidence >= 0.85 ? "HIGH" : confidence >= 0.6 ? "MEDIUM" : "LOW";

  const confidenceColors = {
    HIGH: "bg-green-500",
    MEDIUM: "bg-yellow-500",
    LOW: "bg-red-500",
  };

  const confidenceTextColors = {
    HIGH: "text-green-600",
    MEDIUM: "text-yellow-600",
    LOW: "text-red-600",
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
      <div className="flex items-center justify-between mb-3">
        <span className="text-sm font-medium text-gray-700">Confidence</span>
        <span className={`text-lg font-bold ${confidenceTextColors[confidenceLevel]}`}>
          {confidencePercent}%
        </span>
      </div>

      <div className="w-full bg-gray-200 rounded-full h-2 mb-3">
        <div
          className={`${confidenceColors[confidenceLevel]} h-2 rounded-full transition-all duration-300`}
          style={{ width: `${confidencePercent}%` }}
        />
      </div>

      {explanation && (
        <p className="text-sm text-gray-600 mb-3">{explanation}</p>
      )}

      {showDetails && (
        <div className="border-t border-gray-200 pt-3 mt-3">
          {matchedFields.length > 0 && (
            <div className="mb-2">
              <p className="text-xs font-medium text-gray-500 mb-1">
                Supporting evidence:
              </p>
              <div className="flex flex-wrap gap-1">
                {matchedFields.map((field) => (
                  <span
                    key={field}
                    className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800"
                  >
                    ✓ {field}
                  </span>
                ))}
              </div>
            </div>
          )}

          {unmatchedFields.length > 0 && (
            <div className="mb-2">
              <p className="text-xs font-medium text-gray-500 mb-1">
                Missing or conflicting:
              </p>
              <div className="flex flex-wrap gap-1">
                {unmatchedFields.map((field) => (
                  <span
                    key={field}
                    className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-800"
                  >
                    ⚠ {field}
                  </span>
                ))}
              </div>
            </div>
          )}

          {breakdown && (
            <div className="mt-3 pt-3 border-t border-gray-200">
              <p className="text-xs font-medium text-gray-500 mb-2">
                Confidence breakdown:
              </p>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {breakdown.visual_similarity !== undefined && (
                  <div className="flex justify-between">
                    <span className="text-gray-600">Visual:</span>
                    <span className="font-medium">
                      {Math.round(breakdown.visual_similarity * 100)}%
                    </span>
                  </div>
                )}
                {breakdown.text_similarity !== undefined && (
                  <div className="flex justify-between">
                    <span className="text-gray-600">Text:</span>
                    <span className="font-medium">
                      {Math.round(breakdown.text_similarity * 100)}%
                    </span>
                  </div>
                )}
                {breakdown.metadata_similarity !== undefined && (
                  <div className="flex justify-between">
                    <span className="text-gray-600">Metadata:</span>
                    <span className="font-medium">
                      {Math.round(breakdown.metadata_similarity * 100)}%
                    </span>
                  </div>
                )}
                {breakdown.temporal_match !== undefined && (
                  <div className="flex justify-between">
                    <span className="text-gray-600">Temporal:</span>
                    <span className="font-medium">
                      {breakdown.temporal_match ? "✓" : "✗"}
                    </span>
                  </div>
                )}
                {breakdown.graph_context !== undefined && (
                  <div className="flex justify-between">
                    <span className="text-gray-600">Graph:</span>
                    <span className="font-medium">
                      {Math.round(breakdown.graph_context * 100)}%
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
