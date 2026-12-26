import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Authentication",
  description: "SiteSecura account authentication and email action verification.",
  robots: {
    index: false,
    follow: false,
  },
};

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
