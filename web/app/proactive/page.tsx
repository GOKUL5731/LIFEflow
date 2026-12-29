"use client";

import { useState, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Button from "@/components/ui/button";

interface Insight {
  id: string;
  type: string;
  title: string;
  description: string;
  severity: string;
  related_object_type: string;
  related_object_id: string;
}

export default function ProactiveDashboard() {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("http://localhost:8000/api/proactive/insights")
      .then(r => r.json())
      .then(data => {
        setInsights(data);
        setLoading(false);
      })
      .catch(e => {
        console.error(e);
        setLoading(false);
      });
  }, []);

  const handleDismiss = async (id: string) => {
    await fetch(`http://localhost:8000/api/proactive/insights/${id}/dismiss`, { method: "PATCH" });
    setInsights(insights.filter(i => i.id !== id));
  };

  const highPriority = insights.filter(i => i.severity === "CRITICAL" || i.severity === "HIGH");
  const mediumPriority = insights.filter(i => i.severity === "MEDIUM" || i.severity === "LOW");

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-8">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">What needs your attention?</h1>
        <p className="text-muted-foreground mt-2">
          Evidence-grounded proactive recommendations based on your graph.
        </p>
      </div>

      {loading ? (
        <p>Loading insights...</p>
      ) : insights.length === 0 ? (
        <p>You are all caught up! No missing requirements or upcoming deadlines detected.</p>
      ) : (
        <>
          {highPriority.length > 0 && (
            <div className="space-y-4">
              <h2 className="text-xl font-semibold text-red-600">HIGH PRIORITY</h2>
              {highPriority.map(insight => (
                <Card key={insight.id} className="border-red-200 bg-red-50/50">
                  <CardHeader>
                    <CardTitle className="text-red-700">⚠ {insight.title}</CardTitle>
                    <CardDescription>{insight.description}</CardDescription>
                  </CardHeader>
                  <CardContent className="flex justify-end gap-2">
                    <Button variant="outline" onClick={() => handleDismiss(insight.id)}>Dismiss</Button>
                    <Button>Review {insight.related_object_type}</Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {mediumPriority.length > 0 && (
            <div className="space-y-4">
              <h2 className="text-xl font-semibold">MEDIUM / LOW PRIORITY</h2>
              {mediumPriority.map(insight => (
                <Card key={insight.id}>
                  <CardHeader>
                    <CardTitle>{insight.title}</CardTitle>
                    <CardDescription>{insight.description}</CardDescription>
                  </CardHeader>
                  <CardContent className="flex justify-end gap-2">
                    <Button variant="outline" onClick={() => handleDismiss(insight.id)}>Dismiss</Button>
                    <Button variant="secondary">View Details</Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
