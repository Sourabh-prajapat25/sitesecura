import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Onboarding",
  description: "Select a SiteSecura website security monitoring plan during onboarding.",
  robots: {
    index: false,
    follow: false,
  },
};

export default function OnboardingLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
