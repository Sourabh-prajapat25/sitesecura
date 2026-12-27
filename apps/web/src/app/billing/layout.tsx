import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Billing",
  description: "SiteSecura subscription checkout and billing status confirmation.",
  robots: {
    index: false,
    follow: false,
  },
};

export default function BillingLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
