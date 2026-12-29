"use client";

import React from "react";

interface SharedObligationCardProps {
  title: string;
  amount?: number;
  currency?: string;
  deadline?: string;
  status: string;
  shareCode: string;
  onJoin?: () => void;
  onView?: () => void;
  isOwner?: boolean;
}

export default function SharedObligationCard({
  title,
  amount,
  currency = "INR",
  deadline,
  status,
  shareCode,
  onJoin,
  onView,
  isOwner = false,
}: SharedObligationCardProps) {
  const statusColors = {
    PENDING: "bg-yellow-100 text-yellow-800",
    ACCEPTED: "bg-green-100 text-green-800",
    COMPLETED: "bg-blue-100 text-blue-800",
  };

  const formatDate = (dateStr: string) => {
    if (!dateStr) return "No deadline";
    return new Date(dateStr).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between mb-2">
        <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
        <span
          className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
            statusColors[status as keyof typeof statusColors] ||
            "bg-gray-100 text-gray-800"
          }`}
        >
          {status}
        </span>
      </div>

      {amount && (
        <p className="text-sm text-gray-600 mb-2">
          <span className="font-medium">Amount:</span> {currency} {amount}
        </p>
      )}

      {deadline && (
        <p className="text-sm text-gray-600 mb-3">
          <span className="font-medium">Due:</span> {formatDate(deadline)}
        </p>
      )}

      <div className="flex items-center gap-2 mt-4">
        {!isOwner && status === "PENDING" && (
          <button
            onClick={onJoin}
            className="flex-1 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors"
          >
            Join
          </button>
        )}
        <button
          onClick={onView}
          className="flex-1 bg-gray-100 text-gray-700 px-4 py-2 rounded-lg text-sm font-medium hover:bg-gray-200 transition-colors"
        >
          {isOwner ? "Manage" : "View"}
        </button>
      </div>

      <div className="mt-3 pt-3 border-t border-gray-200">
        <p className="text-xs text-gray-500">
          Share code: <span className="font-mono">{shareCode}</span>
        </p>
      </div>
    </div>
  );
}
