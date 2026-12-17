import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { ThemeProvider } from "@/components/theme/ThemeProvider";
import { ToastProvider } from "@/components/ui/Toast";
import { getSiteUrl, SOCIAL_IMAGE_HEIGHT, SOCIAL_IMAGE_WIDTH, SOCIAL_OG_IMAGES } from "@/lib/seo";

const defaultSiteUrl = getSiteUrl();
const defaultOgImageUrl = `${defaultSiteUrl}${SOCIAL_OG_IMAGES.default.path}`;

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  themeColor: "#0B1220",
};

export const metadata: Metadata = {
  metadataBase: new URL(defaultSiteUrl),
  title: {
    default: "Website Security Scanner & Monitoring | SiteSecura",
    template: "%s | SiteSecura",
  },
  description:
    "Scan your website for HTTPS, SSL/TLS, DNS, security headers, and configuration issues. Get a deterministic security score and plain-English actionable recommendations.",
  keywords: [
    "website security scanner",
    "website security check",
    "security score",
    "SSL checker",
    "HTTPS security",
    "security headers",
    "DMARC check",
    "SPF verification",
    "website security monitoring",
    "website security report",
  ],
  authors: [{ name: "SiteSecura" }],
  openGraph: {
    title: "Website Security Scanner & Monitoring | SiteSecura",
    description:
      "Instant deterministic security score, verified findings, plain-English fix instructions, and continuous automated monitoring.",
    url: defaultSiteUrl,
    siteName: "SiteSecura",
    locale: "en_US",
    type: "website",
    images: [
      {
        url: defaultOgImageUrl,
        width: SOCIAL_IMAGE_WIDTH,
        height: SOCIAL_IMAGE_HEIGHT,
        alt: SOCIAL_OG_IMAGES.default.alt,
        type: "image/png",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Website Security Scanner & Monitoring | SiteSecura",
    description:
      "Scan your website for HTTPS, SSL, DNS, and security headers. Get a clear security score and actionable fixes.",
    images: [defaultOgImageUrl],
  },
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "16x16 32x32 48x48" },
      { url: "/favicon-48x48.png", sizes: "48x48", type: "image/png" },
      { url: "/favicon-96x96.png", sizes: "96x96", type: "image/png" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" },
      { url: "/favicon.svg", type: "image/svg+xml" },
    ],
    shortcut: "/favicon.ico",
    apple: [
      { url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" },
    ],
  },
  verification: process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION
    ? { google: process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION }
    : undefined,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="scroll-smooth" suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `(function(){try{var p=window.location.pathname;var isDash=p==='/dashboard'||p.indexOf('/dashboard/')===0;var r=document.documentElement;if(isDash){var t=localStorage.getItem('sitesecura-dashboard-theme');var mode=(t==='light'||t==='dark')?t:'dark';r.classList.add('dashboard-theme');r.classList.toggle('dark',mode==='dark');r.classList.toggle('dashboard-theme-dark',mode==='dark');r.classList.toggle('dashboard-theme-light',mode==='light');}else{r.classList.remove('dark','dashboard-theme','dashboard-theme-dark','dashboard-theme-light');}}catch(e){}})();`,
          }}
        />
      </head>
      <body className="min-h-screen flex flex-col antialiased text-slate-900 bg-slate-50 dark:text-[#F4F7FC] dark:bg-[#070D18] transition-colors duration-150 motion-reduce:transition-none">
        <ThemeProvider>
          <AuthProvider>
            <ToastProvider>{children}</ToastProvider>
          </AuthProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
