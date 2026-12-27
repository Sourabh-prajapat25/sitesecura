import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Workspace Invitation",
  description:
    "Accept a team workspace invitation to collaborate on SiteSecura website security monitoring.",
  robots: {
    index: false,
    follow: false,
  },
};

export default function AcceptInviteLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
