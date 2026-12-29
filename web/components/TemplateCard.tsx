"use client";

import React from "react";

interface TemplateCardProps {
  id: string;
  name: string;
  description?: string;
  category: string;
  isPublic: boolean;
  usageCount: number;
  onApply?: () => void;
  onEdit?: () => void;
  onDelete?: () => void;
  isOwner?: boolean;
}

export default function TemplateCard({
  id,
  name,
  description,
  category,
  isPublic,
  usageCount,
  onApply,
  onEdit,
  onDelete,
  isOwner = false,
}: TemplateCardProps) {
  const categoryColors = {
    CUSTOM: "bg-purple-100 text-purple-800",
    ACADEMIC: "bg-blue-100 text-blue-800",
    TRAVEL: "bg-green-100 text-green-800",
    FINANCE: "bg-yellow-100 text-yellow-800",
    LEGAL: "bg-red-100 text-red-800",
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between mb-2">
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-gray-900 mb-1">{name}</h3>
          {description && (
            <p className="text-sm text-gray-600 line-clamp-2">{description}</p>
          )}
        </div>
        {isPublic && (
          <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-800">
            Public
          </span>
        )}
      </div>

      <div className="flex items-center gap-2 mb-3">
        <span
          className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
            categoryColors[category as keyof typeof categoryColors] ||
            "bg-gray-100 text-gray-800"
          }`}
        >
          {category}
        </span>
        <span className="text-xs text-gray-500">
          Used {usageCount} time{usageCount !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="flex items-center gap-2 mt-4">
        <button
          onClick={onApply}
          className="flex-1 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors"
        >
          Apply Template
        </button>
        {isOwner && (
          <>
            <button
              onClick={onEdit}
              className="bg-gray-100 text-gray-700 px-4 py-2 rounded-lg text-sm font-medium hover:bg-gray-200 transition-colors"
            >
              Edit
            </button>
            <button
              onClick={onDelete}
              className="bg-red-100 text-red-700 px-4 py-2 rounded-lg text-sm font-medium hover:bg-red-200 transition-colors"
            >
              Delete
            </button>
          </>
        )}
      </div>
    </div>
  );
}
