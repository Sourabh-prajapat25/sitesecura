"use client";

import React, { createContext, useContext, useState, useCallback, useMemo } from "react";
import { CheckCircle2, AlertCircle, AlertTriangle, Info, Loader2, X } from "lucide-react";

export type ToastVariant = "success" | "error" | "warning" | "info" | "loading";

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  variant?: ToastVariant;
  duration?: number;
}

interface ToastContextType {
  toast: {
    (options: { title: string; description?: string; variant?: ToastVariant; duration?: number }): string;
    success: (title: string, description?: string) => string;
    error: (title: string, description?: string) => string;
    warning: (title: string, description?: string) => string;
    info: (title: string, description?: string) => string;
    loading: (title: string, description?: string) => string;
    dismiss: (id: string) => void;
  };
}

const ToastContext = createContext<ToastContextType | undefined>(undefined);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    ({
      title,
      description,
      variant = "info",
      duration,
    }: {
      title: string;
      description?: string;
      variant?: ToastVariant;
      duration?: number;
    }) => {
      const id = `toast-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`;
      const effectiveDuration =
        duration !== undefined
          ? duration
          : variant === "error"
          ? 7000
          : variant === "loading"
          ? 0
          : 5000;

      const newToast: ToastItem = {
        id,
        title,
        description,
        variant,
        duration: effectiveDuration,
      };

      setToasts((prev) => [...prev.slice(-4), newToast]); // Keep up to 5 toasts

      if (effectiveDuration > 0) {
        setTimeout(() => {
          dismiss(id);
        }, effectiveDuration);
      }

      return id;
    },
    [dismiss]
  );

  const toastMethods = useMemo(() => {
    const fn = (opts: { title: string; description?: string; variant?: ToastVariant; duration?: number }) =>
      addToast(opts);

    fn.success = (title: string, description?: string) => addToast({ title, description, variant: "success" });
    fn.error = (title: string, description?: string) => addToast({ title, description, variant: "error" });
    fn.warning = (title: string, description?: string) => addToast({ title, description, variant: "warning" });
    fn.info = (title: string, description?: string) => addToast({ title, description, variant: "info" });
    fn.loading = (title: string, description?: string) => addToast({ title, description, variant: "loading" });
    fn.dismiss = dismiss;

    return fn;
  }, [addToast, dismiss]);

  return (
    <ToastContext.Provider value={{ toast: toastMethods }}>
      {children}
      {/* Toast Render Portal */}
      <div
        aria-live="polite"
        aria-atomic="true"
        className="fixed bottom-4 inset-x-4 sm:inset-x-auto sm:right-4 z-50 flex flex-col gap-2.5 sm:max-w-sm sm:w-full pointer-events-none"
      >
        {toasts.map((t) => {
          const isError = t.variant === "error";
          const isSuccess = t.variant === "success";
          const isWarning = t.variant === "warning";
          const isLoading = t.variant === "loading";

          return (
            <div
              key={t.id}
              role={isError ? "alert" : "status"}
              className={`pointer-events-auto flex items-start gap-3 p-4 rounded-xl border shadow-xl backdrop-blur-md transition-all animate-in fade-in slide-in-from-bottom-2 duration-200 ${
                isError
                  ? "bg-slate-900/95 border-rose-500/40 text-white"
                  : isSuccess
                  ? "bg-slate-900/95 border-emerald-500/40 text-white"
                  : isWarning
                  ? "bg-slate-900/95 border-amber-500/40 text-white"
                  : isLoading
                  ? "bg-slate-900/95 border-sky-500/40 text-white"
                  : "bg-slate-900/95 border-slate-700 text-white"
              }`}
            >
              <div className="shrink-0 mt-0.5">
                {isSuccess && <CheckCircle2 className="w-5 h-5 text-emerald-400" />}
                {isError && <AlertCircle className="w-5 h-5 text-rose-400" />}
                {isWarning && <AlertTriangle className="w-5 h-5 text-amber-400" />}
                {isLoading && <Loader2 className="w-5 h-5 text-sky-400 animate-spin" />}
                {!isSuccess && !isError && !isWarning && !isLoading && (
                  <Info className="w-5 h-5 text-sky-400" />
                )}
              </div>

              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold tracking-tight text-white leading-snug">{t.title}</p>
                {t.description && (
                  <p className="text-xs text-slate-300 mt-0.5 leading-relaxed break-words">{t.description}</p>
                )}
              </div>

              <button
                type="button"
                onClick={() => dismiss(t.id)}
                aria-label="Dismiss notification"
                className="shrink-0 p-1 -mr-1 -mt-1 text-slate-400 hover:text-white rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-sky-500 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return context;
}
