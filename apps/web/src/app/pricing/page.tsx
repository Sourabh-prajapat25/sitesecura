import React, { Suspense } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { PricingHeroSection } from "@/components/pricing/PricingHeroSection";
import { PricingContent } from "@/components/pricing/PricingContent";
import {
  PRICING_PLANS,
  INR_PRICING_PLANS,
  PRICING_PAGE_FAQS,
} from "@/lib/constants";
import { getSiteUrl, buildSocialMetadata, SOCIAL_OG_IMAGES } from "@/lib/seo";

export const metadata: Metadata = buildSocialMetadata({
  title: "Website Security Pricing & Plans | SiteSecura",
  description:
    "Compare SiteSecura Free, Basic, Pro, and Agency plans. Flexible INR and USD monthly or annual pricing for website scanning, monitoring, alerts, and reports.",
  path: "/pricing",
  preset: "pricing",
  absoluteTitle: true,
  ogTitle: "Website Security Pricing & Plans | SiteSecura",
  imageAlt: SOCIAL_OG_IMAGES.pricing.alt,
  keywords: [
    "website security pricing",
    "website monitoring plans",
    "agency website security pricing",
    "website security scanner free plan",
    "SiteSecura pricing",
  ],
  robots: {
    index: true,
    follow: true,
  },
});

export default function PricingPage() {
  const siteUrl = getSiteUrl();
  const pricingUrl = `${siteUrl}/pricing`;

  const freePlan = PRICING_PLANS.find((plan) => plan.id === "free");
  const usdPaidPlans = PRICING_PLANS.filter((plan) => plan.id !== "free");
  const inrPaidPlans = INR_PRICING_PLANS.filter((plan) => plan.id !== "free");

  const structuredOffers = [
    ...(freePlan
      ? [
          {
            "@type": "Offer",
            name: "Free Plan",
            price: freePlan.monthlyPrice.toString(),
            priceCurrency: "USD",
            category: "Free",
            availability: "https://schema.org/OnlineOnly",
            description: freePlan.description,
            url: pricingUrl,
          },
        ]
      : []),
    ...usdPaidPlans.flatMap((plan) => [
      {
        "@type": "Offer",
        name: `${plan.name} Plan — Monthly (USD)`,
        price: plan.monthlyPrice.toString(),
        priceCurrency: "USD",
        availability: "https://schema.org/OnlineOnly",
        description: `${plan.description} Billed monthly.`,
        url: pricingUrl,
        priceSpecification: {
          "@type": "UnitPriceSpecification",
          price: plan.monthlyPrice.toString(),
          priceCurrency: "USD",
          referenceQuantity: {
            "@type": "QuantitativeValue",
            value: 1,
            unitCode: "MON",
          },
        },
      },
      {
        "@type": "Offer",
        name: `${plan.name} Plan — Annual (USD)`,
        price: plan.yearlyAnnualTotal.toString(),
        priceCurrency: "USD",
        availability: "https://schema.org/OnlineOnly",
        description: `${plan.description} Billed once annually.`,
        url: pricingUrl,
        priceSpecification: {
          "@type": "UnitPriceSpecification",
          price: plan.yearlyAnnualTotal.toString(),
          priceCurrency: "USD",
          referenceQuantity: {
            "@type": "QuantitativeValue",
            value: 1,
            unitCode: "ANN",
          },
        },
      },
    ]),
    ...inrPaidPlans.flatMap((plan) => [
      {
        "@type": "Offer",
        name: `${plan.name} Plan — Monthly (INR)`,
        price: plan.monthlyPrice.toString(),
        priceCurrency: "INR",
        availability: "https://schema.org/OnlineOnly",
        description: `${plan.description} Billed monthly in INR via Razorpay.`,
        url: pricingUrl,
        priceSpecification: {
          "@type": "UnitPriceSpecification",
          price: plan.monthlyPrice.toString(),
          priceCurrency: "INR",
          referenceQuantity: {
            "@type": "QuantitativeValue",
            value: 1,
            unitCode: "MON",
          },
        },
      },
      {
        "@type": "Offer",
        name: `${plan.name} Plan — Annual (INR)`,
        price: plan.yearlyAnnualTotal.toString(),
        priceCurrency: "INR",
        availability: "https://schema.org/OnlineOnly",
        description: `${plan.description} Billed once annually in INR via Razorpay.`,
        url: pricingUrl,
        priceSpecification: {
          "@type": "UnitPriceSpecification",
          price: plan.yearlyAnnualTotal.toString(),
          priceCurrency: "INR",
          referenceQuantity: {
            "@type": "QuantitativeValue",
            value: 1,
            unitCode: "ANN",
          },
        },
      },
    ]),
  ];

  const jsonLdData = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "SoftwareApplication",
        name: "SiteSecura Website Security Platform",
        operatingSystem: "Web",
        applicationCategory: "SecurityApplication",
        url: pricingUrl,
        description:
          "Defensive website cybersecurity posture assessment, deterministic scoring, automated scheduled monitoring, and executive PDF reporting.",
        publisher: {
          "@type": "Organization",
          name: "SiteSecura",
          url: `${siteUrl}/`,
        },
        offers: structuredOffers,
      },
      {
        "@type": "BreadcrumbList",
        itemListElement: [
          {
            "@type": "ListItem",
            position: 1,
            name: "Home",
            item: `${siteUrl}/`,
          },
          {
            "@type": "ListItem",
            position: 2,
            name: "Pricing",
            item: pricingUrl,
          },
        ],
      },
      {
        "@type": "FAQPage",
        mainEntity: PRICING_PAGE_FAQS.map((item) => ({
          "@type": "Question",
          name: item.q,
          acceptedAnswer: {
            "@type": "Answer",
            text: item.a,
          },
        })),
      },
    ],
  };

  return (
    <div className="flex flex-col min-h-screen bg-white text-[#0B1733] selection:bg-[#0866E9] selection:text-white">
      {/* Search Engine Structured Data (JSON-LD) */}
      <JsonLd data={jsonLdData} />

      {/* Global Navigation Header */}
      <Navbar />

      {/* Main Pricing Interactive View */}
      <main className="flex-1">
        <PricingHeroSection />
        <Suspense fallback={<PricingSuspenseFallback />}>
          <PricingContent />
        </Suspense>
      </main>

      {/* Global Footer */}
      <Footer />
    </div>
  );
}

/**
 * Server-rendered pricing & FAQ fallback embedded inside <Suspense>.
 * Ensures search crawlers and non-JS agents inspect real INR/USD monthly & annual pricing,
 * quotas, features, and FAQ answers directly from static HTML before client hydration.
 */
function PricingSuspenseFallback() {
  return (
    <div className="bg-white text-[#0B1733]">
      <section
        aria-labelledby="pricing-plans-heading"
        className="py-12 lg:py-16 bg-[#F5F8FF]/60 border-b border-[#DCE7F5]"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <div className="text-center space-y-2 max-w-2xl mx-auto">
            <h2
              id="pricing-plans-heading"
              className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight"
            >
              Website Security Plans &amp; Billing
            </h2>
            <p className="text-sm text-slate-600">
              INR (₹ via Razorpay) and USD ($ via Dodo Payments) plans with monthly or annual billing.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 lg:gap-7">
            {PRICING_PLANS.map((plan) => {
              const planName = plan.name;
              const inrPlan = INR_PRICING_PLANS.find((p) => p.id === plan.id);
              return (
                <div
                  key={plan.id}
                  className="bg-white rounded-2xl border border-[#DCE7F5] p-6 flex flex-col justify-between space-y-4 shadow-sm"
                >
                  <div className="space-y-2.5">
                    <h3 className="text-xl font-extrabold text-slate-900">{planName}</h3>
                    <p className="text-xs text-slate-600">{plan.description}</p>
                    {plan.id === "free" ? (
                      <p className="text-lg font-extrabold text-[#0B1733]">$0 / ₹0 forever</p>
                    ) : (
                      <div className="text-sm font-bold text-[#0B1733] space-y-0.5">
                        <p>
                          INR: ₹{inrPlan?.monthlyPrice.toLocaleString("en-IN")}/mo or ₹
                          {inrPlan?.yearlyAnnualTotal.toLocaleString("en-IN")}/yr
                        </p>
                        <p>
                          USD: ${plan.monthlyPrice}/mo or ${plan.yearlyAnnualTotal}/yr
                        </p>
                      </div>
                    )}
                    <p className="text-xs font-semibold text-slate-700">
                      {plan.websiteLimit} {plan.websiteLimit === 1 ? "website" : "websites"} •{" "}
                      {plan.scansLimit.toLocaleString()} scans/month
                    </p>
                    <ul className="space-y-1 text-xs text-slate-600">
                      {plan.features.map((feat, i) => (
                        <li key={i}>• {feat}</li>
                      ))}
                    </ul>
                  </div>
                  <Link
                    href={`/register?currency=inr${plan.id === "free" ? "" : `&plan=${plan.id}&interval=month`}`}
                    className="inline-flex items-center justify-center py-2.5 px-4 rounded-xl text-xs font-bold bg-[#0866E9] text-white"
                  >
                    {plan.ctaMonthly}
                  </Link>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section aria-labelledby="pricing-faq-ssr-heading" className="py-12 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
        <h2 id="pricing-faq-ssr-heading" className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] text-center">
          Frequently Asked Questions
        </h2>
        <div className="space-y-4">
          {PRICING_PAGE_FAQS.map((faq, idx) => (
            <div key={idx} className="bg-[#F8FBFF] border border-[#DCE7F5] rounded-2xl p-5 space-y-1.5">
              <h3 className="text-base font-bold text-[#0B1733]">{faq.q}</h3>
              <p className="text-sm text-[#475569]">{faq.a}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
