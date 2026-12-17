"use client";

import React from "react";
import { Sun, Moon } from "lucide-react";
import { useTheme } from "./ThemeProvider";

interface ThemeToggleProps {
  className?: string;
  compact?: boolean;
}

export function ThemeToggle({ className = "", compact = false }: ThemeToggleProps) {
  const { theme, toggleTheme, mounted } = useTheme();

  // During SSR / pre-mount hydration, match default dashboard dark theme cleanly
  const isDark = mounted ? theme === "dark" : true;

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      toggleTheme();
    }
  };

  if (compact) {
    return (
      <button
        type="button"
        aria-pressed={isDark}
        aria-label={`Switch dashboard to ${isDark ? "Light" : "Dark"} mode`}
        title={`Switch to ${isDark ? "Light" : "Dark"} mode`}
        onClick={toggleTheme}
        onKeyDown={handleKeyDown}
        className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring,#0969F5)] ${
          isDark
            ? "bg-[var(--dashboard-card-elevated,#142238)] hover:bg-[var(--dashboard-card-hover,#192B43)] text-[#5DD8F5] border-[var(--dashboard-border,#26364B)] hover:border-[var(--dashboard-border-strong,#344963)]"
            : "bg-[var(--dashboard-input,#F8FAFC)] hover:bg-[var(--dashboard-card-hover,#EEF4FF)] text-amber-600 border-[var(--dashboard-border,#DCE5F2)] hover:border-[var(--dashboard-border-strong,#C6D4E6)]"
        } ${className}`}
      >
        {isDark ? (
          <Moon className="w-4 h-4" aria-hidden="true" />
        ) : (
          <Sun className="w-4 h-4" aria-hidden="true" />
        )}
      </button>
    );
  }

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label={`Switch dashboard to ${isDark ? "Light" : "Dark"} mode`}
      title={`Switch to ${isDark ? "Light" : "Dark"} mode`}
      onClick={toggleTheme}
      onKeyDown={handleKeyDown}
      className={`w-full group flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs font-semibold transition-all duration-150 motion-reduce:transition-none cursor-pointer border select-none outline-none focus-visible:ring-2 focus-visible:ring-[#0969F5] focus-visible:ring-offset-1 ${
        isDark
          ? "bg-[var(--dashboard-card-elevated,#142238)] hover:bg-[var(--dashboard-card-hover,#192B43)] text-[var(--dashboard-text-primary,#F4F7FC)] border-[var(--dashboard-border,#26364B)] hover:border-[var(--dashboard-border-strong,#344963)] focus-visible:ring-offset-[#08111F]"
          : "bg-[var(--dashboard-input,#F8FAFC)] hover:bg-[var(--dashboard-card-hover,#EEF4FF)] text-[var(--dashboard-text-primary,#101828)] border-[var(--dashboard-border,#DCE5F2)] hover:border-[var(--dashboard-border-strong,#C6D4E6)] focus-visible:ring-offset-white"
      } ${className}`}
    >
      {/* Icon + Label */}
      <div className="flex items-center gap-2.5">
        <div
          className={`w-6 h-6 rounded-lg flex items-center justify-center transition-colors motion-reduce:transition-none ${
            isDark
              ? "bg-[#19B9E8]/15 text-[#5DD8F5] border border-[#19B9E8]/25"
              : "bg-amber-500/15 text-amber-600 border border-amber-500/25"
          }`}
        >
          {isDark ? (
            <Moon className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <Sun className="w-3.5 h-3.5" aria-hidden="true" />
          )}
        </div>
        <span className="font-semibold tracking-tight text-xs">
          {isDark ? "Dark mode" : "Light mode"}
        </span>
      </div>

      {/* Pill Switch Track & Knob */}
      <div
        className={`w-9 h-5 rounded-full p-0.5 transition-colors motion-reduce:transition-none relative flex items-center ${
          isDark ? "bg-[#0969F5]" : "bg-slate-300"
        }`}
        aria-hidden="true"
      >
        <div
          className={`w-4 h-4 rounded-full bg-white shadow-xs transform transition-transform duration-200 ease-out motion-reduce:transition-none ${
            isDark ? "translate-x-4" : "translate-x-0"
          }`}
        />
      </div>
    </button>
  );
}

export default ThemeToggle;
