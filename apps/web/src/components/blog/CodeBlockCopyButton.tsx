"use client";

import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

interface CodeBlockCopyButtonProps {
  code: string;
}

export function CodeBlockCopyButton({ code }: CodeBlockCopyButtonProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      if (typeof navigator !== "undefined" && navigator.clipboard) {
        await navigator.clipboard.writeText(code);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }
    } catch {
      // Clipboard write unavailable or rejected
    }
  };

  return (
    <button
      type="button"
      onClick={handleCopy}
      aria-label="Copy code to clipboard"
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium transition-all bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white"
    >
      {copied ? (
        <>
          <Check className="w-3 h-3 text-emerald-400" />
          <span className="text-emerald-400 font-semibold">Copied!</span>
        </>
      ) : (
        <>
          <Copy className="w-3 h-3 text-slate-400" />
          <span>Copy</span>
        </>
      )}
    </button>
  );
}
