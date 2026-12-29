"use client";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Badge from "@/components/ui/badge";
import { useDriveVault } from "@/lib/useDriveVault";

export default function AssetsPage() {
  const { vault, loading, error } = useDriveVault();
  const data = (vault?.assets ?? []) as any[];
  
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Assets</h1>
      <p className="text-muted-foreground">Track owned products, purchases, and ownership costs.</p>
      
      {loading ? <LoadingState label="Loading assets..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      
      {data && !data.length ? (
        <EmptyState 
          title="No assets detected yet." 
          action="Capture a purchase receipt to automatically create an asset." 
        /> 
      ) : null}
      
      {data && data.length ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {data.map((asset: any) => (
            <Card key={asset.id}>
              <CardHeader>
                <CardTitle className="text-lg">{asset.name || "Unknown Asset"}</CardTitle>
                <CardDescription>
                  {asset.brand || "Unknown Brand"} {asset.model || ""}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-xl font-bold">
                      {asset.purchase_price ? `₹${asset.purchase_price.toLocaleString()}` : "Price unknown"}
                    </span>
                    <Badge variant={asset.status === "OWNED" ? "default" : "secondary"}>
                      {asset.status || "Unknown"}
                    </Badge>
                  </div>
                  {asset.purchase_date && (
                    <p className="text-sm text-muted-foreground">
                      Purchased: {new Date(asset.purchase_date).toLocaleDateString()}
                    </p>
                  )}
                  {asset.serial_number && (
                    <p className="text-xs text-muted-foreground">
                      SN: {asset.serial_number}
                    </p>
                  )}
                  {asset.seller && (
                    <p className="text-sm text-muted-foreground">
                      From: {asset.seller}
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
