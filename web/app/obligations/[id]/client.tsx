"use client";

import { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Button from "@/components/ui/button";

export default function ObligationDetail() {
  const { id } = useParams();
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    fetch(`http://localhost:8000/api/obligations/${id}`)
      .then(r => r.json())
      .then(d => setData(d));
  }, [id]);

  if (!data) return <div className="p-8">Loading...</div>;

  const { obligation, requirements, readiness } = data;

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-8">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{obligation.title}</h1>
        <p className="text-muted-foreground mt-2">{obligation.description}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Overview</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between border-b pb-2">
              <span className="text-muted-foreground">Status</span>
              <span className="font-semibold">{obligation.status}</span>
            </div>
            <div className="flex justify-between border-b pb-2">
              <span className="text-muted-foreground">Deadline</span>
              <span className="font-semibold">{obligation.deadline ? new Date(obligation.deadline).toLocaleDateString() : 'N/A'}</span>
            </div>
            <div className="flex justify-between border-b pb-2">
              <span className="text-muted-foreground">Readiness / Progress</span>
              <span className="font-semibold">{readiness.readiness_score}%</span>
            </div>
            <div className="flex justify-between pb-2">
              <span className="text-muted-foreground">Next Action</span>
              <span className="font-semibold text-primary">{readiness.next_action || "None"}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Requirements</CardTitle>
            <CardDescription>Evidence needed to complete this obligation</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {requirements.map((req: any) => (
              <div key={req.id} className="flex items-center justify-between p-2 bg-secondary/30 rounded">
                <span className={req.status === 'VERIFIED' ? 'line-through text-muted-foreground' : ''}>
                  {req.title}
                </span>
                <span className="text-xs font-medium px-2 py-1 bg-secondary rounded">
                  {req.status}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Evidence Timeline</CardTitle>
          <CardDescription>Matched evidence supporting completion</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {/* Timeline would render here based on evidence matches */}
            <p className="text-sm text-muted-foreground text-center py-8">
              No evidence matched yet. Upload documents or receipts to verify requirements.
            </p>
            <div className="flex justify-center">
              <Button>Upload Evidence</Button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
