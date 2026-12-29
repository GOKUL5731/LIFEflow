"use client";

import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Badge from "@/components/ui/badge";
import { useDriveVault } from "@/lib/useDriveVault";

export default function FinancePage() {
  const { vault, loading, error } = useDriveVault();
  const expenses = (vault?.expenses ?? []) as any[];
  
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Finance</h1>
      <p className="text-muted-foreground">Track expenses, spending patterns, and financial intelligence.</p>
      
      {loading ? <LoadingState label="Loading finance data..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      
      {expenses && !expenses.length ? (
        <EmptyState 
          title="No expenses recorded yet." 
          action="Capture a receipt or invoice to automatically create expense records." 
        /> 
      ) : null}
      
      {expenses && expenses.length ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {expenses.map((expense: any) => (
            <Card key={expense.id}>
              <CardHeader>
                <CardTitle className="text-lg">{expense.merchant || "Unknown Merchant"}</CardTitle>
                <CardDescription>
                  {expense.transaction_date ? new Date(expense.transaction_date).toLocaleDateString() : "No date"}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-2xl font-bold">
                      {expense.currency || "₹"}{expense.amount?.toFixed(2) || "0.00"}
                    </span>
                    <Badge variant="secondary">{expense.category || "Uncategorized"}</Badge>
                  </div>
                  {expense.payment_method && (
                    <p className="text-sm text-muted-foreground">
                      Paid via {expense.payment_method}
                    </p>
                  )}
                  {expense.confidence && (
                    <p className="text-xs text-muted-foreground">
                      Confidence: {(expense.confidence * 100).toFixed(0)}%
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
