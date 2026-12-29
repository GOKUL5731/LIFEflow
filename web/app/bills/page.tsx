"use client";

import { api } from "@/lib/api";
import { useApi } from "@/components/useApi";
import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import Badge from "@/components/ui/badge";

export default function BillsPage() {
  const { data, loading, error } = useApi(api.bills);
  
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Bills</h1>
      <p className="text-muted-foreground">Track bills, due dates, payment matching, and obligations.</p>
      
      {loading ? <LoadingState label="Loading bills..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      
      {data && !data.length ? (
        <EmptyState 
          title="No bills recorded yet." 
          action="Upload a bill or invoice to automatically create bill records." 
        /> 
      ) : null}
      
      {data && data.length ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {data.map((bill: any) => (
            <Card key={bill.id}>
              <CardHeader>
                <CardTitle className="text-lg">{bill.provider || "Unknown Provider"}</CardTitle>
                <CardDescription>
                  {bill.bill_type || "Utility Bill"}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-xl font-bold">
                      {bill.amount_due ? `₹${bill.amount_due.toLocaleString()}` : "Amount unknown"}
                    </span>
                    <Badge 
                      variant={
                        bill.status === "OVERDUE" ? "destructive" : 
                        bill.status === "PAID" ? "default" : 
                        "secondary"
                      }
                    >
                      {bill.status || "Unknown"}
                    </Badge>
                  </div>
                  {bill.due_date && (
                    <p className="text-sm text-muted-foreground">
                      Due: {new Date(bill.due_date).toLocaleDateString()}
                    </p>
                  )}
                  {bill.issue_date && (
                    <p className="text-sm text-muted-foreground">
                      Issued: {new Date(bill.issue_date).toLocaleDateString()}
                    </p>
                  )}
                  {bill.account_number && (
                    <p className="text-xs text-muted-foreground">
                      Account: {bill.account_number}
                    </p>
                  )}
                  {bill.is_recurring && (
                    <Badge variant="outline" className="text-xs">Recurring</Badge>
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
