"use client";

import React, { useState } from "react";
import { api } from "@/lib/api";
import { trackContentEvent } from "@/lib/analytics";
import { SecurityTxtValidateResponse } from "@/types";
import { SecurityTxtForm } from "./SecurityTxtForm";
import { SecurityTxtResults } from "./SecurityTxtResults";

export function SecurityTxtApp() {
  const [domain, setDomain] = useState<string>("");
  const [results, setResults] = useState<SecurityTxtValidateResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const handleValidate = async () => {
    const trimmed = domain.trim();
    if (!trimmed) return;

    setIsLoading(true);
    setError(null);
    trackContentEvent({
      event_name: "start_free_scan",
      content_type: "tool",
      content_id: "security-txt-checker",
      source: "tool_page",
    });

    try {
      const data = await api.validateSecurityTxt({ domain: trimmed });
      setResults(data);
      trackContentEvent({
        event_name: "complete_free_scan",
        content_type: "tool",
        content_id: "security-txt-checker",
        source: "tool_page",
      });
      trackContentEvent({
        event_name: "view_scan_results",
        content_type: "scan_result",
        content_id: "security-txt-checker",
        source: "tool_page",
      });
    } catch (err: any) {
      console.error("security.txt validation error:", err);
      const errMsg =
        err?.message ||
        "Failed to validate security.txt file. Please check the domain format or try again in a moment.";
      setError(errMsg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleClear = () => {
    setDomain("");
    setResults(null);
    setError(null);
  };

  return (
    <div className="w-full space-y-8">
      {/* Interactive Input Form */}
      <SecurityTxtForm
        domain={domain}
        setDomain={setDomain}
        onSubmit={handleValidate}
        isLoading={isLoading}
        onClear={handleClear}
      />

      {/* Validation Results Display */}
      <SecurityTxtResults
        results={results}
        error={error}
        isLoading={isLoading}
        onRetry={handleValidate}
      />
    </div>
  );
}
