"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Button from "@/components/ui/button";

export default function ObligationsPage() {
  const [obligations, setObligations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("http://localhost:8000/api/obligations")
      .then(r => r.json())
      .then(data => {
        setObligations(data);
        setLoading(false);
      });
  }, []);

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Obligations</h1>
          <p className="text-muted-foreground mt-2">Track multi-step tasks, requirements, and evidence.</p>
        </div>
        <Button>New Obligation</Button>
      </div>

      {loading ? (
        <p>Loading obligations...</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {obligations.map(ob => (
            <Link key={ob.id} href={`/obligations/${ob.id}`}>
              <Card className="hover:border-primary transition-colors cursor-pointer">
                <CardHeader>
                  <CardTitle>{ob.title}</CardTitle>
                  <CardDescription>{ob.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="flex justify-between items-center text-sm">
                    <span className="font-medium px-2 py-1 bg-secondary rounded-md">{ob.status}</span>
                    <span className="text-muted-foreground">Due: {ob.deadline ? new Date(ob.deadline).toLocaleDateString() : 'No deadline'}</span>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
          {obligations.length === 0 && <p className="text-muted-foreground">No obligations found.</p>}
        </div>
      )}
    </div>
  );
}
