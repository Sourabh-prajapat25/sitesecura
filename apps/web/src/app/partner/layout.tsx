import type { Metadata } from "next";

export const metadata: Metadata = {
  title: {
    template: "%s | SiteSecura Partner Workspace",
    default: "SiteSecura Partner Workspace",
  },
  robots: {
    index: false,
    follow: false,
  },
};

export default function PartnerPortalRootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
