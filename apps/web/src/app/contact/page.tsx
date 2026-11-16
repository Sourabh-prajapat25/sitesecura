"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Mail,
  MessageSquare,
  Send,
  Check,
  AlertCircle,
  MapPin,
  Building,
  Shield,
  HelpCircle,
  FileText,
  Layers,
  ArrowRight,
  ExternalLink,
  ChevronDown,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { api } from "@/lib/api";

const ENQUIRY_TYPES = [
  "General enquiry",
  "Technical support",
  "Agency partnership",
  "Sales and pricing",
  "Feedback",
  "Other",
] as const;

type EnquiryType = (typeof ENQUIRY_TYPES)[number];

const CONTACT_FAQS = [
  {
    question: "How quickly does the SiteSecura team respond?",
    answer:
      "Our engineering and support team reviews incoming inquiries during regular business hours. We strive to respond as promptly and thoroughly as possible, typically prioritizing technical support and active subscriber questions.",
  },
  {
    question: "Can I request an agency demonstration or consultation?",
    answer:
      "Yes. If you manage multiple client domains or run a digital marketing or web development agency, select 'Agency partnership' in the form above. We can discuss your portfolio requirements, white-label PDF reporting, and volume pricing.",
  },
  {
    question: "Where should I report a suspected security vulnerability in SiteSecura?",
    answer:
      "We take platform security seriously. Please do not report security vulnerabilities via public channels. Review our Responsible Disclosure Policy and email our dedicated security operations team directly at security@sitesecura.com.",
  },
  {
    question: "Does SiteSecura offer manual penetration testing or compliance auditing?",
    answer:
      "SiteSecura specializes in automated, non-intrusive external perimeter security posture assessments and continuous drift monitoring. While our reports provide verifiable evidence for compliance benchmarks like SOC 2 and ISO 27001, we do not perform manual penetration tests or serve as a PCI-DSS QSA.",
  },
];

export default function ContactPage() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [company, setCompany] = useState("");
  const [enquiryType, setEnquiryType] = useState<EnquiryType>("General enquiry");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [agreeToPolicy, setAgreeToPolicy] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!agreeToPolicy) {
      setErrorMessage("Please acknowledge that you agree to our Privacy Policy.");
      return;
    }

    setSubmitting(true);

    try {
      // Format subject and message to preserve all context for backend storage
      const formattedSubject = `[${enquiryType}] ${subject.trim()}`;
      const formattedMessage = [
        message.trim(),
        "",
        "---",
        `Enquiry Type: ${enquiryType}`,
        company.trim() ? `Company / Website: ${company.trim()}` : null,
      ]
        .filter(Boolean)
        .join("\n");

      await api.submitContact({
        name: name.trim(),
        email: email.trim(),
        subject: formattedSubject,
        message: formattedMessage,
      });

      setSent(true);
    } catch (err: any) {
      console.error("Contact submission error:", err);
      setErrorMessage(
        err?.message ||
          "We could not submit your message at this time. You can also reach us directly at support@sitesecura.com."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = () => {
    setName("");
    setEmail("");
    setCompany("");
    setEnquiryType("General enquiry");
    setSubject("");
    setMessage("");
    setAgreeToPolicy(false);
    setSent(false);
    setErrorMessage(null);
  };

  return (
    <div className="min-h-screen bg-slate-50/70 flex flex-col justify-between selection:bg-sky-500 selection:text-white">
      <Navbar />

      <main className="flex-1 py-12 sm:py-16 lg:py-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 space-y-16">
          {/* Breadcrumb Navigation */}
          <nav aria-label="Breadcrumb" className="text-xs text-slate-500 flex items-center gap-2">
            <Link href="/" className="hover:text-slate-800 transition-colors">
              Home
            </Link>
            <span>/</span>
            <span className="text-slate-800 font-semibold" aria-current="page">
              Contact Us
            </span>
          </nav>

          {/* Hero Section */}
          <div className="max-w-3xl space-y-4">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-50 border border-sky-200 text-sky-700 text-xs font-bold uppercase tracking-wider">
              <Mail className="w-3.5 h-3.5" />
              <span>CONTACT US</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
              Let&apos;s Talk About Website Security.
            </h1>

            <p className="text-base sm:text-lg text-slate-600 leading-relaxed">
              Have a question about SiteSecura, need help understanding your security assessment, or interested in working with us? Reach out through the appropriate contact channel.
            </p>
          </div>

          {/* Main Content Grid: Contact Details & Interactive Form */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-start">
            {/* Left Column: Direct Channels & Company Info (5 cols) */}
            <div className="lg:col-span-5 space-y-6">
              <div className="bg-white rounded-3xl border border-slate-200 shadow-sm p-6 sm:p-8 space-y-6">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">
                    Direct Contact Channels
                  </h2>
                  <p className="text-xs text-slate-500 mt-1">
                    Reach the relevant department directly via email.
                  </p>
                </div>

                <div className="space-y-4 text-xs sm:text-sm">
                  {/* General / Support */}
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-start gap-3.5">
                    <div className="w-9 h-9 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center shrink-0 mt-0.5">
                      <Mail className="w-4 h-4" />
                    </div>
                    <div>
                      <span className="font-bold text-slate-900 block">General & Technical Support</span>
                      <a
                        href="mailto:support@sitesecura.com"
                        className="text-sky-600 hover:text-sky-700 font-semibold underline block mt-0.5 text-xs"
                      >
                        support@sitesecura.com
                      </a>
                      <p className="text-[11px] text-slate-500 mt-1">
                        Platform questions, scanner inquiries, and account assistance.
                      </p>
                    </div>
                  </div>

                  {/* Security Reporting */}
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-start gap-3.5">
                    <div className="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0 mt-0.5">
                      <Shield className="w-4 h-4" />
                    </div>
                    <div>
                      <span className="font-bold text-slate-900 block">Security & Vulnerability Disclosure</span>
                      <a
                        href="mailto:security@sitesecura.com"
                        className="text-sky-600 hover:text-sky-700 font-semibold underline block mt-0.5 text-xs"
                      >
                        security@sitesecura.com
                      </a>
                      <p className="text-[11px] text-slate-500 mt-1">
                        Coordinated vulnerability disclosure and security reports. See our{" "}
                        <Link href="/responsible-disclosure" className="text-sky-600 hover:underline">
                          Responsible Disclosure Policy
                        </Link>.
                      </p>
                    </div>
                  </div>

                  {/* Legal & Privacy */}
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-start gap-3.5">
                    <div className="w-9 h-9 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center shrink-0 mt-0.5">
                      <FileText className="w-4 h-4" />
                    </div>
                    <div>
                      <span className="font-bold text-slate-900 block">Legal & Privacy Inquiries</span>
                      <a
                        href="mailto:legal@sitesecura.com"
                        className="text-sky-600 hover:text-sky-700 font-semibold underline block mt-0.5 text-xs"
                      >
                        legal@sitesecura.com
                      </a>
                      <p className="text-[11px] text-slate-500 mt-1">
                        Terms of service, privacy requests, and compliance matters.
                      </p>
                    </div>
                  </div>
                </div>

                {/* Location Card */}
                <div className="pt-4 border-t border-slate-100 flex items-start gap-3 text-xs text-slate-600">
                  <MapPin className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-slate-900 block">Location</strong>
                    <span>SiteSecura / SiteSecura Pvt. Ltd.</span>
                    <span className="block text-slate-500">Indore, Madhya Pradesh, India</span>
                  </div>
                </div>
              </div>

              {/* Helpful Quick Links Card */}
              <div className="p-6 rounded-3xl bg-gradient-to-br from-slate-900 to-slate-950 text-white border border-slate-800 shadow-md space-y-3">
                <span className="text-[11px] font-bold uppercase tracking-wider text-sky-400">
                  SELF-SERVICE RESOURCES
                </span>
                <h3 className="text-base font-bold text-white">
                  Looking for Immediate Answers?
                </h3>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Explore our comprehensive documentation, free standalone security tools, or our newly published cybersecurity glossary.
                </p>
                <div className="pt-2 flex flex-col gap-2 text-xs font-semibold">
                  <Link
                    href="/docs"
                    className="text-sky-400 hover:text-sky-300 inline-flex items-center gap-1.5"
                  >
                    <span>Read Platform Documentation</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                  <Link
                    href="/glossary"
                    className="text-sky-400 hover:text-sky-300 inline-flex items-center gap-1.5"
                  >
                    <span>Browse Cybersecurity Glossary (65+ terms)</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                  <Link
                    href="/pricing"
                    className="text-sky-400 hover:text-sky-300 inline-flex items-center gap-1.5"
                  >
                    <span>Compare Subscription Plans</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </div>
            </div>

            {/* Right Column: Working Contact Form (7 cols) */}
            <div className="lg:col-span-7">
              <div className="bg-white rounded-3xl border border-slate-200 shadow-sm p-6 sm:p-10">
                {sent ? (
                  /* Success State */
                  <div className="text-center py-10 space-y-4">
                    <div className="w-14 h-14 rounded-2xl bg-emerald-50 text-emerald-600 border border-emerald-200 flex items-center justify-center mx-auto shadow-sm">
                      <Check className="w-7 h-7" />
                    </div>
                    <div className="space-y-2">
                      <h3 className="text-xl font-extrabold text-slate-900">
                        Message Received Successfully
                      </h3>
                      <p className="text-sm text-slate-600 max-w-md mx-auto leading-relaxed">
                        Thank you for reaching out, <strong>{name}</strong>. Our team has received your message regarding &quot;{subject}&quot; and will review it shortly at <strong>{email}</strong>.
                      </p>
                    </div>

                    <div className="pt-4 flex justify-center">
                      <button
                        type="button"
                        onClick={handleReset}
                        className="px-6 py-2.5 rounded-xl text-xs font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 transition-colors"
                      >
                        Send Another Message
                      </button>
                    </div>
                  </div>
                ) : (
                  /* Interactive Form */
                  <form onSubmit={handleSubmit} className="space-y-5">
                    <div>
                      <h2 className="text-xl font-bold text-slate-900">
                        Send Us a Message
                      </h2>
                      <p className="text-xs text-slate-500 mt-1">
                        Fill out the form below and we will route your inquiry to the right specialist.
                      </p>
                    </div>

                    {/* Error Banner */}
                    {errorMessage && (
                      <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-start gap-2.5">
                        <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                        <div className="flex-1 leading-relaxed">
                          <span>{errorMessage}</span>
                        </div>
                      </div>
                    )}

                    {/* Name & Email Row */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label htmlFor="contact-name" className="block text-xs font-semibold text-slate-700 mb-1">
                          Full Name <span className="text-red-500">*</span>
                        </label>
                        <input
                          id="contact-name"
                          type="text"
                          required
                          value={name}
                          onChange={(e) => setName(e.target.value)}
                          placeholder="Alex Morgan"
                          className="w-full min-h-[44px] px-3.5 py-2.5 border border-slate-300 rounded-xl text-base sm:text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all"
                        />
                      </div>

                      <div>
                        <label htmlFor="contact-email" className="block text-xs font-semibold text-slate-700 mb-1">
                          Work Email <span className="text-red-500">*</span>
                        </label>
                        <input
                          id="contact-email"
                          type="email"
                          required
                          value={email}
                          onChange={(e) => setEmail(e.target.value)}
                          placeholder="alex@company.com"
                          className="w-full min-h-[44px] px-3.5 py-2.5 border border-slate-300 rounded-xl text-base sm:text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all"
                        />
                      </div>
                    </div>

                    {/* Company & Enquiry Type Row */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label htmlFor="contact-company" className="block text-xs font-semibold text-slate-700 mb-1">
                          Company or Website <span className="text-slate-400 font-normal">(Optional)</span>
                        </label>
                        <input
                          id="contact-company"
                          type="text"
                          value={company}
                          onChange={(e) => setCompany(e.target.value)}
                          placeholder="Example Agency / example.com"
                          className="w-full min-h-[44px] px-3.5 py-2.5 border border-slate-300 rounded-xl text-base sm:text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all"
                        />
                      </div>

                      <div>
                        <label htmlFor="contact-enquiry-type" className="block text-xs font-semibold text-slate-700 mb-1">
                          Enquiry Type <span className="text-red-500">*</span>
                        </label>
                        <div className="relative">
                          <select
                            id="contact-enquiry-type"
                            value={enquiryType}
                            onChange={(e) => setEnquiryType(e.target.value as EnquiryType)}
                            className="w-full min-h-[44px] px-3.5 py-2.5 border border-slate-300 rounded-xl text-base sm:text-sm text-slate-900 bg-white appearance-none focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all pr-8"
                          >
                            {ENQUIRY_TYPES.map((type) => (
                              <option key={type} value={type}>
                                {type}
                              </option>
                            ))}
                          </select>
                          <ChevronDown className="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                        </div>
                      </div>
                    </div>

                    {/* Subject */}
                    <div>
                      <label htmlFor="contact-subject" className="block text-xs font-semibold text-slate-700 mb-1">
                        Subject <span className="text-red-500">*</span>
                      </label>
                      <input
                        id="contact-subject"
                        type="text"
                        required
                        value={subject}
                        onChange={(e) => setSubject(e.target.value)}
                        placeholder="Brief summary of your question or inquiry"
                        className="w-full min-h-[44px] px-3.5 py-2.5 border border-slate-300 rounded-xl text-base sm:text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all"
                      />
                    </div>

                    {/* Message */}
                    <div>
                      <label htmlFor="contact-message" className="block text-xs font-semibold text-slate-700 mb-1">
                        Message <span className="text-red-500">*</span>
                      </label>
                      <textarea
                        id="contact-message"
                        required
                        rows={5}
                        value={message}
                        onChange={(e) => setMessage(e.target.value)}
                        placeholder="Please provide details about how our team can help..."
                        className="w-full px-3.5 py-2.5 border border-slate-300 rounded-xl text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all"
                      />
                    </div>

                    {/* Privacy Policy Checkbox */}
                    <div className="flex items-start gap-2.5 pt-1">
                      <input
                        id="agreeToPolicy"
                        type="checkbox"
                        checked={agreeToPolicy}
                        onChange={(e) => setAgreeToPolicy(e.target.checked)}
                        className="w-4 h-4 mt-0.5 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                      />
                      <label htmlFor="agreeToPolicy" className="text-xs text-slate-600 leading-normal select-none">
                        I acknowledge that SiteSecura will process the information provided in accordance with its{" "}
                        <Link href="/privacy" className="text-sky-600 hover:underline font-medium" target="_blank">
                          Privacy Policy
                        </Link>
                        . <span className="text-red-500">*</span>
                      </label>
                    </div>

                    {/* Submit Button */}
                    <div className="pt-2">
                      <button
                        type="submit"
                        disabled={submitting}
                        className="w-full py-3.5 bg-sky-600 hover:bg-sky-500 disabled:bg-sky-400 text-white font-bold rounded-xl text-sm shadow-md shadow-sky-600/30 transition-all flex items-center justify-center gap-2 cursor-pointer disabled:cursor-not-allowed"
                      >
                        {submitting ? (
                          <>
                            <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                            <span>Sending Message...</span>
                          </>
                        ) : (
                          <>
                            <Send className="w-4 h-4" />
                            <span>Submit Contact Message</span>
                          </>
                        )}
                      </button>
                    </div>

                    {/* Direct Fallback Notice */}
                    <p className="text-[11px] text-slate-400 text-center">
                      Prefer email directly? Write to us at{" "}
                      <a href="mailto:support@sitesecura.com" className="text-slate-600 underline font-semibold">
                        support@sitesecura.com
                      </a>
                    </p>
                  </form>
                )}
              </div>
            </div>
          </div>

          {/* Contact FAQs Section */}
          <section className="bg-white rounded-3xl border border-slate-200 shadow-sm p-8 sm:p-12 space-y-8">
            <div className="max-w-3xl space-y-3">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-600 bg-sky-50 px-3 py-1 rounded-full border border-sky-100">
                COMMON INQUIRIES
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                Frequently Asked Questions About Contacting Us
              </h2>
              <p className="text-sm text-slate-600">
                Quick answers regarding communication, partnerships, and technical support.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2 border-t border-slate-100">
              {CONTACT_FAQS.map((faq) => (
                <div key={faq.question} className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                  <h3 className="font-bold text-slate-900 text-sm sm:text-base flex items-start gap-2">
                    <HelpCircle className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
                    <span>{faq.question}</span>
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed pl-6">
                    {faq.answer}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
