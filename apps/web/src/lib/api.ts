import { getFirebaseIdToken } from "./auth";
import {
  Scan,
  Website,
  UserProfile,
  NotificationPreferences,
  NotificationPreferencesResponse,
  Organization,
  AlertItem,
  AlertSummaryResponse,
  AlertMarkAllReadResponse,
  AlertOverviewResponse,
  AlertDetailResponse,
  AlertBulkStatusResponse,
  ReportsOverviewResponse,
  ReportDetailResponse,
  ReportPortfolioItem,
  GlobalSearchResponse,
  DashboardOverviewResponse,
  MonitoringOverviewResponse,
  AdminDashboardStats,
  AdminSystemHealth,
  SubscriptionInfo,
  AuthResponse,
  SubscriptionPlan,
  MonitoringConfig,
  Resource,
  ResourceListResponse,
  ResourceSitemapItem,
  NewsletterSubscriber,
  ContentAnalyticsEventCreate,
  ContentAnalyticsSummary,
  BadgeEligibilityResult,
  WebsiteBadgeStatus,
  SecurityVerificationResponse,
  BadgeRevocationResponse,
  BadgePolicy,
  BadgePolicyUpdateInput,
  OnboardingStatusResponse,
  SessionStatusResponse,
  CheckoutSessionResponse,
  BillingPlansCatalogResponse,
  VerifyPaymentPayload,
  VerifyPaymentResult,
  PaymentTransactionItem,
  PaymentHistoryResponse,
  DnsLookupRequest,
  DnsLookupResponse,
  HttpStatusCheckRequest,
  HttpStatusCheckResponse,
  SecurityTxtValidateRequest,
  SecurityTxtValidateResponse,
  RobotsSitemapCheckRequest,
  RobotsSitemapCheckResponse,
  CspPolicyAnalyzeRequest,
  CspPolicyAnalyzeResponse,
  BulkImportResponse,
  AiAdvisoryRole,
  AiChatOutput,
  AiChatTurn,
  AiExplainMode,
  AiResponseEnvelope,
  AiStatusResponse,
  AiUsageResponse,
  ExplainFindingOutput,
  FixGuideOutput,
  SecurityPlanOutput,
  SecuritySummaryOutput,
  PartnerApplicationCreateRequest,
  PartnerApplicationResponse,
  AdminPartnerApplicationStats,
  AdminPartnerApplicationListResponse,
  AdminPartnerApplicationDetail,
  AdminPartnerStatusUpdateResponse,
  AdminPartnerInviteActionResponse,
  PartnerApplicationStatus,
  PartnerInvitationValidateResponse,
  PartnerInvitationAcceptResponse,
  PartnerMeResponse,
  PartnerDashboardResponse,
  PartnerProfileResponse,
  PartnerReferralCreateRequest,
  PartnerReferralCreateResponse,
  PartnerReferralListResponse,
  PartnerReferralDetail,
  PartnerReferralActionResponse,
  CustomerReferralValidateResponse,
  CustomerEligibleOrganizationsResponse,
  CustomerReferralConfirmResponse,
  CustomerReferralDeclineResponse,
  AdminPartnerReferralListResponse,
  AdminPartnerReferralStats,
  AdminPartnerReferralDetail,
  AdminPartnerReferralStatusUpdateResponse,
  AdminSubscriptionOverviewResponse,
  AdminSubscriptionDirectoryResponse,
  AdminSubscriptionDetailResponse,
  AdminSubscriptionActionResponse,
} from "@/types";
import {
  AiApiError,
  normalizeAiEnvelope,
  normalizeChatOutput,
  normalizeExplainOutput,
  normalizeFixGuideOutput,
  normalizeSecurityPlanOutput,
  normalizeSecuritySummaryOutput,
  normalizeTargetEnvInput,
  parseAiApiError,
} from "@/lib/aiAdvisor";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

/**
 * Resolves the API base URL safely across both browser requests and Next.js SSR / Route Handlers.
 * In Docker production builds, NEXT_PUBLIC_API_URL is "/api/v1" (proxied via Nginx), while
 * SSR containers receive INTERNAL_API_URL="http://api:8000/api/v1". Using a relative URL on the
 * server would fail Node fetch(), so server-side calls prefer INTERNAL_API_URL first.
 */
export function getRequestApiBase(): string {
  const browserBase = API_BASE.trim().replace(/\/+$/, "");
  if (typeof window !== "undefined") {
    return browserBase;
  }

  const internalBase = (process.env.INTERNAL_API_URL || "").trim();
  if (internalBase) {
    return internalBase.replace(/\/+$/, "");
  }

  if (browserBase.startsWith("http://") || browserBase.startsWith("https://")) {
    return browserBase;
  }

  return "http://127.0.0.1:8000/api/v1";
}

/**
 * Resolves a full asset or logo URL from a relative path or storage reference,
 * correctly handling backend origin and preventing double `/api/v1` path prefixes.
 */
export function resolveAssetUrl(path?: string | null): string | null {
  if (!path) return null;
  const trimmed = path.trim();
  if (!trimmed) return null;

  // Already absolute or browser protocol
  if (
    trimmed.startsWith("http://") ||
    trimmed.startsWith("https://") ||
    trimmed.startsWith("data:") ||
    trimmed.startsWith("blob:")
  ) {
    return trimmed;
  }

  // Determine active API base and root origin
  const rawBase = (process.env.NEXT_PUBLIC_API_URL || API_BASE || "http://127.0.0.1:8000/api/v1").trim();
  const apiBase = rawBase.replace(/\/+$/, "");

  // Separate backend origin (stripping /api/v1 if present at end of apiBase)
  const backendOrigin = apiBase.replace(/\/api\/v1\/?$/, "");

  // Ensure leading slash on relative path
  const cleanPath = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;

  // If the path itself already includes /api/v1 (like /api/v1/agency/white-label/logo/...),
  // prepend backend origin instead of apiBase to avoid duplicate /api/v1/api/v1/...
  if (cleanPath.startsWith("/api/v1")) {
    return backendOrigin ? `${backendOrigin}${cleanPath}` : cleanPath;
  }

  return `${apiBase}${cleanPath}`;
}

export class ApiHttpError extends Error {
  readonly status: number;
  readonly body: unknown;
  readonly retryAfterHeader: string | null;

  constructor(message: string, status: number, body: unknown, retryAfterHeader: string | null = null) {
    super(message);
    this.name = "ApiHttpError";
    this.status = status;
    this.body = body;
    this.retryAfterHeader = retryAfterHeader;
  }
}

/**
 * Obtains the active Firebase ID token for authenticated API requests.
 * Reliably waits for Firebase session initialization if called during page load.
 */
export async function getAuthToken(forceRefresh = false): Promise<string | null> {
  const fbToken = await getFirebaseIdToken(forceRefresh);
  if (fbToken) return fbToken;

  // Development bypass token fallback for offline local testing
  if (typeof window !== "undefined" && process.env.NODE_ENV !== "production") {
    const devToken = localStorage.getItem("scanly_dev_token");
    if (devToken) return devToken;
  }
  return null;
}

/**
 * Robust fetch wrapper for protected API endpoints.
 * Enforces Authorization: Bearer <Firebase ID token> and handles automatic 1-time token refresh on 401.
 */
async function fetchWithAuth(
  endpoint: string,
  options: RequestInit = {},
  isRetry: boolean = false
): Promise<any> {
  const token = await getAuthToken(isRetry);
  if (!token) {
    throw new ApiHttpError(
      "Authentication required. Please sign in to access this feature.",
      401,
      { error: { code: "AUTH_REQUIRED", message: "Authentication required." } }
    );
  }

  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
    Authorization: `Bearer ${token}`,
  };

  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  let response: Response;
  const requestBase = getRequestApiBase();
  try {
    response = await fetch(`${requestBase}${endpoint}`, {
      ...options,
      headers,
    });
  } catch (networkErr: any) {
    if (networkErr?.name === "AbortError") {
      const abortErr = new Error("Request was cancelled.");
      abortErr.name = "AbortError";
      throw abortErr;
    }
    const targetUrl = requestBase.replace("/api/v1", "");
    throw new Error(
      `Unable to connect to the SiteSecura API server. Please ensure the backend is running on ${targetUrl}.`
    );
  }

  // If 401 and this is the first attempt, try refreshing token once
  if (response.status === 401 && !isRetry) {
    const freshToken = await getAuthToken(true);
    if (freshToken && freshToken !== token) {
      return await fetchWithAuth(endpoint, options, true);
    }
  }

  if (!response.ok) {
    let errorData: any = {};
    try {
      errorData = await response.json();
    } catch {
      errorData = { error: { message: response.statusText } };
    }

    const retryAfterHeader = response.headers?.get?.("Retry-After") ?? null;
    const serverMessage =
      errorData?.error?.message ||
      errorData?.detail?.error?.message ||
      errorData?.detail?.message ||
      (typeof errorData?.detail === "string" ? errorData.detail : null);

    if (response.status === 429) {
      throw new ApiHttpError(
        serverMessage ||
          "Rate limit exceeded (maximum 3 free scans per 24 hours for anonymous visitors). Please create a free account or upgrade for more scans.",
        429,
        errorData,
        retryAfterHeader
      );
    }

    if (response.status === 500) {
      throw new ApiHttpError(
        serverMessage ||
          "A server error occurred while processing the request. Please try again in a moment.",
        500,
        errorData,
        retryAfterHeader
      );
    }

    const message =
      serverMessage ||
      errorData?.error ||
      `Request failed with status ${response.status}`;

    throw new ApiHttpError(
      typeof message === "string" ? message : JSON.stringify(message),
      response.status,
      errorData,
      retryAfterHeader
    );
  }

  if (response.status === 204) return null;
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    throw new ApiHttpError("Received malformed JSON response from server.", response.status, null);
  }
}

async function fetchAiWithAuth<T>(
  endpoint: string,
  options: RequestInit = {},
  validator?: (raw: unknown) => T
): Promise<T> {
  try {
    const raw = await fetchWithAuth(endpoint, options);
    return validator ? validator(raw) : (raw as T);
  } catch (err: unknown) {
    if (err instanceof AiApiError) {
      throw err;
    }
    if (err instanceof ApiHttpError) {
      throw new AiApiError(
        parseAiApiError({
          status: err.status,
          body: err.body,
          retryAfterHeader: err.retryAfterHeader,
          fallbackMessage: err.message,
        })
      );
    }
    throw new AiApiError(parseAiApiError({ networkError: err }));
  }
}

/**
 * Fetch options for public CMS endpoints supporting Next.js ISR and cache tags.
 */
export interface FetchPublicCmsOptions extends RequestInit {
  next?: {
    revalidate?: number | false;
    tags?: string[];
  };
}

/**
 * Unauthenticated fetch wrapper for public CMS routes.
 * Avoids client-side Firebase token lookup so Next.js Server Components can cache and revalidate safely.
 */
async function fetchPublicCms(
  endpoint: string,
  options: FetchPublicCmsOptions = {}
): Promise<any> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  const fetchInit: RequestInit & {
    next?: { revalidate?: number | false; tags?: string[] };
  } = {
    ...options,
    headers,
  };

  if (options.cache === "no-store") {
    delete fetchInit.next;
  } else if (!fetchInit.next) {
    fetchInit.next = { revalidate: 300, tags: ["blog"] };
  }

  let response: Response;
  const requestBase = getRequestApiBase();
  try {
    response = await fetch(`${requestBase}${endpoint}`, fetchInit);
  } catch (networkErr: any) {
    if (networkErr?.name === "AbortError") {
      throw new Error("Request was cancelled.");
    }
    const targetUrl = requestBase.replace("/api/v1", "");
    throw new Error(
      `Unable to connect to the SiteSecura API server. Please ensure the backend is running on ${targetUrl}.`
    );
  }

  if (!response.ok) {
    let errorData: any = {};
    try {
      errorData = await response.json();
    } catch {
      errorData = { error: { message: response.statusText } };
    }

    const serverMessage =
      errorData?.error?.message ||
      errorData?.detail?.error?.message ||
      errorData?.detail?.message ||
      (typeof errorData?.detail === "string" ? errorData.detail : null);

    const message =
      serverMessage ||
      errorData?.error ||
      `Request failed with status ${response.status}`;

    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }

  if (response.status === 204) return null;
  return await response.json();
}

/**
 * Fetch wrapper for public/optional-auth endpoints (such as public scanner and report polling).
 */
async function fetchPublic(endpoint: string, options: RequestInit = {}): Promise<any> {
  const token = await getAuthToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let response: Response;
  const requestBase = getRequestApiBase();
  try {
    response = await fetch(`${requestBase}${endpoint}`, {
      ...options,
      headers,
    });
  } catch (networkErr: any) {
    if (networkErr?.name === "AbortError") {
      throw new Error("Request was cancelled.");
    }
    const targetUrl = requestBase.replace("/api/v1", "");
    throw new Error(
      `Unable to connect to the SiteSecura API server. Please ensure the backend is running on ${targetUrl}.`
    );
  }

  if (!response.ok) {
    let errorData: any = {};
    try {
      errorData = await response.json();
    } catch {
      errorData = { error: { message: response.statusText } };
    }

    const serverMessage =
      errorData?.error?.message ||
      errorData?.detail?.error?.message ||
      errorData?.detail?.message ||
      (typeof errorData?.detail === "string" ? errorData.detail : null);

    const message =
      serverMessage ||
      errorData?.error ||
      `Request failed with status ${response.status}`;

    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }

  if (response.status === 204) return null;
  return await response.json();
}

export const api = {
  // Scans (Public / Optional Auth)
  startScan: async (domain: string, websiteId?: string): Promise<Scan> => {
    return fetchPublic("/scans", {
      method: "POST",
      body: JSON.stringify({ domain, website_id: websiteId || undefined }),
    });
  },

  getScan: async (scanId: string): Promise<Scan> => {
    return fetchPublic(`/scans/${scanId}`);
  },

  getScanStatus: async (
    scanId: string
  ): Promise<{ id: string; status: string; score?: number; risk_level?: string; error_message?: string }> => {
    return fetchPublic(`/scans/${scanId}/status`);
  },

  getPublicScanResults: async (scanId: string): Promise<Scan> => {
    return fetchPublic(`/scans/${scanId}/results`);
  },

  getScanPdfUrl: (scanId?: string): string => {
    return scanId ? `${API_BASE}/scans/${scanId}/pdf` : "#";
  },

  /**
   * Standalone DNS Lookup Tool: queries DNS records for a domain without full perimeter scan.
   */
  dnsLookup: async (payload: DnsLookupRequest): Promise<DnsLookupResponse> => {
    return fetchPublic("/tools/dns-lookup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Standalone HTTP Status & Redirect Checker:
   * Inspects HTTP response status and follows redirect chains hop-by-hop.
   */
  checkHttpStatus: async (payload: HttpStatusCheckRequest): Promise<HttpStatusCheckResponse> => {
    return fetchPublic("/tools/http-status-check", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Standalone security.txt Validator:
   * Validates security disclosure files strictly according to RFC 9116.
   */
  validateSecurityTxt: async (payload: SecurityTxtValidateRequest): Promise<SecurityTxtValidateResponse> => {
    return fetchPublic("/tools/security-txt-validate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Standalone Robots.txt & Sitemap Checker:
   * Fetches and parses robots.txt (RFC 9309) and discovers/validates sitemaps.
   */
  checkRobotsSitemap: async (payload: RobotsSitemapCheckRequest): Promise<RobotsSitemapCheckResponse> => {
    return fetchPublic("/tools/robots-sitemap-check", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Standalone CSP Policy Analyzer:
   * Analyzes pasted Content-Security-Policy or inspects headers from public website.
   */
  analyzeCspPolicy: async (payload: CspPolicyAnalyzeRequest): Promise<CspPolicyAnalyzeResponse> => {
    return fetchPublic("/tools/csp-policy-analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Authenticated PDF download flow for protected security reports.
   * Sends Authorization: Bearer <token>, verifies MIME type and %PDF- signature,
   * extracts the sanitized server filename, and triggers native browser file save.
   */
  downloadPdfFromEndpoint: async (endpointPath: string, domain?: string): Promise<void> => {
    const token = await getAuthToken();
    if (!token) {
      throw new Error("Authentication required to download PDF report. Please sign in.");
    }

    let response: Response;
    try {
      response = await fetch(`${API_BASE}${endpointPath}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
    } catch {
      throw new Error(
        "Unable to connect to the SiteSecura API server. Please ensure the backend is running."
      );
    }

    if (!response.ok) {
      let errorMsg = "Failed to download PDF report.";
      try {
        const errorData = await response.json();
        errorMsg =
          errorData?.error?.message ||
          errorData?.detail?.error?.message ||
          errorData?.detail?.message ||
          (typeof errorData?.detail === "string" ? errorData.detail : null) ||
          errorData?.error ||
          errorMsg;
      } catch {
        if (response.status === 401) {
          errorMsg = "Authentication expired. Please sign in again to download the report.";
        } else if (response.status === 403) {
          errorMsg = "Your current plan does not permit downloading this report. Please upgrade.";
        } else if (response.status === 404) {
          errorMsg = "PDF report not found or you are not authorized to view it.";
        } else if (response.status === 429) {
          errorMsg = "PDF download rate limit exceeded. Please wait a moment before trying again.";
        } else if (response.status === 500) {
          errorMsg = "Server error while generating the PDF. Please try again in a few moments.";
        }
      }
      throw new Error(errorMsg);
    }

    const contentType = (response.headers.get("content-type") || "").toLowerCase();
    if (contentType && !contentType.includes("application/pdf") && !contentType.includes("octet-stream")) {
      throw new Error("Server returned an unexpected non-PDF response.");
    }

    const blob = await response.blob();
    if (!blob || blob.size === 0) {
      throw new Error("Downloaded PDF file was empty.");
    }

    const signature = await blob.slice(0, 5).text();
    if (signature !== "%PDF-") {
      throw new Error("Downloaded file is not a valid PDF document.");
    }

    const disposition = response.headers.get("Content-Disposition");
    let filename = "";
    if (disposition) {
      const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      if (match && match[1]) {
        filename = match[1].replace(/['"]/g, "").trim();
      }
    }
    if (!filename) {
      const cleanDomain = (domain || "Target")
        .replace(/^https?:\/\//i, "")
        .split("/")[0]
        .split("?")[0]
        .split("#")[0]
        .split(":")[0]
        .replace(/[^a-zA-Z0-9_.-]/g, "-")
        .replace(/[-_]{2,}/g, "-")
        .replace(/^[-_.]+|[-_.]+$/g, "")
        .slice(0, 80);
      const dateStr = new Date().toISOString().split("T")[0];
      filename = `SiteSecura-Security-Report-${cleanDomain || "Target"}-${dateStr}.pdf`;
    }

    const blobUrl = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => window.URL.revokeObjectURL(blobUrl), 1000);
  },

  downloadScanPdf: async (scanId: string, domain?: string): Promise<void> => {
    return api.downloadPdfFromEndpoint(`/scans/${encodeURIComponent(scanId)}/pdf`, domain);
  },

  downloadWebsitePdf: async (websiteId: string, domain?: string): Promise<void> => {
    return api.downloadPdfFromEndpoint(`/websites/${encodeURIComponent(websiteId)}/pdf`, domain);
  },

  downloadReportPdf: async (reportId: string, domain?: string): Promise<void> => {
    return api.downloadPdfFromEndpoint(`/reports/${encodeURIComponent(reportId)}/pdf`, domain);
  },

  // Security Reports Workspace (Protected)
  getReportsOverview: async (
    params: {
      search?: string;
      status?: string;
      date_range?: string;
      website_id?: string;
      sort?: string;
      page?: number;
      page_size?: number;
    } = {},
    signal?: AbortSignal
  ): Promise<ReportsOverviewResponse> => {
    const query = new URLSearchParams();
    if (params.search) query.set("q", params.search);
    if (params.status) query.set("status", params.status);
    if (params.date_range) query.set("date_range", params.date_range);
    if (params.website_id) query.set("website_id", params.website_id);
    if (params.sort) query.set("sort", params.sort);
    if (params.page !== undefined) query.set("page", String(params.page));
    if (params.page_size !== undefined) query.set("page_size", String(params.page_size));
    const qs = query.toString();
    return fetchWithAuth(`/reports/overview${qs ? `?${qs}` : ""}`, { signal });
  },

  getReportDetail: async (reportId: string, signal?: AbortSignal): Promise<ReportDetailResponse> => {
    return fetchWithAuth(`/reports/${encodeURIComponent(reportId)}`, { signal });
  },

  generateReport: async (scanId: string): Promise<ReportPortfolioItem> => {
    return fetchWithAuth("/reports/generate", {
      method: "POST",
      body: JSON.stringify({ scan_id: scanId }),
    });
  },

  // Auth & Profile (Protected)
  getCurrentUser: async (): Promise<AuthResponse> => {
    return fetchWithAuth("/auth/me");
  },

  syncUser: async (): Promise<AuthResponse> => {
    return fetchWithAuth("/auth/sync", { method: "POST" });
  },

  updateProfile: async (payload: {
    name?: string;
    organization_name?: string;
  }): Promise<{
    status: string;
    user: UserProfile;
    organization: Organization;
    plan: SubscriptionPlan;
    membership_role?: import("@/types").WorkspaceMembershipRole | null;
  }> => {
    return fetchWithAuth("/auth/profile", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  getNotificationPreferences: async (): Promise<NotificationPreferencesResponse> => {
    return fetchWithAuth("/auth/preferences");
  },

  updateNotificationPreferences: async (
    prefs: Partial<NotificationPreferences>,
  ): Promise<NotificationPreferencesResponse> => {
    return fetchWithAuth("/auth/preferences", {
      method: "PATCH",
      body: JSON.stringify(prefs),
    });
  },

  // Websites (Protected)
  getWebsites: async (): Promise<Website[]> => {
    return fetchWithAuth("/websites");
  },

  getWebsite: async (id: string): Promise<Website> => {
    return fetchWithAuth(`/websites/${id}`);
  },

  createWebsite: async (data: {
    domain: string;
    name?: string;
    monitoring_enabled?: boolean;
    monitoring_frequency?: string;
  }): Promise<Website> => {
    return fetchWithAuth("/websites", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateWebsite: async (id: string, data: Partial<Website>): Promise<Website> => {
    return fetchWithAuth(`/websites/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteWebsite: async (id: string): Promise<void> => {
    return fetchWithAuth(`/websites/${id}`, { method: "DELETE" });
  },

  bulkImportWebsites: async (file: File): Promise<BulkImportResponse> => {
    const formData = new FormData();
    formData.append("file", file);
    return fetchWithAuth("/websites/bulk-import", {
      method: "POST",
      body: formData,
    });
  },

  exportWebsitesCsv: async (): Promise<Blob> => {
    const token = await getAuthToken();
    if (!token) throw new Error("Authentication required to export website portfolio.");
    const res = await fetch(`${API_BASE}/websites/export`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) {
      const errData = await res.json().catch(() => null);
      throw new Error(errData?.detail?.error?.message || errData?.detail || "Failed to export websites CSV.");
    }
    return res.blob();
  },

  triggerWebsiteScan: async (id: string): Promise<Scan> => {
    return fetchWithAuth(`/websites/${id}/scan`, { method: "POST" });
  },

  triggerWebsiteDeepScan: async (id: string): Promise<Scan> => {
    return fetchWithAuth(`/websites/${id}/deep-scan`, { method: "POST" });
  },

  getWebsiteDeepScan: async (websiteId: string, scanId: string): Promise<Scan> => {
    return fetchWithAuth(`/websites/${websiteId}/deep-scans/${scanId}`);
  },

  getWebsiteScans: async (id: string): Promise<Scan[]> => {
    return fetchWithAuth(`/websites/${id}/scans`);
  },

  // Website Monitoring (Protected)
  getWebsiteMonitoring: async (websiteId: string): Promise<MonitoringConfig> => {
    return fetchWithAuth(`/websites/${websiteId}/monitoring`);
  },

  enableWebsiteMonitoring: async (
    websiteId: string,
    frequency: "weekly" | "daily" = "weekly"
  ): Promise<MonitoringConfig> => {
    return fetchWithAuth(`/websites/${websiteId}/monitoring`, {
      method: "POST",
      body: JSON.stringify({ frequency }),
    });
  },

  updateWebsiteMonitoring: async (
    websiteId: string,
    data: { frequency?: "weekly" | "daily"; is_active?: boolean }
  ): Promise<MonitoringConfig> => {
    return fetchWithAuth(`/websites/${websiteId}/monitoring`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  disableWebsiteMonitoring: async (websiteId: string): Promise<void> => {
    return fetchWithAuth(`/websites/${websiteId}/monitoring`, {
      method: "DELETE",
    });
  },

  getWebsiteIncidents: async (
    websiteId: string,
    limit: number = 20,
    offset: number = 0
  ): Promise<import("@/types").MonitoringIncident[]> => {
    return fetchWithAuth(`/websites/${websiteId}/incidents?limit=${limit}&offset=${offset}`);
  },

  // Verified Badge (Protected)
  getBadgeEligibility: async (websiteId: string): Promise<BadgeEligibilityResult> => {
    return fetchWithAuth(`/websites/${websiteId}/badge/eligibility`);
  },

  getBadgeStatus: async (websiteId: string): Promise<WebsiteBadgeStatus> => {
    return fetchWithAuth(`/websites/${websiteId}/badge`);
  },

  verifyBadge: async (websiteId: string): Promise<SecurityVerificationResponse> => {
    return fetchWithAuth(`/websites/${websiteId}/badge/verify`, {
      method: "POST",
    });
  },

  revokeBadge: async (websiteId: string): Promise<BadgeRevocationResponse> => {
    return fetchWithAuth(`/websites/${websiteId}/badge`, {
      method: "DELETE",
    });
  },

  // Admin Security Badge Policy (Protected Admin)
  getAdminBadgePolicy: async (): Promise<BadgePolicy> => {
    return fetchWithAuth("/admin/badges/policy");
  },

  updateAdminBadgePolicy: async (data: BadgePolicyUpdateInput): Promise<BadgePolicy> => {
    return fetchWithAuth("/admin/badges/policy", {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  listAdminBadgePolicies: async (): Promise<BadgePolicy[]> => {
    return fetchWithAuth("/admin/badges/policies");
  },


  // Monitoring Management Workspace Overview (Protected)
  getMonitoringOverview: async (signal?: AbortSignal): Promise<MonitoringOverviewResponse> => {
    return fetchWithAuth("/monitoring/overview", { signal });
  },

  // Alerts (Protected)
  getAlerts: async (): Promise<AlertItem[]> => {
    return fetchWithAuth("/alerts");
  },

  getAlertsOverview: async (
    params: {
      search?: string;
      status?: string;
      severity?: string;
      website_id?: string;
      sort?: string;
      page?: number;
      page_size?: number;
    } = {},
    signal?: AbortSignal
  ): Promise<AlertOverviewResponse> => {
    const query = new URLSearchParams();
    if (params.search) query.set("q", params.search);
    if (params.status) query.set("status", params.status);
    if (params.severity) query.set("severity", params.severity);
    if (params.website_id) query.set("website_id", params.website_id);
    if (params.sort) query.set("sort", params.sort);
    if (params.page !== undefined) query.set("page", String(params.page));
    if (params.page_size !== undefined) query.set("page_size", String(params.page_size));
    const qs = query.toString();
    return fetchWithAuth(`/alerts/overview${qs ? `?${qs}` : ""}`, { signal });
  },

  getAlertDetail: async (id: string, signal?: AbortSignal): Promise<AlertDetailResponse> => {
    return fetchWithAuth(`/alerts/${encodeURIComponent(id)}`, { signal });
  },

  getAlertsSummary: async (limit: number = 15, signal?: AbortSignal): Promise<AlertSummaryResponse> => {
    return fetchWithAuth(`/alerts/summary?limit=${encodeURIComponent(String(limit))}`, {
      signal,
    });
  },

  updateAlertStatus: async (
    id: string,
    status: "unread" | "read" | "dismissed"
  ): Promise<AlertItem> => {
    return fetchWithAuth(`/alerts/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
  },

  bulkUpdateAlertStatus: async (
    alertIds: string[],
    status: "unread" | "read" | "dismissed"
  ): Promise<AlertBulkStatusResponse> => {
    return fetchWithAuth("/alerts/bulk-status", {
      method: "POST",
      body: JSON.stringify({ alert_ids: alertIds, status }),
    });
  },

  markAllAlertsRead: async (): Promise<AlertMarkAllReadResponse> => {
    return fetchWithAuth("/alerts/mark-all-read", {
      method: "POST",
    });
  },

  // Global Dashboard Search (Protected)
  searchDashboard: async (
    query: string,
    limit: number = 5,
    signal?: AbortSignal
  ): Promise<GlobalSearchResponse> => {
    const params = new URLSearchParams({
      q: query,
      limit: String(limit),
    });
    return fetchWithAuth(`/search?${params.toString()}`, {
      signal,
    });
  },

  // Security Overview Dashboard Aggregation (Protected)
  getDashboardOverview: async (
    days: number = 30,
    signal?: AbortSignal
  ): Promise<DashboardOverviewResponse> => {
    return fetchWithAuth(`/dashboard/overview?days=${encodeURIComponent(String(days))}`, {
      signal,
    });
  },

  // Billing (Protected)
  getBilling: async (): Promise<SubscriptionInfo> => {
    return fetchWithAuth("/billing");
  },

  getBillingPlans: async (
    currency: "inr" | "usd" = "inr"
  ): Promise<BillingPlansCatalogResponse> => {
    return fetchWithAuth(`/billing/plans?currency=${encodeURIComponent(currency)}`);
  },

  createCheckoutSession: async (
    plan: string,
    interval: string = "month",
    currency: "inr" | "usd" = "inr",
    provider?: "razorpay" | "dodo"
  ): Promise<CheckoutSessionResponse> => {
    return fetchWithAuth("/billing/checkout", {
      method: "POST",
      body: JSON.stringify({ plan, interval, currency, provider }),
    });
  },

  verifyPayment: async (
    payload: VerifyPaymentPayload
  ): Promise<VerifyPaymentResult> => {
    return fetchWithAuth("/billing/verify-payment", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  cancelSubscription: async (
    cancelAtPeriodEnd: boolean = true
  ): Promise<{ status: string; message: string; cancel_at_period_end: boolean }> => {
    return fetchWithAuth("/billing/cancel", {
      method: "POST",
      body: JSON.stringify({ cancel_at_period_end: cancelAtPeriodEnd }),
    });
  },

  createCustomerPortal: async (): Promise<{ portal_url: string }> => {
    return fetchWithAuth("/billing/portal", { method: "POST" });
  },

  getBillingSessionStatus: async (
    sessionId: string
  ): Promise<SessionStatusResponse> => {
    return fetchWithAuth(`/billing/session-status?session_id=${encodeURIComponent(sessionId)}`);
  },

  getPaymentHistory: async (
    limit: number = 20,
    offset: number = 0
  ): Promise<PaymentHistoryResponse> => {
    return fetchWithAuth(`/billing/history?limit=${limit}&offset=${offset}`);
  },

  // Onboarding & Plan Selection (Protected)
  getOnboardingStatus: async (): Promise<OnboardingStatusResponse> => {
    return fetchWithAuth("/onboarding/status");
  },

  activateFreePlan: async (): Promise<{ success: boolean; plan: string; onboarding_status: string; message: string }> => {
    return fetchWithAuth("/onboarding/activate-free", { method: "POST" });
  },

  createOnboardingCheckout: async (
    plan: string,
    interval: string = "month",
    currency: "inr" | "usd" = "inr",
    provider?: "razorpay" | "dodo"
  ): Promise<CheckoutSessionResponse> => {
    return fetchWithAuth("/onboarding/checkout", {
      method: "POST",
      body: JSON.stringify({ plan, interval, currency, provider }),
    });
  },

  cancelCheckout: async (
    sessionId?: string
  ): Promise<{ status: string; onboarding_status: string }> => {
    const query = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return fetchWithAuth(`/onboarding/cancel-checkout${query}`, { method: "POST" });
  },

  // White Label & Agency (Protected)
  getWhiteLabelSettings: async (): Promise<Organization> => {
    return fetchWithAuth("/agency/white-label");
  },

  updateWhiteLabelSettings: async (data: Partial<Organization>): Promise<Organization> => {
    return fetchWithAuth("/agency/white-label", {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  uploadWhiteLabelLogo: async (file: File): Promise<Organization> => {
    const token = await getAuthToken();
    if (!token) {
      throw new Error("Authentication required. Please sign in to upload branding assets.");
    }
    const formData = new FormData();
    formData.append("file", file);

    const response = await fetch(`${API_BASE}/agency/white-label/logo`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err?.detail?.error?.message || err?.detail?.message || err?.detail || "Failed to upload branding logo.");
    }

    return response.json();
  },

  deleteWhiteLabelLogo: async (): Promise<Organization> => {
    return fetchWithAuth("/agency/white-label/logo", { method: "DELETE" });
  },

  getTeamMembers: async (): Promise<any[]> => {
    return fetchWithAuth("/agency/members");
  },

  inviteTeamMember: async (email: string, role: string): Promise<import("@/types").TeamInvitation> => {
    return fetchWithAuth("/agency/invite", {
      method: "POST",
      body: JSON.stringify({ email, role }),
    });
  },

  getTeamInvitations: async (status?: string): Promise<import("@/types").TeamInvitation[]> => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return fetchWithAuth(`/agency/invitations${qs}`);
  },

  revokeTeamInvitation: async (invitationId: string): Promise<import("@/types").TeamInvitation> => {
    return fetchWithAuth(`/agency/invitations/${invitationId}/revoke`, {
      method: "POST",
    });
  },

  resendTeamInvitation: async (invitationId: string): Promise<import("@/types").TeamInvitation> => {
    return fetchWithAuth(`/agency/invitations/${invitationId}/resend`, {
      method: "POST",
    });
  },

  acceptTeamInvitation: async (token: string): Promise<import("@/types").TeamInvitationAcceptResponse> => {
    return fetchWithAuth("/agency/invitations/accept", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
  },

  removeTeamMember: async (memberId: string): Promise<void> => {
    return fetchWithAuth(`/agency/members/${memberId}`, { method: "DELETE" });
  },

  updateTeamMemberRole: async (memberId: string, role: string): Promise<any> => {
    return fetchWithAuth(`/agency/members/${memberId}/role`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    });
  },

  // CMS & Blog
  getBlogPosts: async (
    params?: {
      q?: string;
      category?: string;
      tag?: string;
      author?: string;
      featured?: boolean;
      page?: number;
      page_size?: number;
    },
    fetchOptions?: FetchPublicCmsOptions
  ): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.q) q.set("q", params.q);
    if (params?.category) q.set("category", params.category);
    if (params?.tag) q.set("tag", params.tag);
    if (params?.author) q.set("author", params.author);
    if (params?.featured !== undefined) q.set("featured", String(params.featured));
    if (params?.page !== undefined) q.set("page", String(params.page));
    if (params?.page_size !== undefined) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    const isSearch = Boolean(params?.q && params.q.trim().length > 0);
    const defaultOptions: FetchPublicCmsOptions = isSearch
      ? { cache: "no-store" }
      : { next: { revalidate: 300, tags: ["blog", "blog-posts"] } };
    return fetchPublicCms(`/blog/posts${qs ? `?${qs}` : ""}`, fetchOptions ?? defaultOptions);
  },

  getBlogPost: async (
    slug: string,
    fetchOptions?: FetchPublicCmsOptions
  ): Promise<any> => {
    return fetchPublicCms(
      `/blog/posts/${encodeURIComponent(slug)}`,
      fetchOptions ?? {
        next: { revalidate: 300, tags: ["blog", "blog-posts", `blog-post:${slug}`] },
      }
    );
  },

  getBlogRelatedPosts: async (
    slug: string,
    fetchOptions?: FetchPublicCmsOptions
  ): Promise<any[]> => {
    try {
      return await fetchPublicCms(
        `/blog/posts/${encodeURIComponent(slug)}/related`,
        fetchOptions ?? {
          next: { revalidate: 300, tags: ["blog", "blog-posts", `blog-post:${slug}`] },
        }
      );
    } catch {
      return [];
    }
  },

  getBlogTags: async (fetchOptions?: FetchPublicCmsOptions): Promise<any[]> => {
    try {
      return await fetchPublicCms(
        "/blog/tags",
        fetchOptions ?? {
          next: { revalidate: 600, tags: ["blog", "blog-tags"] },
        }
      );
    } catch {
      return [];
    }
  },

  getBlogAuthors: async (fetchOptions?: FetchPublicCmsOptions): Promise<any[]> => {
    try {
      return await fetchPublicCms(
        "/blog/authors",
        fetchOptions ?? {
          next: { revalidate: 600, tags: ["blog", "blog-authors"] },
        }
      );
    } catch {
      return [];
    }
  },

  getBlogRedirect: async (
    slug: string,
    fetchOptions?: FetchPublicCmsOptions
  ): Promise<any | null> => {
    try {
      return await fetchPublicCms(
        `/blog/redirects/${encodeURIComponent(slug)}`,
        fetchOptions ?? {
          next: { revalidate: 300, tags: ["blog", "blog-redirects"] },
        }
      );
    } catch {
      return null;
    }
  },

  getBlogSitemapPosts: async (
    fetchOptions?: FetchPublicCmsOptions,
    strict: boolean = false
  ): Promise<any[]> => {
    try {
      return await fetchPublicCms(
        "/blog/sitemap-posts",
        fetchOptions ?? {
          next: { revalidate: 300, tags: ["blog", "blog-posts"] },
        }
      );
    } catch (err) {
      if (strict) throw err;
      return [];
    }
  },

  getBlogCategories: async (
    fetchOptions?: FetchPublicCmsOptions
  ): Promise<any[]> => {
    return fetchPublicCms(
      "/blog/categories",
      fetchOptions ?? {
        next: { revalidate: 600, tags: ["blog", "blog-categories"] },
      }
    );
  },

  getAdminBlogRedirects: async (): Promise<any[]> => {
    return fetchWithAuth("/admin/blog/redirects");
  },

  // ==========================================
  // Phase E7: Resources & Content Ecosystem
  // ==========================================
  getResources: async (params?: {
    resource_type?: string;
    category?: string;
    q?: string;
    page?: number;
    page_size?: number;
  }): Promise<ResourceListResponse> => {
    const q = new URLSearchParams();
    if (params?.resource_type) q.set("resource_type", params.resource_type);
    if (params?.category) q.set("category", params.category);
    if (params?.q) q.set("q", params.q);
    if (params?.page !== undefined) q.set("page", String(params.page));
    if (params?.page_size !== undefined) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchPublic(`/resources${qs ? `?${qs}` : ""}`);
  },

  getResource: async (
    slug: string,
    fetchOptions?: FetchPublicCmsOptions
  ): Promise<Resource> => {
    return fetchPublicCms(
      `/resources/${encodeURIComponent(slug)}`,
      fetchOptions ?? {
        next: { revalidate: 60, tags: ["resources", `resource:${slug}`] },
      }
    );
  },

  getResourceSitemapItems: async (
    fetchOptions?: FetchPublicCmsOptions,
    strict: boolean = false
  ): Promise<ResourceSitemapItem[]> => {
    try {
      return await fetchPublicCms(
        "/resources/sitemap/items",
        fetchOptions ?? {
          next: { revalidate: 300, tags: ["resources"] },
        }
      );
    } catch (err) {
      if (strict) throw err;
      return [];
    }
  },

  subscribeNewsletter: async (
    email: string,
    source: string = "blog"
  ): Promise<{ status: string; message: string }> => {
    return fetchPublic("/newsletter/subscribe", {
      method: "POST",
      body: JSON.stringify({ email, source }),
    });
  },

  unsubscribeNewsletter: async (
    email: string
  ): Promise<{ status: string; message: string }> => {
    return fetchPublic("/newsletter/unsubscribe", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },

  recordContentAnalyticsEvent: async (
    eventData: ContentAnalyticsEventCreate
  ): Promise<any> => {
    try {
      return await fetchPublic("/analytics/events", {
        method: "POST",
        body: JSON.stringify(eventData),
      });
    } catch {
      return null;
    }
  },

  submitDocFeedback: async (data: {
    article_slug: string;
    category?: string;
    helpful: boolean;
    reason?: string;
    path?: string;
  }): Promise<{ status: string; message: string; helpful: boolean } | null> => {
    try {
      return await fetchPublic("/docs/feedback", {
        method: "POST",
        body: JSON.stringify(data),
      });
    } catch {
      return null;
    }
  },

  getAdminContentAnalytics: async (
    days: number = 30
  ): Promise<ContentAnalyticsSummary> => {
    return fetchWithAuth(`/admin/analytics/content?days=${days}`);
  },

  getAdminResources: async (params?: {
    page?: number;
    page_size?: number;
  }): Promise<ResourceListResponse> => {
    const q = new URLSearchParams();
    if (params?.page !== undefined) q.set("page", String(params.page));
    if (params?.page_size !== undefined) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/resources${qs ? `?${qs}` : ""}`);
  },

  createAdminResource: async (data: Partial<Resource>): Promise<Resource> => {
    return fetchWithAuth("/admin/resources", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateAdminResource: async (
    id: string,
    data: Partial<Resource>
  ): Promise<Resource> => {
    return fetchWithAuth(`/admin/resources/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminResource: async (id: string): Promise<any> => {
    return fetchWithAuth(`/admin/resources/${id}`, {
      method: "DELETE",
    });
  },

  getAdminNewsletterSubscribers: async (params?: {
    page?: number;
    page_size?: number;
  }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.page !== undefined) q.set("page", String(params.page));
    if (params?.page_size !== undefined) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/newsletter/subscribers${qs ? `?${qs}` : ""}`);
  },

  submitContact: async (data: {
    name: string;
    email: string;
    subject: string;
    message: string;
  }): Promise<any> => {
    return fetchPublic("/contact", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  createSupportTicket: async (data: {
    subject: string;
    message: string;
    priority: string;
  }): Promise<any> => {
    return fetchWithAuth("/support/tickets", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getSupportTickets: async (
    limit: number = 50,
    offset: number = 0
  ): Promise<import("@/types").SupportTicketItem[]> => {
    return fetchWithAuth(`/support/tickets?limit=${limit}&offset=${offset}`);
  },

  getSupportTicketDetail: async (
    ticketId: string
  ): Promise<import("@/types").SupportTicketDetail> => {
    return fetchWithAuth(`/support/tickets/${ticketId}`);
  },

  replyToSupportTicket: async (
    ticketId: string,
    message: string
  ): Promise<import("@/types").SupportTicketMessage> => {
    return fetchWithAuth(`/support/tickets/${ticketId}/replies`, {
      method: "POST",
      body: JSON.stringify({ message }),
    });
  },

  // Admin (Protected)
  getAdminMetrics: async (): Promise<any> => {
    return fetchWithAuth("/admin/metrics");
  },

  getAdminDashboard: async (): Promise<AdminDashboardStats> => {
    return fetchWithAuth("/admin/dashboard");
  },

  getAdminUsers: async (params?: { search?: string; role?: string; is_active?: boolean; limit?: number; offset?: number }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.role) q.set("role", params.role);
    if (params?.is_active !== undefined) q.set("is_active", String(params.is_active));
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/users${qs ? `?${qs}` : ""}`);
  },

  getAdminUserDetail: async (userId: string): Promise<any> => {
    return fetchWithAuth(`/admin/users/${userId}`);
  },

  updateAdminUserStatus: async (userId: string, data: { is_active: boolean; reason?: string }): Promise<any> => {
    return fetchWithAuth(`/admin/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminUser: async (userId: string): Promise<any> => {
    return fetchWithAuth(`/admin/users/${userId}`, { method: "DELETE" });
  },

  getAdminOrganizations: async (params?: { search?: string; limit?: number; offset?: number }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/organizations${qs ? `?${qs}` : ""}`);
  },

  getAdminWebsites: async (params?: { search?: string; org_id?: string; limit?: number; offset?: number }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.org_id) q.set("org_id", params.org_id);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/websites${qs ? `?${qs}` : ""}`);
  },

  forceAdminScan: async (websiteId: string): Promise<any> => {
    return fetchWithAuth(`/admin/websites/${websiteId}/force-scan`, { method: "POST" });
  },

  deleteAdminWebsite: async (websiteId: string): Promise<any> => {
    return fetchWithAuth(`/admin/websites/${websiteId}`, { method: "DELETE" });
  },

  getAdminScans: async (params?: { status?: string; search?: string; limit?: number; offset?: number }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.search) q.set("search", params.search);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/scans${qs ? `?${qs}` : ""}`);
  },

  retryAdminScan: async (id: string): Promise<any> => {
    return fetchWithAuth(`/admin/scans/${id}/retry`, { method: "POST" });
  },

  deleteAdminScan: async (id: string): Promise<any> => {
    return fetchWithAuth(`/admin/scans/${id}`, { method: "DELETE" });
  },

  getAdminSubscriptions: async (params?: {
    limit?: number;
    offset?: number;
    search?: string;
    plan?: string;
    status?: string;
    provider?: string;
    currency?: string;
  }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.limit !== undefined) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    if (params?.search) q.set("search", params.search);
    if (params?.plan && params.plan !== "all") q.set("plan", params.plan);
    if (params?.status && params.status !== "all") q.set("status", params.status);
    if (params?.provider && params.provider !== "all") q.set("provider", params.provider);
    if (params?.currency && params.currency !== "all") q.set("currency", params.currency);
    const qs = q.toString();
    return fetchWithAuth(`/admin/subscriptions${qs ? `?${qs}` : ""}`);
  },

  getAdminSubscriptionOverview: async (): Promise<AdminSubscriptionOverviewResponse> => {
    return fetchWithAuth("/admin/subscriptions/overview");
  },

  getAdminSubscriptionsDirectory: async (params?: {
    search?: string;
    plan?: string;
    status?: string;
    provider?: string;
    currency?: string;
    billing_interval?: string;
    cancel_at_period_end?: boolean;
    has_failed_webhook?: boolean;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  }): Promise<AdminSubscriptionDirectoryResponse> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.plan && params.plan !== "all") q.set("plan", params.plan);
    if (params?.status && params.status !== "all") q.set("status", params.status);
    if (params?.provider && params.provider !== "all") q.set("provider", params.provider);
    if (params?.currency && params.currency !== "all") q.set("currency", params.currency);
    if (params?.billing_interval && params.billing_interval !== "all") {
      q.set("billing_interval", params.billing_interval);
    }
    if (params?.cancel_at_period_end !== undefined) {
      q.set("cancel_at_period_end", String(params.cancel_at_period_end));
    }
    if (params?.has_failed_webhook !== undefined) {
      q.set("has_failed_webhook", String(params.has_failed_webhook));
    }
    if (params?.sort_by) q.set("sort_by", params.sort_by);
    if (params?.sort_dir) q.set("sort_dir", params.sort_dir);
    if (params?.limit !== undefined) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/subscriptions/directory${qs ? `?${qs}` : ""}`);
  },

  getAdminSubscriptionDetail: async (subscriptionId: string): Promise<AdminSubscriptionDetailResponse> => {
    return fetchWithAuth(`/admin/subscriptions/${encodeURIComponent(subscriptionId)}`);
  },

  reconcileAdminSubscription: async (
    subscriptionId: string,
    reason: string
  ): Promise<AdminSubscriptionActionResponse> => {
    return fetchWithAuth(`/admin/subscriptions/${encodeURIComponent(subscriptionId)}/reconcile`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  },

  cancelAdminSubscription: async (
    subscriptionId: string,
    payload: { cancel_at_period_end: boolean; reason: string }
  ): Promise<AdminSubscriptionActionResponse> => {
    return fetchWithAuth(`/admin/subscriptions/${encodeURIComponent(subscriptionId)}/cancel`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  retryAdminSubscriptionWebhook: async (
    webhookEventId: string,
    reason: string
  ): Promise<AdminSubscriptionActionResponse> => {
    return fetchWithAuth(`/admin/subscriptions/webhooks/${encodeURIComponent(webhookEventId)}/retry`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  },

  overrideAdminPlan: async (data: { organization_id: string; new_plan: string; reason: string }): Promise<any> => {
    return fetchWithAuth("/admin/subscriptions/override-plan", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getAdminCoupons: async (): Promise<any> => {
    return fetchWithAuth("/admin/coupons");
  },

  getAdminBlogPosts: async (): Promise<any[]> => {
    return fetchWithAuth("/admin/blog/posts");
  },

  createAdminBlogPost: async (data: any): Promise<any> => {
    return fetchWithAuth("/admin/blog/posts", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateAdminBlogPost: async (postId: string, data: any): Promise<any> => {
    return fetchWithAuth(`/admin/blog/posts/${postId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminBlogPost: async (postId: string): Promise<any> => {
    return fetchWithAuth(`/admin/blog/posts/${postId}`, { method: "DELETE" });
  },

  getAdminBlogCategories: async (): Promise<any[]> => {
    return fetchWithAuth("/admin/blog/categories");
  },

  createAdminBlogCategory: async (data: { name: string; slug?: string; description?: string }): Promise<any> => {
    return fetchWithAuth("/admin/blog/categories", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateAdminBlogCategory: async (categoryId: string, data: { name?: string; slug?: string; description?: string }): Promise<any> => {
    return fetchWithAuth(`/admin/blog/categories/${categoryId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminBlogCategory: async (categoryId: string): Promise<any> => {
    return fetchWithAuth(`/admin/blog/categories/${categoryId}`, { method: "DELETE" });
  },

  // Tags Management (Phase E5)
  getAdminBlogTags: async (): Promise<any[]> => {
    return fetchWithAuth("/admin/blog/tags");
  },

  createAdminBlogTag: async (data: { name: string; slug?: string; description?: string }): Promise<any> => {
    return fetchWithAuth("/admin/blog/tags", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateAdminBlogTag: async (tagId: string, data: { name?: string; slug?: string; description?: string }): Promise<any> => {
    return fetchWithAuth(`/admin/blog/tags/${tagId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminBlogTag: async (tagId: string): Promise<any> => {
    return fetchWithAuth(`/admin/blog/tags/${tagId}`, { method: "DELETE" });
  },

  // Authors Management (Phase E5)
  getAdminBlogAuthors: async (): Promise<any[]> => {
    return fetchWithAuth("/admin/blog/authors");
  },

  createAdminBlogAuthor: async (data: { name: string; slug?: string; bio?: string; avatar_url?: string }): Promise<any> => {
    return fetchWithAuth("/admin/blog/authors", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateAdminBlogAuthor: async (authorId: string, data: { name?: string; slug?: string; bio?: string; avatar_url?: string }): Promise<any> => {
    return fetchWithAuth(`/admin/blog/authors/${authorId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminBlogAuthor: async (authorId: string): Promise<any> => {
    return fetchWithAuth(`/admin/blog/authors/${authorId}`, { method: "DELETE" });
  },

  // Media Management (Phase E3)
  getAdminBlogMedia: async (params?: { search?: string; limit?: number; offset?: number }): Promise<{ items: any[]; total: number; limit: number; offset: number }> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/blog/media${qs ? `?${qs}` : ""}`);
  },

  getAdminBlogMediaAsset: async (mediaId: string): Promise<any> => {
    return fetchWithAuth(`/admin/blog/media/${mediaId}`);
  },

  uploadAdminBlogMedia: async (file: File, altText?: string, caption?: string): Promise<any> => {
    const formData = new FormData();
    formData.append("file", file);
    if (altText) formData.append("alt_text", altText);
    if (caption) formData.append("caption", caption);
    return fetchWithAuth("/admin/blog/media", {
      method: "POST",
      body: formData,
    });
  },

  updateAdminBlogMedia: async (mediaId: string, data: { alt_text?: string; caption?: string }): Promise<any> => {
    return fetchWithAuth(`/admin/blog/media/${mediaId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminBlogMedia: async (mediaId: string): Promise<any> => {
    return fetchWithAuth(`/admin/blog/media/${mediaId}`, { method: "DELETE" });
  },

  getAdminSupportTickets: async (params?: { status?: string; limit?: number; offset?: number }): Promise<any[]> => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/support/tickets${qs ? `?${qs}` : ""}`);
  },

  updateAdminSupportTicket: async (ticketId: string, data: { status?: string; priority?: string }): Promise<any> => {
    return fetchWithAuth(`/admin/support/tickets/${ticketId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  getAdminSupportTicketMessages: async (
    ticketId: string
  ): Promise<import("@/types").AdminSupportTicketMessage[]> => {
    return fetchWithAuth(`/admin/support/tickets/${ticketId}/messages`);
  },

  createAdminSupportTicketMessage: async (
    ticketId: string,
    data: { body: string; visibility: "public" | "internal" }
  ): Promise<import("@/types").AdminSupportTicketMessage> => {
    return fetchWithAuth(`/admin/support/tickets/${ticketId}/messages`, {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getAdminContacts: async (params?: { status?: string; limit?: number; offset?: number }): Promise<any[]> => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/support/contacts${qs ? `?${qs}` : ""}`);
  },

  updateAdminContact: async (contactId: string, data: { status: string }): Promise<any> => {
    return fetchWithAuth(`/admin/support/contacts/${contactId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  getAdminPartnerApplicationStats: async (): Promise<AdminPartnerApplicationStats> => {
    return fetchWithAuth("/admin/partner-applications/stats");
  },

  getAdminPartnerApplications: async (params?: {
    search?: string;
    status?: string;
    business_type?: string;
    country?: string;
    date_from?: string;
    date_to?: string;
    sort?: "newest" | "oldest" | "recently_updated";
    page?: number;
    page_size?: number;
  }): Promise<AdminPartnerApplicationListResponse> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.status && params.status !== "all") q.set("status", params.status);
    if (params?.business_type && params.business_type !== "all") {
      q.set("business_type", params.business_type);
    }
    if (params?.country) q.set("country", params.country);
    if (params?.date_from) q.set("date_from", params.date_from);
    if (params?.date_to) q.set("date_to", params.date_to);
    if (params?.sort) q.set("sort", params.sort);
    if (params?.page !== undefined) q.set("page", String(params.page));
    if (params?.page_size !== undefined) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partner-applications${qs ? `?${qs}` : ""}`);
  },

  getAdminPartnerApplicationDetail: async (
    applicationId: string
  ): Promise<AdminPartnerApplicationDetail> => {
    return fetchWithAuth(`/admin/partner-applications/${applicationId}`);
  },

  updateAdminPartnerApplicationStatus: async (
    applicationId: string,
    data: {
      target_status: "under_review" | "approved" | "rejected";
      expected_current_status?: PartnerApplicationStatus;
      rejection_reason?: string;
    }
  ): Promise<AdminPartnerStatusUpdateResponse> => {
    return fetchWithAuth(`/admin/partner-applications/${applicationId}/status`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  updateAdminPartnerApplicationNotes: async (
    applicationId: string,
    admin_notes: string
  ): Promise<AdminPartnerApplicationDetail> => {
    return fetchWithAuth(`/admin/partner-applications/${applicationId}/notes`, {
      method: "PATCH",
      body: JSON.stringify({ admin_notes }),
    });
  },

  inviteAdminPartnerApplication: async (
    applicationId: string
  ): Promise<AdminPartnerInviteActionResponse> => {
    return fetchWithAuth(`/admin/partner-applications/${applicationId}/invite`, {
      method: "POST",
    });
  },

  resendAdminPartnerInvitation: async (
    invitationId: string
  ): Promise<AdminPartnerInviteActionResponse> => {
    return fetchWithAuth(`/admin/partner-invitations/${invitationId}/resend`, {
      method: "POST",
    });
  },

  revokeAdminPartnerInvitation: async (
    invitationId: string
  ): Promise<AdminPartnerInviteActionResponse> => {
    return fetchWithAuth(`/admin/partner-invitations/${invitationId}/revoke`, {
      method: "POST",
    });
  },

  getAdminAgencyPartnerOverview: async (): Promise<
    import("@/types").AdminAgencyPartnerOverviewResponse
  > => {
    return fetchWithAuth("/admin/agency-partners/overview");
  },

  getAdminPartnersDirectory: async (params?: {
    search?: string;
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").AdminPartnerDirectoryListResponse> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.status) q.set("status", params.status);
    if (params?.page !== undefined) q.set("page", String(params.page));
    if (params?.page_size !== undefined) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partners${qs ? `?${qs}` : ""}`);
  },

  updateAdminPartnerStatus: async (
    partnerId: string,
    payload: {
      target_status: "active" | "suspended" | "deactivated";
      reason: string;
      admin_notes?: string;
    }
  ): Promise<{
    partner_id: string;
    partner_reference: string;
    previous_status: string;
    new_status: string;
    message: string;
  }> => {
    return fetchWithAuth(`/admin/partners/${partnerId}/status`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getAdminAgencyPartnerSettings: async (): Promise<
    import("@/types").AdminPartnerProgramSettingsResponse
  > => {
    return fetchWithAuth("/admin/agency-partners/settings");
  },

  getAdminPartnerInvitationPreview: async (
    applicationId: string
  ): Promise<import("@/types").AdminPartnerInvitationPreviewResponse> => {
    return fetchWithAuth(`/admin/partner-applications/${applicationId}/invitation-preview`);
  },

  sendAdminPartnerInvitationTest: async (
    applicationId: string,
    recipientEmail?: string
  ): Promise<import("@/types").AdminPartnerInvitationTestSendResponse> => {
    return fetchWithAuth(`/admin/partner-applications/${applicationId}/invitation-test-send`, {
      method: "POST",
      body: JSON.stringify(recipientEmail ? { recipient_email: recipientEmail } : {}),
    });
  },

  retryAdminPartnerEmailDelivery: async (
    applicationId: string,
    deliveryId: string
  ): Promise<AdminPartnerApplicationDetail> => {
    return fetchWithAuth(
      `/admin/partner-applications/${applicationId}/email-deliveries/${deliveryId}/retry`,
      {
        method: "POST",
      }
    );
  },

  syncAdminPartnerEmailDeliveryStatus: async (
    applicationId: string,
    deliveryId: string
  ): Promise<AdminPartnerApplicationDetail> => {
    return fetchWithAuth(
      `/admin/partner-applications/${applicationId}/email-deliveries/${deliveryId}/sync-status`,
      {
        method: "POST",
      }
    );
  },

  getAdminEmailHealth: async (): Promise<any> => {
    return fetchWithAuth("/admin/email/health");
  },

  // Dedicated Partner Workspace (Authenticated Active Partner)
  acceptPartnerInvitation: async (token: string): Promise<PartnerInvitationAcceptResponse> => {
    return fetchWithAuth("/partner-invitations/accept", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
  },

  getPartnerMe: async (): Promise<PartnerMeResponse> => {
    return fetchWithAuth("/partner/me");
  },

  getPartnerDashboard: async (): Promise<PartnerDashboardResponse> => {
    return fetchWithAuth("/partner/dashboard");
  },

  getPartnerProfile: async (): Promise<PartnerProfileResponse> => {
    return fetchWithAuth("/partner/profile");
  },

  submitPartnerReferral: async (
    payload: PartnerReferralCreateRequest
  ): Promise<PartnerReferralCreateResponse> => {
    return fetchWithAuth("/partner/referrals", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getPartnerReferrals: async (params?: {
    search?: string;
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<PartnerReferralListResponse> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.status) q.set("status", params.status);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/partner/referrals${qs ? `?${qs}` : ""}`);
  },

  getPartnerReferralDetail: async (referralId: string): Promise<PartnerReferralDetail> => {
    return fetchWithAuth(`/partner/referrals/${referralId}`);
  },

  resendPartnerReferralConfirmation: async (
    referralId: string
  ): Promise<PartnerReferralActionResponse> => {
    return fetchWithAuth(`/partner/referrals/${referralId}/resend-confirmation`, {
      method: "POST",
    });
  },

  withdrawPartnerReferral: async (
    referralId: string
  ): Promise<PartnerReferralActionResponse> => {
    return fetchWithAuth(`/partner/referrals/${referralId}/withdraw`, {
      method: "POST",
    });
  },

  getCustomerEligibleOrganizations: async (
    submittedDomain?: string
  ): Promise<CustomerEligibleOrganizationsResponse> => {
    const q = new URLSearchParams();
    if (submittedDomain) q.set("submitted_domain", submittedDomain);
    const qs = q.toString();
    return fetchWithAuth(`/customer-referrals/eligible-organizations${qs ? `?${qs}` : ""}`);
  },

  confirmCustomerReferral: async (
    token: string,
    organizationId: string
  ): Promise<CustomerReferralConfirmResponse> => {
    return fetchWithAuth("/customer-referrals/confirm", {
      method: "POST",
      body: JSON.stringify({ token, organization_id: organizationId }),
    });
  },

  declineCustomerReferral: async (
    token: string,
    reason?: string
  ): Promise<CustomerReferralDeclineResponse> => {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    const requestBase = getRequestApiBase();
    const authToken = await getFirebaseIdToken();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (authToken) {
      headers.Authorization = `Bearer ${authToken}`;
    }

    try {
      const response = await fetch(`${requestBase}/customer-referrals/decline`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          token,
          ...(reason?.trim() ? { reason: reason.trim() } : {}),
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorData: any = {};
        try {
          errorData = await response.json();
        } catch {
          errorData = {};
        }
        const retryAfter = response.headers?.get?.("Retry-After") ?? null;
        const message =
          errorData?.error?.message ||
          errorData?.detail?.error?.message ||
          errorData?.detail?.message ||
          (typeof errorData?.detail === "string" ? errorData.detail : null) ||
          "Unable to decline referral right now.";
        throw new ApiHttpError(message, response.status, errorData, retryAfter);
      }

      return (await response.json()) as CustomerReferralDeclineResponse;
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        throw err;
      }
      throw new ApiHttpError("Unable to decline referral right now. Please try again.", 0, null);
    } finally {
      clearTimeout(timeoutId);
    }
  },

  // Admin Partner Referrals Management
  getAdminPartnerReferralStats: async (): Promise<AdminPartnerReferralStats> => {
    return fetchWithAuth("/admin/partner-referrals/stats");
  },

  getAdminPartnerReferrals: async (params?: {
    search?: string;
    status?: string;
    partner_id?: string;
    date_from?: string;
    date_to?: string;
    sort?: "newest" | "oldest" | "recently_updated";
    page?: number;
    page_size?: number;
  }): Promise<AdminPartnerReferralListResponse> => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.status) q.set("status", params.status);
    if (params?.partner_id) q.set("partner_id", params.partner_id);
    if (params?.date_from) q.set("date_from", params.date_from);
    if (params?.date_to) q.set("date_to", params.date_to);
    if (params?.sort) q.set("sort", params.sort);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partner-referrals${qs ? `?${qs}` : ""}`);
  },

  getAdminPartnerReferralDetail: async (
    referralId: string
  ): Promise<AdminPartnerReferralDetail> => {
    return fetchWithAuth(`/admin/partner-referrals/${referralId}`);
  },

  updateAdminPartnerReferralStatus: async (
    referralId: string,
    payload: {
      target_status: "under_review" | "approved" | "rejected";
      expected_current_status?: string;
      rejection_reason?: string;
      customer_visible_rejection_reason?: string;
    }
  ): Promise<AdminPartnerReferralStatusUpdateResponse> => {
    return fetchWithAuth(`/admin/partner-referrals/${referralId}/status`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  updateAdminPartnerReferralNotes: async (
    referralId: string,
    adminNotes: string
  ): Promise<AdminPartnerReferralDetail> => {
    return fetchWithAuth(`/admin/partner-referrals/${referralId}/notes`, {
      method: "PATCH",
      body: JSON.stringify({ admin_notes: adminNotes }),
    });
  },

  retryAdminPartnerReferralEmailDelivery: async (
    referralId: string,
    deliveryId: string
  ): Promise<AdminPartnerReferralDetail> => {
    return fetchWithAuth(
      `/admin/partner-referrals/${referralId}/email-deliveries/${deliveryId}/retry`,
      {
        method: "POST",
      }
    );
  },

  syncAdminPartnerReferralEmailDeliveryStatus: async (
    referralId: string,
    deliveryId: string
  ): Promise<AdminPartnerReferralDetail> => {
    return fetchWithAuth(
      `/admin/partner-referrals/${referralId}/email-deliveries/${deliveryId}/sync-status`,
      {
        method: "POST",
      }
    );
  },

  // Partner Commissions (Phase 1F)
  getPartnerCommissionSummary: async (): Promise<
    import("@/types").PartnerCommissionSummaryResponse
  > => {
    return fetchWithAuth("/partner/commissions/summary");
  },

  getPartnerCommissions: async (params?: {
    entry_type?: string;
    status?: string;
    currency?: string;
    search?: string;
    sort?: import("@/types").PartnerCommissionSortMode;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").PartnerCommissionListResponse> => {
    const q = new URLSearchParams();
    if (params?.entry_type) q.set("entry_type", params.entry_type);
    if (params?.status) q.set("status", params.status);
    if (params?.currency) q.set("currency", params.currency);
    if (params?.search) q.set("search", params.search);
    if (params?.sort) q.set("sort", params.sort);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/partner/commissions${qs ? `?${qs}` : ""}`);
  },

  getPartnerCommissionDetail: async (
    commissionId: string
  ): Promise<import("@/types").PartnerCommissionDetailResponse> => {
    return fetchWithAuth(`/partner/commissions/${commissionId}`);
  },

  // Admin Partner Commissions & Reconciliation (Phase 1F)
  getAdminPartnerCommissionStats: async (): Promise<
    import("@/types").AdminPartnerCommissionStats
  > => {
    return fetchWithAuth("/admin/partner-commissions/stats");
  },

  getAdminPartnerCommissions: async (params?: {
    entry_type?: string;
    status?: string;
    currency?: string;
    partner_id?: string;
    requires_review?: boolean;
    search?: string;
    sort?: import("@/types").PartnerCommissionSortMode;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").AdminPartnerCommissionListResponse> => {
    const q = new URLSearchParams();
    if (params?.entry_type) q.set("entry_type", params.entry_type);
    if (params?.status) q.set("status", params.status);
    if (params?.currency) q.set("currency", params.currency);
    if (params?.partner_id) q.set("partner_id", params.partner_id);
    if (typeof params?.requires_review === "boolean") {
      q.set("requires_review", String(params.requires_review));
    }
    if (params?.search) q.set("search", params.search);
    if (params?.sort) q.set("sort", params.sort);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partner-commissions${qs ? `?${qs}` : ""}`);
  },

  getAdminPartnerCommissionDetail: async (
    commissionId: string
  ): Promise<import("@/types").AdminPartnerCommissionDetail> => {
    return fetchWithAuth(`/admin/partner-commissions/${commissionId}`);
  },

  reconcileAdminPartnerCommissions: async (
    payload: import("@/types").AdminPartnerCommissionReconcileRequest
  ): Promise<import("@/types").AdminPartnerCommissionReconcileResponse> => {
    return fetchWithAuth("/admin/partner-commissions/reconcile", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  createAdminPartnerCommissionAdjustment: async (
    commissionId: string,
    payload: import("@/types").AdminPartnerCommissionAdjustmentRequest
  ): Promise<import("@/types").AdminPartnerCommissionAdjustmentResponse> => {
    return fetchWithAuth(`/admin/partner-commissions/${commissionId}/adjustments`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  promoteAdminPartnerCommissionsEligible: async (payload: {
    reason: string;
    entry_ids?: string[];
  }): Promise<{
    promoted_count: number;
    skipped_count: number;
    promoted_entry_ids: string[];
    message: string;
  }> => {
    return fetchWithAuth("/admin/partner-commissions/promote-eligible", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // Partner Payout Profiles & Payouts (Phase 1G)
  getPartnerPayoutProfiles: async (): Promise<
    import("@/types").PartnerPayoutProfileListResponse
  > => {
    return fetchWithAuth("/partner/payout-profile");
  },

  createPartnerPayoutProfile: async (
    payload: import("@/types").PartnerPayoutProfileUpsertRequest
  ): Promise<import("@/types").PartnerPayoutProfileItem> => {
    return fetchWithAuth("/partner/payout-profile", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updatePartnerPayoutProfile: async (
    profileId: string,
    payload: Partial<import("@/types").PartnerPayoutProfileUpsertRequest>
  ): Promise<import("@/types").PartnerPayoutProfileItem> => {
    return fetchWithAuth(`/partner/payout-profile/${profileId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  deletePartnerPayoutProfile: async (profileId: string): Promise<{ status: string }> => {
    return fetchWithAuth(`/partner/payout-profile/${profileId}`, {
      method: "DELETE",
    });
  },

  getPartnerPayoutSummary: async (): Promise<
    import("@/types").PartnerPayoutSummaryResponse
  > => {
    return fetchWithAuth("/partner/payouts/summary");
  },

  getPartnerPayouts: async (params?: {
    status?: string;
    currency?: string;
    search?: string;
    sort?: import("@/types").PartnerPayoutSortMode;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").PartnerPayoutListResponse> => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.currency) q.set("currency", params.currency);
    if (params?.search) q.set("search", params.search);
    if (params?.sort) q.set("sort", params.sort);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/partner/payouts${qs ? `?${qs}` : ""}`);
  },

  getPartnerPayoutDetail: async (
    payoutId: string
  ): Promise<import("@/types").PartnerPayoutDetailResponse> => {
    return fetchWithAuth(`/partner/payouts/${payoutId}`);
  },

  // Admin Partner Payout Management (Phase 1G)
  getAdminPartnerPayoutProfiles: async (params?: {
    verification_status?: string;
    currency?: string;
    search?: string;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").AdminPartnerPayoutProfileListResponse> => {
    const q = new URLSearchParams();
    if (params?.verification_status) q.set("verification_status", params.verification_status);
    if (params?.currency) q.set("currency", params.currency);
    if (params?.search) q.set("search", params.search);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partner-payout-profiles${qs ? `?${qs}` : ""}`);
  },

  verifyAdminPartnerPayoutProfile: async (
    profileId: string,
    payload: {
      target_status: "verified" | "rejected" | "needs_update";
      verification_notes?: string;
      admin_notes?: string;
    }
  ): Promise<any> => {
    return fetchWithAuth(`/admin/partner-payout-profiles/${profileId}/verify`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getAdminPartnerPayouts: async (params?: {
    status?: string;
    currency?: string;
    partner_id?: string;
    batch_id?: string;
    search?: string;
    sort?: import("@/types").PartnerPayoutSortMode;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").AdminPartnerPayoutListResponse> => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.currency) q.set("currency", params.currency);
    if (params?.partner_id) q.set("partner_id", params.partner_id);
    if (params?.batch_id) q.set("batch_id", params.batch_id);
    if (params?.search) q.set("search", params.search);
    if (params?.sort) q.set("sort", params.sort);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partner-payouts${qs ? `?${qs}` : ""}`);
  },

  getAdminPartnerPayoutDetail: async (
    payoutId: string
  ): Promise<import("@/types").AdminPartnerPayoutDetail> => {
    return fetchWithAuth(`/admin/partner-payouts/${payoutId}`);
  },

  previewAdminPartnerPayoutBatch: async (payload: {
    currency: "inr" | "usd";
    settlement_period_start: string;
    settlement_period_end: string;
    partner_id?: string | null;
    include_pending_if_no_hold_policy?: boolean;
  }): Promise<import("@/types").AdminPartnerPayoutPreviewResponse> => {
    return fetchWithAuth("/admin/partner-payouts/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  createAdminPartnerPayoutBatch: async (payload: {
    currency: "inr" | "usd";
    settlement_period_start: string;
    settlement_period_end: string;
    partner_id?: string | null;
    include_pending_if_no_hold_policy?: boolean;
    submit_for_review?: boolean;
    notes?: string | null;
  }): Promise<import("@/types").AdminPartnerPayoutBatchCreateResponse> => {
    return fetchWithAuth("/admin/partner-payouts/batches", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getAdminPartnerPayoutBatches: async (params?: {
    currency?: string;
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<import("@/types").AdminPartnerPayoutBatchListResponse> => {
    const q = new URLSearchParams();
    if (params?.currency) q.set("currency", params.currency);
    if (params?.status) q.set("status", params.status);
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    const qs = q.toString();
    return fetchWithAuth(`/admin/partner-payouts/batches${qs ? `?${qs}` : ""}`);
  },

  getAdminPartnerPayoutBatchDetail: async (
    batchId: string
  ): Promise<import("@/types").AdminPartnerPayoutBatchDetailResponse> => {
    return fetchWithAuth(`/admin/partner-payouts/batches/${batchId}`);
  },

  transitionAdminPartnerPayout: async (
    payoutId: string,
    action: "approve" | "reject" | "processing" | "mark-paid" | "mark-failed" | "hold" | "release-hold",
    payload: Record<string, any>
  ): Promise<import("@/types").AdminPartnerPayoutTransitionResponse> => {
    return fetchWithAuth(`/admin/partner-payouts/${payoutId}/${action}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  reconcileAdminPartnerPayouts: async (payload: {
    dry_run: boolean;
    currency?: "inr" | "usd" | null;
    limit?: number;
  }): Promise<import("@/types").AdminPartnerPayoutReconcileResponse> => {
    return fetchWithAuth("/admin/partner-payouts/reconcile", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getAdminAuditLogs: async (params?: { action?: string; entity_type?: string; limit?: number; offset?: number }): Promise<any> => {
    const q = new URLSearchParams();
    if (params?.action) q.set("action", params.action);
    if (params?.entity_type) q.set("entity_type", params.entity_type);
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset) q.set("offset", String(params.offset));
    const qs = q.toString();
    return fetchWithAuth(`/admin/audit-logs${qs ? `?${qs}` : ""}`);
  },

  getAdminSystemHealth: async (): Promise<AdminSystemHealth> => {
    return fetchWithAuth("/admin/system/health");
  },

  getAdminAnalytics: async (): Promise<any> => {
    return fetchWithAuth("/admin/analytics");
  },

  getAdminEmailTemplates: async (): Promise<any> => {
    return fetchWithAuth("/admin/email-templates");
  },


  // AI Security Advisor (Pro & Agency)
  explainFinding: async (
    scanId: string,
    checkId: string,
    mode: AiExplainMode = "standard",
    signal?: AbortSignal
  ): Promise<AiResponseEnvelope<ExplainFindingOutput>> => {
    return fetchAiWithAuth(
      "/ai/explain-finding",
      {
        method: "POST",
        body: JSON.stringify({ scan_id: scanId, check_id: checkId, mode }),
        signal,
      },
      (raw) => normalizeAiEnvelope(raw, (structured) => normalizeExplainOutput(structured))
    );
  },

  generateFixGuide: async (
    scanId: string,
    checkId: string,
    targetEnv?: string,
    role?: AiAdvisoryRole,
    signal?: AbortSignal
  ): Promise<AiResponseEnvelope<FixGuideOutput>> => {
    const validatedEnv = normalizeTargetEnvInput(targetEnv);
    return fetchAiWithAuth(
      "/ai/fix-guide",
      {
        method: "POST",
        body: JSON.stringify({
          scan_id: scanId,
          check_id: checkId,
          ...(validatedEnv ? { target_env: validatedEnv } : {}),
          ...(role ? { role } : {}),
        }),
        signal,
      },
      (raw) => normalizeAiEnvelope(raw, (structured) => normalizeFixGuideOutput(structured))
    );
  },

  getSecuritySummary: async (
    scanId: string,
    role?: AiAdvisoryRole,
    signal?: AbortSignal
  ): Promise<AiResponseEnvelope<SecuritySummaryOutput>> => {
    return fetchAiWithAuth(
      "/ai/security-summary",
      {
        method: "POST",
        body: JSON.stringify({
          scan_id: scanId,
          ...(role ? { role } : {}),
        }),
        signal,
      },
      (raw) => normalizeAiEnvelope(raw, (structured) => normalizeSecuritySummaryOutput(structured))
    );
  },

  getSecurityPlan: async (
    scanId: string,
    role?: AiAdvisoryRole,
    signal?: AbortSignal
  ): Promise<AiResponseEnvelope<SecurityPlanOutput>> => {
    return fetchAiWithAuth(
      "/ai/security-plan",
      {
        method: "POST",
        body: JSON.stringify({
          scan_id: scanId,
          ...(role ? { role } : {}),
        }),
        signal,
      },
      (raw) => normalizeAiEnvelope(raw, (structured) => normalizeSecurityPlanOutput(structured))
    );
  },

  chatWithAdvisor: async (
    scanId: string,
    message: string,
    conversationHistory?: AiChatTurn[],
    role?: AiAdvisoryRole,
    signal?: AbortSignal
  ): Promise<AiResponseEnvelope<AiChatOutput>> => {
    return fetchAiWithAuth(
      "/ai/chat",
      {
        method: "POST",
        body: JSON.stringify({
          scan_id: scanId,
          message,
          conversation_history: conversationHistory,
          ...(role ? { role } : {}),
        }),
        signal,
      },
      (raw) =>
        normalizeAiEnvelope(raw, (structured, rawContent) =>
          normalizeChatOutput(structured, rawContent)
        )
    );
  },

  getAiUsage: async (signal?: AbortSignal): Promise<AiUsageResponse> => {
    return fetchAiWithAuth("/ai/usage", { signal });
  },

  getAiStatus: async (signal?: AbortSignal): Promise<AiStatusResponse> => {
    return fetchAiWithAuth("/ai/status", { signal });
  },

  submitPartnerApplication: async (
    payload: PartnerApplicationCreateRequest
  ): Promise<PartnerApplicationResponse> => {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    const requestBase = getRequestApiBase();

    try {
      const response = await fetch(`${requestBase}/partner-applications`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorData: any = {};
        try {
          errorData = await response.json();
        } catch {
          errorData = {};
        }

        const retryAfter = response.headers?.get?.("Retry-After") ?? null;
        let message: string | null =
          errorData?.error?.message ||
          errorData?.detail?.error?.message ||
          errorData?.detail?.message ||
          (typeof errorData?.detail === "string" ? errorData.detail : null);

        if (!message && Array.isArray(errorData?.detail) && errorData.detail.length > 0) {
          const firstIssue = errorData.detail[0];
          const fieldLoc = Array.isArray(firstIssue?.loc)
            ? firstIssue.loc[firstIssue.loc.length - 1]
            : null;
          const issueMsg = typeof firstIssue?.msg === "string" ? firstIssue.msg : null;
          if (issueMsg) {
            message = fieldLoc ? `${String(fieldLoc).replace(/_/g, " ")}: ${issueMsg}` : issueMsg;
          }
        }

        throw new ApiHttpError(
          message ||
            "We couldn't submit your application right now. Your information is still on this page. Please try again.",
          response.status,
          errorData,
          retryAfter
        );
      }

      return (await response.json()) as PartnerApplicationResponse;
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        throw err;
      }
      throw new ApiHttpError(
        "We couldn't submit your application right now. Your information is still on this page. Please try again.",
        0,
        null
      );
    } finally {
      clearTimeout(timeoutId);
    }
  },

  validatePartnerInvitation: async (token: string): Promise<PartnerInvitationValidateResponse> => {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    const requestBase = getRequestApiBase();

    try {
      const response = await fetch(`${requestBase}/partner-invitations/validate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ token }),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorData: any = {};
        try {
          errorData = await response.json();
        } catch {
          errorData = {};
        }
        const retryAfter = response.headers?.get?.("Retry-After") ?? null;
        const message =
          errorData?.error?.message ||
          errorData?.detail?.error?.message ||
          errorData?.detail?.message ||
          (typeof errorData?.detail === "string" ? errorData.detail : null) ||
          "Unable to validate invitation right now.";
        throw new ApiHttpError(message, response.status, errorData, retryAfter);
      }

      return (await response.json()) as PartnerInvitationValidateResponse;
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        throw err;
      }
      throw new ApiHttpError("Unable to verify partner invitation right now. Please try again.", 0, null);
    } finally {
      clearTimeout(timeoutId);
    }
  },

  validateCustomerReferral: async (token: string): Promise<CustomerReferralValidateResponse> => {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    const requestBase = getRequestApiBase();

    try {
      const response = await fetch(`${requestBase}/customer-referrals/validate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ token }),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorData: any = {};
        try {
          errorData = await response.json();
        } catch {
          errorData = {};
        }
        const retryAfter = response.headers?.get?.("Retry-After") ?? null;
        const message =
          errorData?.error?.message ||
          errorData?.detail?.error?.message ||
          errorData?.detail?.message ||
          (typeof errorData?.detail === "string" ? errorData.detail : null) ||
          "Unable to validate referral link right now.";
        throw new ApiHttpError(message, response.status, errorData, retryAfter);
      }

      return (await response.json()) as CustomerReferralValidateResponse;
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        throw err;
      }
      throw new ApiHttpError("Unable to validate referral link right now. Please try again.", 0, null);
    } finally {
      clearTimeout(timeoutId);
    }
  },

  // ==========================================
  // Featured On Directory Badges (Public & Admin)
  // ==========================================
  getPublicFeaturedBadges: async (): Promise<FeaturedBadgePublicListResponse> => {
    return fetchPublicCms("/featured-badges", {
      next: { revalidate: 300, tags: ["featured-badges"] },
    });
  },

  getAdminFeaturedBadges: async (): Promise<FeaturedBadgeAdminListResponse> => {
    return fetchWithAuth("/admin/featured-badges");
  },

  createAdminFeaturedBadge: async (
    data: FeaturedBadgeCreateInput
  ): Promise<FeaturedBadgeAdminItem> => {
    return fetchWithAuth("/admin/featured-badges", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateAdminFeaturedBadge: async (
    badgeId: string,
    data: FeaturedBadgeUpdateInput
  ): Promise<FeaturedBadgeAdminItem> => {
    return fetchWithAuth(`/admin/featured-badges/${badgeId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteAdminFeaturedBadge: async (
    badgeId: string
  ): Promise<{ status: string; id: string; slug: string }> => {
    return fetchWithAuth(`/admin/featured-badges/${badgeId}`, {
      method: "DELETE",
    });
  },

  reorderAdminFeaturedBadges: async (
    badgeIds: string[]
  ): Promise<FeaturedBadgeAdminListResponse> => {
    return fetchWithAuth("/admin/featured-badges/reorder", {
      method: "POST",
      body: JSON.stringify({ badge_ids: badgeIds }),
    });
  },

  verifyAdminFeaturedBadgeUrl: async (
    badgeId: string
  ): Promise<FeaturedBadgeVerifyResponse> => {
    return fetchWithAuth(`/admin/featured-badges/${badgeId}/verify-url`, {
      method: "POST",
    });
  },

  uploadAdminFeaturedBadgeAsset: async (
    file: File
  ): Promise<FeaturedBadgeUploadAssetResponse> => {
    const formData = new FormData();
    formData.append("file", file);
    return fetchWithAuth("/admin/featured-badges/upload-asset", {
      method: "POST",
      body: formData,
    });
  },

  parseAdminFeaturedBadgeSnippet: async (
    snippet: string
  ): Promise<FeaturedBadgeSnippetParseResponse> => {
    return fetchWithAuth("/admin/featured-badges/parse-snippet", {
      method: "POST",
      body: JSON.stringify({ snippet }),
    });
  },

  revalidateAdminFeaturedBadges: async (): Promise<{
    ok: boolean;
    revalidated: boolean;
  }> => {
    return fetchWithAuth("/admin/featured-badges/revalidate", {
      method: "POST",
    });
  },
};

export type FeaturedBadgeAssetType =
  | "uploaded_asset"
  | "custom_emblem_text"
  | "text_pill"
  | "external_url"
  | "parsed_snippet";

export type FeaturedBadgeVerificationStatus =
  | "unverified"
  | "pending_listing"
  | "verified_live"
  | "needs_review"
  | "unavailable";

export type FeaturedBadgeSurfaceTheme = "light" | "dark" | "auto";

export interface FeaturedBadgePublicItem {
  id: string;
  platform_name: string;
  slug: string;
  eyebrow_text: string | null;
  listing_url: string;
  asset_type: FeaturedBadgeAssetType;
  image_url: string | null;
  alt_text: string;
  surface_theme: FeaturedBadgeSurfaceTheme;
  open_in_new_tab: boolean;
  rel_policy: string;
  display_order: number;
  custom_emblem: Record<string, any> | null;
}

export interface FeaturedBadgePublicListResponse {
  items: FeaturedBadgePublicItem[];
  total: number;
}

export interface FeaturedBadgeAdminItem {
  id: string;
  platform_name: string;
  slug: string;
  eyebrow_text: string | null;
  listing_url: string;
  asset_type: FeaturedBadgeAssetType;
  badge_image_path: string | null;
  external_image_url: string | null;
  image_url: string | null;
  alt_text: string;
  surface_theme: FeaturedBadgeSurfaceTheme;
  open_in_new_tab: boolean;
  rel_policy: string;
  display_order: number;
  is_active: boolean;
  verification_status: FeaturedBadgeVerificationStatus;
  last_verified_at: string | null;
  last_http_status: number | null;
  verification_notes: string | null;
  embed_snippet_raw: string | null;
  custom_emblem_json: Record<string, any> | null;
  created_by_user_id: string | null;
  updated_by_user_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface FeaturedBadgeSummaryCounts {
  total: number;
  active: number;
  pending_verification: number;
  needs_review_or_unavailable: number;
}

export interface FeaturedBadgeAdminListResponse {
  items: FeaturedBadgeAdminItem[];
  summary: FeaturedBadgeSummaryCounts;
}

export interface FeaturedBadgeCreateInput {
  platform_name: string;
  slug?: string;
  eyebrow_text?: string | null;
  listing_url: string;
  asset_type: FeaturedBadgeAssetType;
  badge_image_path?: string | null;
  external_image_url?: string | null;
  alt_text?: string | null;
  surface_theme: FeaturedBadgeSurfaceTheme;
  open_in_new_tab?: boolean;
  rel_policy?: string;
  display_order?: number;
  is_active?: boolean;
  verification_status?: FeaturedBadgeVerificationStatus;
  verification_notes?: string | null;
  embed_snippet_raw?: string | null;
  custom_emblem_json?: Record<string, any> | null;
}

export type FeaturedBadgeUpdateInput = Partial<FeaturedBadgeCreateInput>;

export interface FeaturedBadgeVerifyResponse {
  badge: FeaturedBadgeAdminItem;
  http_status: number | null;
  final_url: string | null;
  mentions_sitesecura: boolean | null;
  has_noindex: boolean | null;
  suggested_status: FeaturedBadgeVerificationStatus;
  summary: string;
}

export interface FeaturedBadgeUploadAssetResponse {
  storage_key: string;
  public_url: string;
  mime_type: string;
  file_size: number;
  width: number | null;
  height: number | null;
  checksum: string;
}

export interface FeaturedBadgeSnippetParseResponse {
  is_valid: boolean;
  listing_url: string;
  image_url: string | null;
  alt_text: string | null;
  width: number | null;
  height: number | null;
  label_text: string | null;
  has_image: boolean;
  recommended_asset_type: FeaturedBadgeAssetType;
  warnings: string[];
}

