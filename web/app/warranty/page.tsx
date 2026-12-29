"use client";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Badge from "@/components/ui/badge";
import { useDriveVault } from "@/lib/useDriveVault";

export default function WarrantyPage() {
  const { vault, loading, error } = useDriveVault();
  const data = (vault?.warranties ?? []) as any[];
  
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Warranty</h1>
      <p className="text-muted-foreground">Track warranty coverage, expiry dates, and claim assistance.</p>
      
      {loading ? <LoadingState label="Loading warranties..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      
      {data && !data.length ? (
        <EmptyState 
          title="No warranty records yet." 
          action="Upload a warranty card or product invoice." 
        /> 
      ) : null}
      
      {data && data.length ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {data.map((warranty: any) => (
            <Card key={warranty.id}>
              <CardHeader>
                <CardTitle className="text-lg">{warranty.provider || "Unknown Provider"}</CardTitle>
                <CardDescription>
                  {warranty.warranty_type || "Standard Warranty"}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  <div className="flex justify-between items-center">
                    <Badge 
                      variant={
                        warranty.status === "ACTIVE" ? "default" : 
                        warranty.status === "EXPIRING_SOON" ? "destructive" : 
                        "secondary"
                      }
                    >
                      {warranty.status || "Unknown"}
                    </Badge>
                    {warranty.end_date && (
                      <span className="text-sm text-muted-foreground">
                        Until: {new Date(warranty.end_date).toLocaleDateString()}
                      </span>
                    )}
                  </div>
                  {warranty.start_date && (
                    <p className="text-sm text-muted-foreground">
                      From: {new Date(warranty.start_date).toLocaleDateString()}
                    </p>
                  )}
                  {warranty.duration && (
                    <p className="text-sm text-muted-foreground">
                      Duration: {warranty.duration}
                    </p>
                  )}
                  {warranty.terms && (
                    <p className="text-xs text-muted-foreground line-clamp-2">
                      {warranty.terms}
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  );
}
