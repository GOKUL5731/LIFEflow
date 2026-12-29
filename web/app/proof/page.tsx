"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useApi } from "@/components/useApi";
import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Button from "@/components/ui/button";
import Input from "@/components/ui/input";
import Badge from "@/components/ui/badge";

export default function ProofPage() {
  const { data: assets, loading: assetsLoading, error: assetsError } = useApi(api.assets);
  const [selectedAssetId, setSelectedAssetId] = useState<string>("");
  const [proofData, setProofData] = useState<any>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string>("");
  
  const generateProof = async () => {
    if (!selectedAssetId) return;
    
    setGenerating(true);
    setError("");
    try {
      // This would call the proof generation API
      // For now, we'll simulate it
      const asset = assets?.find((a: any) => a.id === selectedAssetId);
      setProofData({
        asset: asset,
        documents: [],
        warranties: [],
        repairs: [],
        summary: `Proof package for ${asset?.name || "Asset"} generated successfully.`
      });
    } catch (err: any) {
      setError(err.message || "Failed to generate proof package");
    } finally {
      setGenerating(false);
    }
  };
  
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Proof Packages</h1>
      <p className="text-muted-foreground">Generate comprehensive proof packages for warranty claims, returns, and ownership verification.</p>
      
      {assetsLoading ? <LoadingState label="Loading assets..." /> : null}
      {assetsError ? <ErrorState message={assetsError} /> : null}
      
      {assets && !assets.length ? (
        <EmptyState 
          title="No assets available for proof generation." 
          action="Create assets by capturing purchase receipts." 
        /> 
      ) : null}
      
      {assets && assets.length ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Generate Proof Package</CardTitle>
              <CardDescription>Select an asset to generate a comprehensive proof package</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div>
                  <label className="text-sm font-medium mb-2 block">Select Asset</label>
                  <select 
                    className="w-full p-2 border rounded-md"
                    value={selectedAssetId}
                    onChange={(e) => setSelectedAssetId(e.target.value)}
                  >
                    <option value="">Choose an asset...</option>
                    {assets.map((asset: any) => (
                      <option key={asset.id} value={asset.id}>
                        {asset.name} - {asset.brand} {asset.model}
                      </option>
                    ))}
                  </select>
                </div>
                
                <Button 
                  onClick={generateProof}
                  disabled={!selectedAssetId || generating}
                  className="w-full"
                >
                  {generating ? "Generating..." : "Generate Proof Package"}
                </Button>
                
                {error && <p className="text-sm text-destructive">{error}</p>}
              </div>
            </CardContent>
          </Card>
          
          {proofData && (
            <Card>
              <CardHeader>
                <CardTitle>Proof Package</CardTitle>
                <CardDescription>Generated proof package for {proofData.asset?.name}</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <div>
                    <h3 className="font-semibold mb-2">Summary</h3>
                    <p className="text-sm text-muted-foreground">{proofData.summary}</p>
                  </div>
                  
                  <div>
                    <h3 className="font-semibold mb-2">Asset Information</h3>
                    <div className="text-sm space-y-1">
                      <p><strong>Name:</strong> {proofData.asset?.name}</p>
                      <p><strong>Brand:</strong> {proofData.asset?.brand}</p>
                      <p><strong>Model:</strong> {proofData.asset?.model}</p>
                      <p><strong>Serial Number:</strong> {proofData.asset?.serial_number || "N/A"}</p>
                      <p><strong>Purchase Date:</strong> {proofData.asset?.purchase_date ? new Date(proofData.asset.purchase_date).toLocaleDateString() : "N/A"}</p>
                      <p><strong>Purchase Price:</strong> {proofData.asset?.purchase_price ? `₹${proofData.asset.purchase_price.toLocaleString()}` : "N/A"}</p>
                    </div>
                  </div>
                  
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm">Download PDF</Button>
                    <Button variant="outline" size="sm">Share Link</Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      ) : null}
    </div>
  );
}
