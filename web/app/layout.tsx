import type { Metadata } from "next";
import Link from "next/link";
import { Archive, Bell, Brain, CalendarDays, FileSearch, FolderOpen, Home, Lock, MessageSquareShare, Package, Plus, ReceiptText, Search, Settings, ShieldCheck, Upload, WalletCards } from "lucide-react";
import "./globals.css";
import AuthGate from "@/components/AuthGate";

export const metadata: Metadata = {
  title: "LIFEflow AI",
  description: "Personal intelligence for memory, action, and evidence."
};

const nav = [
  { href: "/", label: "Home", icon: Home },
  { href: "/capture", label: "Capture", icon: Upload },
  { href: "/documents", label: "Documents", icon: FolderOpen },
  { href: "/tasks", label: "Tasks", icon: CalendarDays },
  { href: "/reminders", label: "Reminders", icon: Bell },
  { href: "/finance", label: "Finance", icon: ReceiptText },
  { href: "/assets", label: "Assets", icon: Package },
  { href: "/warranty", label: "Warranty", icon: ShieldCheck },
  { href: "/evidence", label: "Evidence", icon: FileSearch },
  { href: "/search", label: "Search", icon: Search },
  { href: "/assistant", label: "AI Assistant", icon: Brain },
  { href: "/timeline", label: "Timeline", icon: Archive },
  { href: "/emergency", label: "Emergency", icon: Lock },
  { href: "/settings", label: "Settings", icon: Settings }
];

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <AuthGate>
          <div className="min-h-screen lg:flex">
            <aside className="border-b border-[#dbe6e1] bg-white lg:fixed lg:inset-y-0 lg:w-64 lg:border-b-0 lg:border-r">
              <div className="flex items-center gap-3 px-5 py-4">
                <WalletCards className="h-7 w-7 text-trust" aria-hidden />
                <div>
                  <div className="text-lg font-semibold">LIFEflow AI</div>
                  <div className="text-xs text-slate-600">Capture. Remember. Act.</div>
                </div>
              </div>
              <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:block lg:space-y-1 lg:overflow-visible">
                {nav.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link key={item.href} href={item.href} className="flex min-w-max items-center gap-2 rounded-md px-3 py-2 text-sm text-slate-700 hover:bg-mist focus:bg-mist">
                      <Icon className="h-4 w-4" aria-hidden />
                      {item.label}
                    </Link>
                  );
                })}
              </nav>
            </aside>
            <main className="w-full lg:pl-64">
              <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
                <div className="mb-5 flex flex-wrap gap-2">
                  <Link className="inline-flex items-center gap-2 rounded-md bg-trust px-3 py-2 text-sm font-medium text-white" href="/capture"><Plus className="h-4 w-4" />Capture</Link>
                  <Link className="inline-flex items-center gap-2 rounded-md border border-[#dbe6e1] bg-white px-3 py-2 text-sm font-medium" href="/share"><MessageSquareShare className="h-4 w-4" />Share</Link>
                  <Link className="inline-flex items-center gap-2 rounded-md border border-[#dbe6e1] bg-white px-3 py-2 text-sm font-medium" href="/assistant"><Brain className="h-4 w-4" />Ask AI</Link>
                </div>
                {children}
              </div>
            </main>
          </div>
        </AuthGate>
      </body>
    </html>
  );
}
