export type CheckStatus = "pass" | "info" | "warning" | "high" | "critical" | "unknown" | "not_applicable";
export type Severity = "info" | "low" | "medium" | "high" | "critical";
export type RiskLevel = "Excellent" | "Good" | "Medium Risk" | "High Risk" | "Critical Risk";
export type UserRole = "free" | "basic" | "pro" | "agency" | "admin" | "owner" | "member";
export type WorkspaceMembershipRole = "owner" | "admin" | "member" | "viewer";
export type SubscriptionPlan = "free" | "basic" | "pro" | "agency" | "admin";

export type OnboardingStatus = "completed" | "pending_plan_selection" | "checkout_pending" | "requires_recovery";

export interface AuthResponse {
  user: UserProfile;
  organization: Organization;
  plan: SubscriptionPlan;
  membership_role?: WorkspaceMembershipRole | null;
  status?: string;
  onboarding_status?: OnboardingStatus;
}

export interface OnboardingStatusResponse {
  organization_id: string;
  user_id: string;
  onboarding_status: OnboardingStatus;
  plan: SubscriptionPlan;
  can_activate_free: boolean;
  has_active_paid: boolean;
  intended_plan?: string;
  session_id?: string;
}

export interface SessionStatusResponse {
  session_id: string;
  checkout_session_id?: string | null;
  status: "complete" | "pending" | "canceled" | "failed" | "expired" | string;
  plan: SubscriptionPlan;
  is_active: boolean;
  provider?: "stripe" | "razorpay" | "dodo" | "none" | string;
  payment_status?: string | null;
  billing_interval?: "month" | "year" | string | null;
  currency?: "inr" | "usd" | string | null;
  amount?: number | null;
  subscription_status?: string | null;
}

export interface CheckoutSessionResponse {
  checkout_url?: string | null;
  session_id: string;
  provider: "stripe" | "razorpay" | "dodo" | string;
  subscription_id?: string | null;
  key_id?: string | null;
  amount?: number | null;
  currency?: string | null;
  plan?: string | null;
  interval?: string | null;
}

export interface BillingPlanCatalogItem {
  plan: "free" | "basic" | "pro" | "agency" | string;
  name: string;
  currency: "inr" | "usd" | string;
  provider: "none" | "razorpay" | "dodo" | string;
  monthly_amount: number;
  yearly_amount: number;
  currency_symbol: string;
}

export interface BillingPlansCatalogResponse {
  currency: "inr" | "usd" | string;
  provider: "razorpay" | "dodo" | string;
  plans: BillingPlanCatalogItem[];
}

export interface VerifyPaymentPayload {
  razorpay_payment_id: string;
  razorpay_subscription_id: string;
  razorpay_signature: string;
}

export interface VerifyPaymentResult {
  status: string;
  plan: string;
  is_active: boolean;
  subscription_id: string;
}


export interface ScanCheck {
  id: string;
  check_type: string;
  name: string;
  status: CheckStatus;
  severity: Severity;
  score_impact: number;
  title: string;
  summary: string;
  why_it_matters?: string;
  how_to_fix?: string;
  estimated_fix_minutes: number;
  documentation_url?: string;
  evidence?: string;
  confidence: number;
  is_locked?: boolean;
}

export interface ScoreCategoryBreakdown {
  score: number;
  max_score: number;
  deductions: number;
  passed_checks: number;
  total_checks: number;
}

export interface Scan {
  id: string;
  website_id?: string;
  domain: string;
  normalized_domain: string;
  target_ip?: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  scan_type: "public" | "manual" | "monitoring" | "deep";
  score?: number;
  risk_level?: RiskLevel;
  score_breakdown?: Record<string, ScoreCategoryBreakdown>;
  passed_checks_count: number;
  total_checks_count: number;
  scan_duration_ms?: number;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  created_at: string;
  checks?: ScanCheck[];
  unlocked_findings?: ScanCheck[];
  locked_findings_count?: number;
  is_premium_locked?: boolean;
  scan_metadata?: DeepScanMetadata | Record<string, any>;
}

export interface CrawledPageSummary {
  url: string;
  final_url: string;
  depth: number;
  status_code?: number;
  content_type: string;
  elapsed_ms: number;
  is_https: boolean;
  title?: string;
  headers_count: number;
  cookies_count: number;
  forms_count: number;
  resources_count: number;
  error?: string;
}

export interface DeepScanMetadata {
  pages_discovered: number;
  pages_crawled: number;
  pages_skipped: number;
  crawl_depth: number;
  severity_counts: {
    critical: number;
    high: number;
    medium: number;
    low: number;
    info: number;
  };
  skipped_urls: Array<{ url: string; reason: string }>;
  pages: CrawledPageSummary[];
  robots_txt?: {
    is_present: boolean;
    status_code?: number;
    disallow_rules_count: number;
    sitemaps_declared: string[];
  };
  sitemap_xml?: {
    is_present: boolean;
    status_code?: number;
    discovered_urls_count: number;
    is_index: boolean;
  };
  resources?: {
    total_resources: number;
    scripts_count: number;
    stylesheets_count: number;
    images_count: number;
    iframes_count: number;
    external_domains_count: number;
    external_domains: string[];
  };
  source_maps_detected?: Array<{ script_url: string; map_url: string; status_code?: number }>;
  technologies?: Array<{ name: string; category: string; confidence: string; page_count: number; sample_pages: string[] }>;
  // Phase F2 Additions
  deep_scan_version?: number;
  tls?: AdvancedTlsAnalysis;
  dns?: AdvancedDnsAnalysis;
  email_security?: AdvancedEmailSecurityAnalysis;
  hsts?: AdvancedHstsAnalysis;
  csp?: AdvancedCspAnalysis;
  security_headers_quality?: AdvancedSecurityHeadersQuality;
  http_protocol?: AdvancedHttpProtocolAnalysis;
  // Phase F3 Additions
  frontend_security?: FrontendSecurityAnalysis;
  // Phase F4 Additions
  application_security?: ApplicationSecurityAnalysis;
  // Phase F5 Additions
  identity_security?: IdentitySecurityAnalysis;
  // Phase F6 Additions
  infrastructure_security?: InfrastructureSecurityAnalysis;
  // Phase F7 Additions
  data_security?: DataSecurityAnalysis;
  // Phase F8 Additions
  risk_intelligence?: RiskIntelligenceData;
}

export interface AdvancedTlsAnalysis {
  valid: boolean;
  issuer?: string | null;
  issuer_organization?: string | null;
  issuer_common_name?: string | null;
  subject?: string | null;
  subject_common_name?: string | null;
  not_before?: string | null;
  not_after?: string | null;
  days_remaining?: number | null;
  san_list: string[];
  is_wildcard: boolean;
  hostname_matched: boolean;
  tls_version?: string | null;
  cipher_name?: string | null;
  cipher_bits?: number | null;
  has_forward_secrecy: boolean;
  alpn_selected?: string | null;
  supports_http2: boolean;
  key_algorithm?: string | null;
  key_size?: number | null;
  signature_algorithm?: string | null;
  serial_number?: string | null;
  error?: string | null;
  resolved_ip?: string | null;
}

export interface AdvancedDnsAnalysis {
  domain: string;
  a_records: string[];
  aaaa_records: string[];
  has_ipv6: boolean;
  mx_records: Array<{ host: string; priority: number }>;
  has_mx: boolean;
  ns_records: string[];
  ns_count: number;
  has_redundant_ns: boolean;
  caa_records: Array<{ tag: string; value: string; flags: number; queried_target?: string }>;
  caa_present: boolean;
  allowed_cas: string[];
  dnssec_enabled: boolean;
  error?: string | null;
}

export interface AdvancedEmailSecurityAnalysis {
  domain: string;
  spf: {
    is_present: boolean;
    raw?: string | null;
    all_qualifier?: string | null;
    mechanisms: string[];
    lookup_count: number;
    lookup_count_exceeded: boolean;
    has_multiple_records: boolean;
  };
  dmarc: {
    is_present: boolean;
    raw?: string | null;
    policy?: string | null;
    subdomain_policy?: string | null;
    percentage: number;
    rua: string[];
    ruf: string[];
    adkim?: string;
    aspf?: string;
  };
  error?: string | null;
}

export interface AdvancedHstsAnalysis {
  is_present: boolean;
  raw_header?: string | null;
  max_age_seconds?: number | null;
  includes_subdomains: boolean;
  preload: boolean;
  status: "strong" | "acceptable" | "weak" | "missing";
}

export interface AdvancedCspAnalysis {
  is_present: boolean;
  raw_header?: string | null;
  directives: Record<string, string[]>;
  has_unsafe_inline: boolean;
  has_unsafe_eval: boolean;
  has_wildcards: boolean;
  has_nonces_or_hashes: boolean;
  status: "robust" | "moderate" | "missing";
}

export interface AdvancedSecurityHeadersQuality {
  referrer_policy?: string | null;
  referrer_policy_status: "safe" | "insecure" | "missing";
  permissions_policy?: string | null;
  permissions_policy_apis_restricted: string[];
  coop?: string | null;
  corp?: string | null;
  coep?: string | null;
  x_content_type_options?: string | null;
}

export interface AdvancedHttpProtocolAnalysis {
  alpn_selected?: string | null;
  supports_http2: boolean;
  tls_version?: string | null;
  cipher_name?: string | null;
}

export interface JavaScriptAsset {
  url: string;
  host: string;
  is_external: boolean;
  third_party_category: string;
  is_cdn: boolean;
  has_sri: boolean;
  sri_valid: boolean;
  integrity?: string | null;
  crossorigin?: string | null;
  bytes?: number;
}

export interface DiscoveredEndpoint {
  endpoint: string;
  category: "AUTH" | "ADMIN" | "USER" | "GRAPHQL" | "WEBSOCKET" | "PAYMENT" | "INTERNAL" | "GENERAL_API" | string;
  type: "REST" | "GRAPHQL" | "WEBSOCKET" | "ROUTE" | string;
  source: string;
}

export interface SecretExposureItem {
  secret_type: string;
  category: string;
  masked_value: string;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | string;
  sources: string[];
}

export interface ThirdPartyProvider {
  host: string;
  category: string;
  is_cdn: boolean;
  has_sri: boolean;
  script_count: number;
}

export interface FrontendSecurityAnalysis {
  javascript?: {
    total_scripts: number;
    first_party_scripts: number;
    third_party_scripts: number;
    scripts_analyzed: number;
    inline_scripts_analyzed: number;
    total_bytes_analyzed: number;
    sri_enforced_count: number;
    cdn_scripts_count: number;
    cdn_scripts_missing_sri: number;
    scripts: JavaScriptAsset[];
  };
  endpoints?: {
    total_discovered: number;
    categories: Record<string, number>;
    insecure_websocket_count: number;
    admin_routes_count: number;
    items: DiscoveredEndpoint[];
  };
  secrets?: {
    secrets_detected_count: number;
    high_confidence_count: number;
    items: SecretExposureItem[];
  };
  third_party?: {
    total_external_hosts: number;
    providers: ThirdPartyProvider[];
  };
  storage?: {
    has_auth_tokens: boolean;
    service_workers_count: number;
    service_workers: string[];
    storage_items_count: number;
    sample_items: Array<{ storage_type: string; key: string; is_auth_related: boolean; source: string }>;
  };
  dom_security?: {
    sinks_count: number;
    postmessage_missing_origin: boolean;
    sinks: Array<{ sink: string; count: number; severity: string; description: string; source: string }>;
  };
  source_maps?: {
    maps_checked: number;
    exposed_maps_count: number;
    has_embedded_source_code: boolean;
    embedded_files_count: number;
    internal_paths: string[];
    sample_sources: string[];
    details: Array<{
      script_url: string;
      map_url: string;
      status_code: number;
      sources_count: number;
      has_embedded_code: boolean;
      embedded_files_count: number;
      internal_paths: string[];
      sample_sources: string[];
      secrets_detected_count: number;
    }>;
  };
  configuration?: {
    internal_ips_count: number;
    internal_ips: string[];
    framework_envs_count: number;
    sensitive_envs: string[];
  };
}

export interface ApplicationSecurityEndpoint {
  url: string;
  method: string;
  status_code?: number | null;
  content_type?: string | null;
  category: "AUTH" | "ADMIN" | "USER" | "GRAPHQL" | "WEBSOCKET" | "PAYMENT" | "INTERNAL" | "GENERAL_API" | string;
  source: string;
}

export interface CorsEvaluationItem {
  url: string;
  cors_enabled: boolean;
  allow_origin?: string | null;
  allow_credentials?: boolean;
  allow_methods: string[];
  allow_headers: string[];
  max_age?: number | null;
  expose_headers: string[];
  is_wildcard: boolean;
  is_null_origin: boolean;
  wildcard_with_credentials: boolean;
  reflects_origin: boolean;
  issues: string[];
}

export interface HttpMethodAnalysisItem {
  url: string;
  allowed_methods: string[];
  dangerous_methods: string[];
  has_trace: boolean;
  has_track: boolean;
  has_delete: boolean;
  has_put: boolean;
  allow_header?: string | null;
}

export interface ErrorInspectionItem {
  url: string;
  status_code: number;
  stack_traces: Array<{ pattern: string; snippet: string }>;
  database_errors: Array<{ pattern: string; snippet: string }>;
  debug_pages: Array<{ pattern: string; snippet: string }>;
  internal_paths: Array<{ pattern: string; snippet: string }>;
}

export interface CacheEvaluationItem {
  url: string;
  cache_control?: string | null;
  is_cacheable: boolean;
  is_public: boolean;
  has_no_store: boolean;
  has_private: boolean;
  max_age?: number | null;
  issues: string[];
}

export interface ApiDocSpecItem {
  url: string;
  type: "openapi_v3" | "swagger_v2" | "raw_docs" | string;
  title?: string | null;
  version?: string | null;
  endpoints_declared: number;
  internal_server_urls: string[];
  exposed_parameters_count: number;
  has_auth_declarations: boolean;
  auth_types: string[];
}

export interface RedirectParameterItem {
  url: string;
  param_name: string;
  param_value: string;
}

export interface DirectoryListingItem {
  url: string;
  server?: string | null;
  files_detected_count: number;
  sample_files: string[];
}

export interface BackupFileItem {
  url: string;
  filename: string;
  status_code: number;
  size_bytes?: number;
}

export interface ApplicationSecurityAnalysis {
  status: string;
  requests_executed: number;
  endpoints: ApplicationSecurityEndpoint[];
  endpoints_count: number;
  cors: {
    configurations_count: number;
    evaluations: CorsEvaluationItem[];
  };
  http_methods: {
    analyses: HttpMethodAnalysisItem[];
    dangerous_methods_observed: boolean;
  };
  authentication?: {
    login_endpoints: string[];
    register_endpoints: string[];
    password_reset_endpoints: string[];
    csrf_tokens_observed: boolean;
    jwt_in_query_observed: boolean;
    auth_endpoints_count: number;
  };
  authorization_signals?: Array<{
    url: string;
    signal_type: string;
    details: string;
  }>;
  api_docs: {
    discovered_count: number;
    specs: ApiDocSpecItem[];
  };
  errors: {
    inspected_responses_count: number;
    stack_traces_count: number;
    database_errors_count: number;
    debug_pages_count: number;
    internal_paths_count: number;
  };
  cache: {
    observations_count: number;
    sensitive_cached_count: number;
  };
  server_disclosure?: {
    raw_server?: string | null;
    server_software?: string | null;
    server_version?: string | null;
    has_detailed_version: boolean;
    framework_headers: Record<string, string>;
  };
  redirects?: {
    parameters_detected_count: number;
    parameters: RedirectParameterItem[];
  };
  directory_exposure?: {
    listings_count: number;
    listings: DirectoryListingItem[];
    backup_files_count: number;
    backup_files: BackupFileItem[];
  };
  health_metrics?: {
    endpoints: string[];
    disclosed_info: Array<{
      url: string;
      disclosed_technologies: string[];
    }>;
  };
  graphql?: {
    endpoints: string[];
    introspection_status: string;
    query_errors_observed: boolean;
    types_count: number;
  };
  rate_limiting?: {
    has_standard_headers: boolean;
    has_legacy_headers: boolean;
    observed_headers: Record<string, string>;
  };
  security_txt?: {
    is_present: boolean;
    contacts: string[];
    encryption?: string | null;
    canonical?: string | null;
    policy?: string | null;
    hiring?: string | null;
    acknowledgments?: string | null;
    expires?: string | null;
  };
}

// ============================================================================
// Phase F5: Identity, Session, Authorization & Business Logic Interfaces
// ============================================================================

export interface AuthEndpointItem {
  url: string;
  category: "LOGIN" | "REGISTER" | "LOGOUT" | "SESSION" | "PASSWORD_RESET" | "PASSWORD_CHANGE" | "MFA" | "OAUTH" | "OIDC" | "SAML" | "TOKEN" | "ADMIN_AUTH" | "ACCOUNT" | string;
}

export interface PasswordFormAnalysisItem {
  page_url: string;
  action: string;
  resolved_action_url: string;
  method: string;
  action_protocol: string;
  is_external: boolean;
  has_password: boolean;
  is_insecure_cleartext: boolean;
  is_get_method: boolean;
  issues: string[];
}

export interface AccountRecoveryAnalysis {
  reset_endpoints: string[];
  reset_endpoints_count: number;
  reset_tokens_found: Array<{ url: string; parameter: string; masked_token: string }>;
  exposed_tokens_count: number;
  enumeration_signals: Array<{ url: string; signal: string }>;
  enumeration_signals_count: number;
  password_policy: {
    observed: boolean;
    rules: string[];
    sample_url?: string;
  };
}

export interface MfaSignals {
  detected: boolean;
  mfa_detected: boolean;
  methods: string[];
  methods_observed: string[];
  methods_count: number;
  sample_pages: string[];
}

export interface SessionCookieItem {
  name: string;
  secure: boolean;
  is_secure: boolean;
  http_only: boolean;
  is_http_only: boolean;
  same_site?: "Strict" | "Lax" | "None" | null;
  domain?: string | null;
  path?: string | null;
  is_persistent: boolean;
  sample_page?: string;
  issues?: string[];
}

export interface SessionSecurityAnalysis {
  auth_cookies_count: number;
  session_cookies: SessionCookieItem[];
  cookies: SessionCookieItem[];
  insecure_session_cookies_count: number;
  missing_httponly_count: number;
  missing_secure_count: number;
}

export interface CsrfFormEvaluationItem {
  page_url: string;
  action: string;
  method: string;
  has_csrf_token: boolean;
  token_field?: string | null;
  is_sensitive: boolean;
  is_protected: boolean;
  samesite_cookie_defense: boolean;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
}

export interface CsrfProtectionAnalysis {
  forms_evaluated_count: number;
  evaluated_forms_count: number;
  protected_forms_count: number;
  unprotected_sensitive_forms_count: number;
  samesite_cookie_defense: boolean;
  forms: CsrfFormEvaluationItem[];
}

export interface OidcConfiguration {
  url: string;
  issuer?: string | null;
  authorization_endpoint?: string | null;
  token_endpoint?: string | null;
  jwks_uri?: string | null;
  userinfo_endpoint?: string | null;
  scopes_supported: string[];
  response_types_supported: string[];
  grant_types_supported: string[];
  code_challenge_methods_supported: string[];
  has_pkce_s256: boolean;
  has_implicit_flow: boolean;
  has_password_grant: boolean;
}

export interface OAuthRedirectUriItem {
  source_url: string;
  parameter: string;
  redirect_uri: string;
  is_insecure_http: boolean;
  is_wildcard: boolean;
}

export interface SamlMetadataAnalysis {
  url: string;
  entity_id?: string | null;
  sso_services_count: number;
  sso_services: Array<{ binding: string; location: string }>;
}

export interface OAuthOidcAnalysis {
  oidc_discovered: boolean;
  oidc_configuration?: OidcConfiguration | null;
  oauth_redirects: OAuthRedirectUriItem[];
  saml_discovered: boolean;
  saml_metadata?: SamlMetadataAnalysis | null;
}

export interface AuthorizationAnalysis {
  roles_identified: string[];
  roles_observed: string[];
  roles_count: number;
  admin_routes_count: number;
  admin_endpoints_count: number;
  admin_endpoints: string[];
  object_routes_count: number;
  object_routes: string[];
  tenant_signals_count: number;
  tenant_signals: string[];
}

export interface BusinessLogicAnalysis {
  categorized_workflows: Record<string, string[]>;
  magic_links_found: Array<{ url: string; parameter: string; masked_token: string }>;
  payment_endpoints_count: number;
  payment_endpoints: string[];
  role_change_endpoints_count: number;
  role_change_endpoints: string[];
  refund_endpoints_count: number;
  refund_endpoints: string[];
  invitation_endpoints_count: number;
  invitation_endpoints: string[];
  approval_endpoints_count: number;
  approval_endpoints: string[];
  credit_endpoints_count: number;
  credit_endpoints: string[];
  magic_links_detected_count: number;
  magic_links: Array<{ url: string; parameter: string; masked_token: string }>;
}

export interface IdentitySecurityAnalysis {
  status: "completed" | "failed" | string;
  error?: string | null;
  requests_executed: number;
  auth_endpoints: AuthEndpointItem[];
  auth_endpoints_count: number;
  password_forms: PasswordFormAnalysisItem[];
  password_forms_count: number;
  passwords_in_urls: Array<{ url: string; parameter: string; masked_value: string }>;
  passwords_in_urls_count: number;
  account_recovery: AccountRecoveryAnalysis;
  mfa_signals: MfaSignals;
  session_security: SessionSecurityAnalysis;
  session_tokens_in_urls: Array<{ url: string; type: string; masked_token: string; param?: string }>;
  session_tokens_in_urls_count: number;
  csrf: CsrfProtectionAnalysis;
  oauth_oidc: OAuthOidcAnalysis;
  authorization: AuthorizationAnalysis;
  business_logic: BusinessLogicAnalysis;
}

// ============================================================================
// Phase F6: Infrastructure, Cloud, Deployment & Operational Security Interfaces
// ============================================================================

export interface InfrastructureProviderItem {
  provider: string;
  category: string;
  confidence: "high" | "medium" | "low" | string;
  evidence: string[];
}

export interface CdnSecurityData {
  detected: boolean;
  provider?: string | null;
  confidence: "high" | "medium" | "low" | string;
  cache_behavior?: string | null;
  edge_headers: string[];
  evidence: string[];
}

export interface CloudInfrastructureData {
  providers: string[];
  services: string[];
  is_serverless: boolean;
  serverless_services: string[];
  metadata_references_count: number;
  metadata_references: Array<{ service: string; source: string; context: string }>;
  evidence: string[];
}

export interface OriginExposureData {
  signal_detected: boolean;
  origin_hostnames: string[];
  origin_ips: string[];
  confidence: "high" | "medium" | "low" | string;
  signals_count: number;
  signals: Array<{ type: string; header?: string; value?: string; hostname?: string; description?: string; page_url?: string }>;
  evidence: string[];
}

export interface DeploymentArtifactItem {
  url: string;
  type: string;
  description: string;
  sample?: string;
}

export interface DeploymentPlatformData {
  platform?: string | null;
  confidence: "high" | "medium" | "low" | string;
  evidence: string[];
  git_exposed: boolean;
  artifacts_count: number;
  artifacts: DeploymentArtifactItem[];
}

export interface EnvironmentExposureItem {
  type: "staging" | "development" | "preview" | "qa" | string;
  confidence: string;
  evidence: string[];
}

export interface EnvironmentExposureSummary {
  detected_count: number;
  environments: EnvironmentExposureItem[];
  internal_references_count: number;
  localhost_references_count: number;
}

export interface CloudStorageEndpointItem {
  url: string;
  provider: string;
  bucket: string;
  is_sensitive: boolean;
  page_url?: string;
}

export interface OperationalSurfaceItem {
  url: string;
  type: string;
  description: string;
  is_sensitive: boolean;
}

export interface OperationalExposureData {
  surfaces_count: number;
  surfaces: OperationalSurfaceItem[];
  management_routes_count: number;
  management_routes: string[];
  monitoring_tools: string[];
  metrics_exposed: boolean;
  debug_exposed: boolean;
  sensitive_actuators_count: number;
}

export interface DnsRelationshipData {
  ipv4_addresses: string[];
  ipv6_addresses: string[];
  ipv6_enabled: boolean;
  inconsistencies: string[];
  cname_targets: string[];
  subdomain_relationships: Array<{ cname_target: string; provider: string }>;
  takeover_signals_count: number;
  takeover_signals: Array<{ provider: string; cname_target: string; target_domain: string; reason: string }>;
}

export interface ContainerSecurityData {
  kubernetes_detected: boolean;
  kubernetes_signals_count: number;
  kubernetes_signals: Array<{ type: string; match: string; source: string }>;
  docker_signals_count: number;
  docker_signals: Array<{ type: string; match: string; source: string }>;
}

export interface InfrastructureSecurityAnalysis {
  status: "completed" | "failed" | string;
  error?: string | null;
  requests_executed: number;
  infrastructure: {
    primary_provider?: string | null;
    category?: string;
    confidence?: string;
    all_detected_providers?: InfrastructureProviderItem[];
    evidence?: string[];
  };
  cdn: CdnSecurityData;
  cloud: CloudInfrastructureData;
  origin: OriginExposureData;
  deployment: DeploymentPlatformData;
  environments: EnvironmentExposureItem[];
  environment_summary: EnvironmentExposureSummary;
  storage: CloudStorageEndpointItem[];
  containers: ContainerSecurityData;
  operational_exposure: OperationalExposureData;
  dns_relationships: DnsRelationshipData;
  subdomain_relationships: Array<{ cname_target: string; provider: string }>;
  takeover_signals: Array<{ provider: string; cname_target: string; target_domain: string; reason: string }>;
  summary: {
    total_findings: number;
    primary_provider?: string | null;
    cdn_detected: boolean;
    cdn_provider?: string | null;
    deployment_platform?: string | null;
    git_exposed: boolean;
    environments_detected_count: number;
    storage_endpoints_count: number;
    operational_surfaces_count: number;
  };
}

// ============================================================================
// Phase F7: Data Security, Privacy & Sensitive Information Exposure Interfaces
// ============================================================================

export interface PiiPersonalEmailItem {
  masked_email: string;
  page_url: string;
  context?: string;
}

export interface PiiGenericEmailItem {
  masked_email: string;
  page_url: string;
}

export interface PiiPhoneNumberItem {
  masked_phone: string;
  country_hint?: string;
  page_url: string;
}

export interface PiiGovernmentIdItem {
  type: string;
  masked_id: string;
  country: string;
  page_url: string;
}

export interface PiiTelemetryData {
  personal_emails_count: number;
  generic_emails_count: number;
  phone_numbers_count: number;
  government_ids_count: number;
  personal_emails: PiiPersonalEmailItem[];
  generic_emails: PiiGenericEmailItem[];
  phone_numbers: PiiPhoneNumberItem[];
  government_ids: PiiGovernmentIdItem[];
  error?: string;
}

export interface FinancialCardItem {
  card_brand: string;
  masked_number: string;
  page_url: string;
}

export interface FinancialIbanItem {
  masked_iban: string;
  country_code: string;
  page_url: string;
}

export interface FinancialCvvSignalItem {
  label: string;
  page_url: string;
}

export interface FinancialTelemetryData {
  cards_detected_count: number;
  ibans_detected_count: number;
  cvv_exposed: boolean;
  cards: FinancialCardItem[];
  ibans: FinancialIbanItem[];
  cvv_signals: FinancialCvvSignalItem[];
  error?: string;
}

export interface SensitiveHealthItem {
  condition_term: string;
  context_type: string;
  page_url: string;
}

export interface SensitiveLocationItem {
  latitude: number;
  longitude: number;
  page_url: string;
}

export interface SensitiveAuthItem {
  type: string;
  masked_value: string;
  page_url: string;
}

export interface SensitiveTelemetryData {
  health_data_count: number;
  location_data_count: number;
  authentication_data_count: number;
  health_records: SensitiveHealthItem[];
  locations: SensitiveLocationItem[];
  auth_records: SensitiveAuthItem[];
  error?: string;
}

export interface ApiSensitiveFieldItem {
  url: string;
  field_name: string;
  category: string;
  masked_sample: string;
}

export interface ApiMinimizationSignalItem {
  url: string;
  message: string;
}

export interface ApiCacheExposureItem {
  url: string;
  cache_control: string;
}

export interface ApiMinimizationData {
  endpoints_analyzed_count: number;
  sensitive_fields_observed_count: number;
  sensitive_fields: ApiSensitiveFieldItem[];
  minimization_signals_count: number;
  minimization_signals: ApiMinimizationSignalItem[];
  cache_exposure_count: number;
  cache_exposures: ApiCacheExposureItem[];
  error?: string;
}

export interface UrlSensitiveParamItem {
  url: string;
  param_name: string;
  masked_value: string;
  category: string;
}

export interface UrlReferrerRiskItem {
  url: string;
  sensitive_param: string;
  referrer_policy?: string;
}

export interface UrlDataTelemetry {
  pii_in_urls_count: number;
  secrets_in_urls_count: number;
  referrer_leakage_risks_count: number;
  pii_parameters: UrlSensitiveParamItem[];
  secret_parameters: UrlSensitiveParamItem[];
  referrer_risks: UrlReferrerRiskItem[];
  error?: string;
}

export interface FormEvaluationItem {
  action: string;
  method: string;
  is_sensitive: boolean;
  fields_count: number;
  sensitive_fields: string[];
  excessive_warning?: string;
  page_url: string;
}

export interface FormDataTelemetry {
  forms_analyzed_count: number;
  forms_with_sensitive_fields_count: number;
  excessive_collection_forms_count: number;
  form_evaluations: FormEvaluationItem[];
  error?: string;
}

export interface DocumentMetadataItem {
  url: string;
  type: string;
  author?: string;
  producer?: string;
  internal_paths: string[];
}

export interface DocumentExposedFileItem {
  url: string;
  type: string;
  size_bytes?: number;
  content_sample?: string;
}

export interface DocumentTelemetryData {
  analyzed_documents_count: number;
  documents_with_internal_metadata_count: number;
  exposed_data_files_count: number;
  documents: DocumentMetadataItem[];
  exposed_files: DocumentExposedFileItem[];
  error?: string;
}

export interface PrivacyTelemetryData {
  policy_present: boolean;
  policy_url?: string;
  gdpr_rights_mentioned: boolean;
  ccpa_mentioned: boolean;
  retention_period_disclosed: boolean;
  data_deletion_disclosed: boolean;
  access_request_disclosed: boolean;
  dpo_or_contact_email_present: boolean;
  dpo_contact?: string;
  disclosures_found: string[];
  error?: string;
}

export interface TrackerItem {
  name: string;
  category: string;
  domain: string;
  purpose: string;
}

export interface TrackingTelemetryData {
  consent_banner_detected: boolean;
  cmp_provider?: string;
  trackers_detected_count: number;
  tracker_categories: Record<string, number>;
  trackers: TrackerItem[];
  session_recording_detected: boolean;
  session_recording_tools: string[];
  advertising_trackers_detected: boolean;
  advertising_tools: string[];
  cookies_classified_count: number;
  cookies_by_purpose: Record<string, number>;
  tracker_before_consent_observed: boolean;
  error?: string;
}

export interface PrivacyPostureMatrix {
  pii_exposure: string;
  financial_exposure: string;
  health_exposure: string;
  auth_exposure: string;
  privacy_policy: string;
  consent_mechanism: string;
  tracking_activity: string;
  public_documents: string;
}

export interface DataSecuritySummary {
  has_pii: boolean;
  has_financial_leak: boolean;
  has_health_leak: boolean;
  has_auth_leak: boolean;
  privacy_policy_present: boolean;
  consent_banner_present: boolean;
  active_trackers_count: number;
  total_data_findings: number;
}

export interface DataSecurityAnalysis {
  status: "completed" | "failed" | string;
  error?: string | null;
  requests_executed: number;
  pii: PiiTelemetryData;
  financial: FinancialTelemetryData;
  sensitive_data: SensitiveTelemetryData;
  api_minimization: ApiMinimizationData;
  url_exposure: UrlDataTelemetry;
  forms: FormDataTelemetry;
  documents: DocumentTelemetryData;
  privacy: PrivacyTelemetryData;
  tracking_and_consent: TrackingTelemetryData;
  posture_matrix: PrivacyPostureMatrix;
  summary: DataSecuritySummary;
}

// ============================================================================
// Phase F8: Advanced Security Correlation, Attack-Surface Risk Graph & Executive Posture
// ============================================================================

export interface SecurityGraphNode {
  id: string;
  type: string;
  label: string;
  phase?: string | null;
  finding_ids: string[];
  metadata: Record<string, any>;
}

export interface SecurityGraphEdge {
  source: string;
  target: string;
  relationship: string;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
  label: string;
}

export interface SecurityGraphData {
  nodes: SecurityGraphNode[];
  edges: SecurityGraphEdge[];
  node_count: number;
  edge_count: number;
  graph_truncated: boolean;
  max_nodes_configured?: number;
  max_edges_configured?: number;
}

export interface AttackSurfaceMetrics {
  public_endpoints: number;
  api_endpoints: number;
  admin_surfaces: number;
  auth_surfaces: number;
  sensitive_data_surfaces: number;
  documents: number;
  third_party_integrations: number;
  cloud_components: number;
  exposed_infrastructure: number;
}

export interface ExposureConcentration {
  concentration_detected: boolean;
  concentrated_domain?: string | null;
  concentration_percentage: number;
  message: string;
  domain_distribution: Record<string, number>;
}

export interface HighAttentionAsset {
  asset: string;
  display_label: string;
  findings_count: number;
  highest_severity: "critical" | "high" | "medium" | "low" | "info" | string;
  categories: string[];
  source_phases: string[];
  risk_score_weight: number;
  sample_finding: string;
}

export interface AttackSurfaceSummary {
  metrics: AttackSurfaceMetrics;
  exposure_concentration: ExposureConcentration;
  high_attention_assets_count: number;
  high_attention_assets: HighAttentionAsset[];
}

export interface RiskChainItem {
  chain_id: string;
  check_type: string;
  title: string;
  description: string;
  severity: "critical" | "high" | "medium" | "low" | "info" | string;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
  source_phases: string[];
  affected_assets: string[];
  evidence_findings: string[];
  evidence_count: number;
  recommendation: string;
  metadata?: Record<string, any>;
}

export interface RootCauseItem {
  id: string;
  title: string;
  description: string;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
  severity: "critical" | "high" | "medium" | "low" | "info" | string;
  findings_count: number;
  affected_findings: string[];
  affected_assets: string[];
  recommended_action: string;
  metadata?: Record<string, any>;
}

export interface PriorityActionItem {
  action_id: string;
  title: string;
  reason: string;
  priority: "IMMEDIATE" | "HIGH_PRIORITY" | "NORMAL" | "IMPROVEMENT" | string;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
  affected_findings: string[];
  affected_assets: string[];
  article_slug?: string | null;
  estimated_minutes: number;
  priority_score: number;
}

export interface RemediationRoadmap {
  immediate: PriorityActionItem[];
  short_term: PriorityActionItem[];
  medium_term: PriorityActionItem[];
  long_term: PriorityActionItem[];
}

export interface PostureDimensionItem {
  rating: string;
  status: string;
  summary: string;
}

export interface PositiveSignalItem {
  dimension: string;
  title: string;
  detail: string;
}

export interface ExecutivePostureData {
  overall_score: number;
  risk_level: string;
  score_explanation: string;
  posture_dimensions: Record<string, PostureDimensionItem>;
  positive_signals: PositiveSignalItem[];
  positive_signals_count: number;
  limitations: string[];
}

export interface RiskIntelligenceData {
  status: "completed" | "failed" | "partial" | string;
  deep_scan_version: number;
  executive_posture: ExecutivePostureData;
  attack_surface: AttackSurfaceSummary;
  risk_chains: RiskChainItem[];
  risk_chains_count: number;
  root_causes: RootCauseItem[];
  root_causes_count: number;
  priority_actions: PriorityActionItem[];
  priority_actions_count: number;
  remediation_roadmap: RemediationRoadmap;
  remediation_groups: Record<string, Array<{ finding_id?: string; title?: string; severity?: string; canonical_category?: string }>>;
  graph: SecurityGraphData;
  positive_signals: PositiveSignalItem[];
  score_context: {
    score: number;
    risk_level: string;
    explanation: string;
  };
  errors?: string[] | null;
}

export interface MonitoringIncident {
  id: string;
  website_id: string;
  organization_id: string;
  status: "open" | "recovered";
  opened_at: string;
  recovered_at?: string | null;
  last_checked_at: string;
  opening_scan_id?: string | null;
  recovery_scan_id?: string | null;
  failure_count: number;
  failure_reason_code: string;
  failure_summary: string;
  down_notification_sent_at?: string | null;
  recovery_notification_sent_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface MonitoringConfig {
  id: string;
  website_id: string;
  organization_id: string;
  is_active: boolean;
  frequency: "weekly" | "daily";
  last_run_at?: string;
  next_run_at?: string;
  status: "active" | "failing" | "error" | "paused";
  last_scan_id?: string;
  last_success_at?: string;
  last_failure_at?: string;
  last_error?: string;
  execution_state?: "idle" | "queued" | "running" | "completed" | "failed" | "retry_pending";
  last_dispatched_at?: string;
  last_scan_started_at?: string;
  retry_count?: number;
  availability_status?: "unknown" | "up" | "degraded" | "down" | string;
  consecutive_down_count?: number;
  is_overdue?: boolean;
  created_at: string;
  updated_at: string;
}

export interface Website {
  id: string;
  organization_id: string;
  name: string;
  domain: string;
  normalized_domain: string;
  status: string;
  last_scan_id?: string;
  last_scan_score?: number;
  last_scan_risk?: RiskLevel;
  last_scan_at?: string | null;
  critical_issues_count?: number;
  warning_issues_count?: number;
  is_verified?: boolean;
  monitoring_enabled: boolean;
  monitoring_frequency?: "weekly" | "daily";
  monitoring?: MonitoringConfig;
  active_incident?: MonitoringIncident | null;
  created_at: string;
  updated_at: string;
}

export interface TeamInvitation {
  id: string;
  organization_id: string;
  invited_email: string;
  role: "admin" | "member" | "viewer";
  status: "pending" | "accepted" | "revoked" | "expired";
  expires_at: string;
  accepted_at?: string | null;
  revoked_at?: string | null;
  resend_count: number;
  last_sent_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface TeamInvitationAcceptResponse {
  status: string;
  organization_id: string;
  organization_name: string;
  role: string;
  member: {
    id: string;
    user_id: string;
    email: string;
    name?: string | null;
    role: string;
    created_at: string;
  };
}

export interface SupportTicketItem {
  id: string;
  subject: string;
  message: string;
  status: "open" | "pending" | "closed" | string;
  priority: string;
  created_at: string;
  updated_at?: string | null;
}

export interface SupportTicketMessage {
  id: string;
  ticket_id: string;
  author_type: "customer" | "staff" | "system" | string;
  author_name?: string | null;
  visibility: "public";
  body: string;
  created_at: string;
}

export interface SupportTicketDetail extends SupportTicketItem {
  messages: SupportTicketMessage[];
}

export interface AdminSupportTicketMessage {
  id: string;
  ticket_id: string;
  author_user_id?: string | null;
  author_email?: string | null;
  author_name?: string | null;
  author_type: "customer" | "staff" | "system" | string;
  visibility: "public" | "internal";
  body: string;
  created_at: string;
}

export interface BulkImportRowResult {
  domain: string;
  name: string;
  status: "imported" | "duplicate" | "invalid" | "limit_reached" | string;
  reason?: string | null;
}

export interface BulkImportResponse {
  total_processed: number;
  imported_count: number;
  skipped_count: number;
  results: BulkImportRowResult[];
}

export interface NotificationPreferences {
  email_alerts: boolean;
  weekly_digest: boolean;
  ssl_expiry: boolean;
  score_drop: boolean;
  critical_finding: boolean;
}

export interface NotificationPreferencesResponse {
  status?: string;
  preferences: NotificationPreferences;
}

export interface UserProfile {
  id: string;
  firebase_uid: string;
  email: string;
  name?: string;
  role: UserRole;
  membership_role?: WorkspaceMembershipRole | null;
  organization_id?: string;
  avatar_url?: string;
  is_active: boolean;
  notification_preferences?: Partial<NotificationPreferences> | null;
  created_at: string;
}

export interface Organization {
  id: string;
  name: string;
  type: "personal" | "agency";
  owner_id?: string;
  logo_url?: string;
  brand_name?: string;
  primary_color?: string;
  footer_text?: string;
  created_at: string;
}

export interface AlertItem {
  id: string;
  organization_id: string;
  website_id?: string;
  scan_id?: string;
  fingerprint?: string;
  type: string;
  severity: Severity;
  title: string;
  message: string;
  status: "unread" | "read" | "dismissed";
  sent_at?: string;
  created_at: string;
}

export interface AlertSummaryResponse {
  unread_count: number;
  active_count: number;
  alerts: AlertItem[];
}

export interface AlertMarkAllReadResponse {
  status: string;
  updated_count: number;
}

export interface GlobalSearchWebsiteItem {
  id: string;
  name: string;
  domain: string;
  normalized_domain: string;
  status: string;
  last_scan_id?: string | null;
  last_scan_score?: number | null;
  last_scan_risk?: string | null;
  monitoring_enabled: boolean;
}

export interface GlobalSearchReportItem {
  scan_id: string;
  website_id?: string | null;
  domain: string;
  scan_type: string;
  status: string;
  score?: number | null;
  risk_level?: string | null;
  report_number?: string | null;
  created_at: string;
}

export interface GlobalSearchIssueItem {
  check_id: string;
  scan_id: string;
  website_id: string;
  domain: string;
  check_type: string;
  name: string;
  title: string;
  status: string;
  severity: string;
  summary?: string | null;
  created_at: string;
}

export interface GlobalSearchResponse {
  query: string;
  websites: GlobalSearchWebsiteItem[];
  reports: GlobalSearchReportItem[];
  issues: GlobalSearchIssueItem[];
}

export interface DashboardOverviewKpis {
  average_score: number | null;
  scored_websites_count: number;
  score_status_label?: string | null;
  registered_websites_count: number;
  monitored_websites_count: number;
  verified_websites_count: number;
  active_critical_issues_count: number;
  affected_critical_websites_count: number;
  critical_destination_website_id?: string | null;
  ssl_expiring_alerts_count: number;
  ssl_expiring_websites_count: number;
  nearest_ssl_days_remaining?: number | null;
  locked_findings_hidden: boolean;
}

export interface DashboardHealthSummary {
  secure: number;
  warnings: number;
  critical: number;
  total_evaluated: number;
  evaluated_websites_count: number;
  locked_findings_excluded: number;
}

export interface DashboardTrendPoint {
  date: string;
  average_score: number;
  scan_count: number;
  website_count: number;
  min_score: number;
  max_score: number;
  domains: string[];
}

export interface DashboardWebsiteSummaryItem {
  id: string;
  name: string;
  domain: string;
  normalized_domain: string;
  status: string;
  monitoring_enabled: boolean;
  monitoring_frequency?: string | null;
  monitoring_status?: string | null;
  availability_status?: string | null;
  last_scan_id?: string | null;
  last_scan_score?: number | null;
  last_scan_risk?: string | null;
  last_scan_at?: string | null;
  critical_issues_count: number;
  warning_issues_count: number;
  is_verified: boolean;
}

export interface DashboardAlertItem {
  id: string;
  organization_id: string;
  website_id?: string | null;
  website_domain?: string | null;
  scan_id?: string | null;
  type: string;
  severity: Severity;
  title: string;
  message: string;
  status: "unread" | "read" | "dismissed";
  sent_at?: string | null;
  created_at: string;
}

export interface DashboardOverviewResponse {
  plan: string;
  retention_days: number;
  requested_days: number;
  effective_days: number;
  retention_restricted: boolean;
  kpis: DashboardOverviewKpis;
  health: DashboardHealthSummary;
  trend_points: DashboardTrendPoint[];
  websites: DashboardWebsiteSummaryItem[];
  recent_alerts: DashboardAlertItem[];
}

export interface MonitoringOverviewSummary {
  total_registered_websites: number;
  total_monitored_configured: number;
  monitoring_active: number;
  monitoring_paused: number;
  monitoring_failing: number;
  monitoring_running?: number;
  monitoring_overdue?: number;
  not_enrolled: number;
  upcoming_scheduled_scans: number;
  coverage_percent: number;
}

export interface MonitoringActivityItem {
  id: string;
  event_type:
    | "monitoring_enabled"
    | "monitoring_paused"
    | "monitoring_resumed"
    | "monitoring_updated"
    | "scheduled_scan_completed"
    | "scheduled_scan_failed"
    | string;
  title: string;
  status: string;
  website_id?: string | null;
  website_domain?: string | null;
  scan_id?: string | null;
  frequency?: string | null;
  detail?: string | null;
  timestamp: string;
}

export interface MonitoringOverviewResponse {
  plan: string;
  monitoring_allowed: boolean;
  max_frequency?: "weekly" | "daily" | string | null;
  max_websites: number;
  used_websites: number;
  summary: MonitoringOverviewSummary;
  websites: Website[];
  recent_activity: MonitoringActivityItem[];
  monitoring_alerts: DashboardAlertItem[];
}

export interface AlertOverviewSummary {
  total_all: number;
  total_active: number;
  unread_count: number;
  read_count: number;
  dismissed_count: number;
  critical_active_count: number;
  high_active_count: number;
  medium_warning_active_count: number;
  low_active_count: number;
  info_active_count: number;
}

export interface AlertFilterWebsiteOption {
  id: string;
  name: string;
  normalized_domain: string;
}

export interface AlertPortfolioItem {
  id: string;
  organization_id: string;
  website_id?: string | null;
  website_name?: string | null;
  website_domain?: string | null;
  scan_id?: string | null;
  scan_score?: number | null;
  scan_risk_level?: string | null;
  report_id?: string | null;
  report_number?: string | null;
  has_pdf_artifact?: boolean;
  type: string;
  severity: string;
  title: string;
  message: string;
  status: "unread" | "read" | "dismissed";
  sent_at?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface AlertOverviewResponse {
  summary: AlertOverviewSummary;
  websites: AlertFilterWebsiteOption[];
  total_matching: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: AlertPortfolioItem[];
}

export interface AlertRelatedFinding {
  check_id: string;
  check_type: string;
  title: string;
  status: string;
  severity: string;
  summary?: string | null;
  why_it_matters?: string | null;
  how_to_fix?: string | null;
  documentation_url?: string | null;
  evidence?: Record<string, unknown> | null;
}

export interface AlertDetailResponse {
  id: string;
  organization_id: string;
  website_id?: string | null;
  website_name?: string | null;
  website_domain?: string | null;
  scan_id?: string | null;
  scan_type?: string | null;
  scan_score?: number | null;
  scan_risk_level?: string | null;
  scan_created_at?: string | null;
  report_id?: string | null;
  report_number?: string | null;
  has_pdf_artifact?: boolean;
  type: string;
  severity: string;
  title: string;
  message: string;
  status: "unread" | "read" | "dismissed";
  sent_at?: string | null;
  created_at: string;
  updated_at?: string | null;
  related_findings: AlertRelatedFinding[];
  findings_redacted_by_plan: boolean;
}

export interface AlertBulkStatusResponse {
  status: string;
  updated_count: number;
}

export interface ReportsOverviewSummary {
  total_reports: number;
  reports_this_month: number;
  available_downloads: number;
  websites_with_reports: number;
}

export interface ReportWebsiteOption {
  id: string;
  name: string;
  normalized_domain: string;
}

export interface ReportEligibleScanOption {
  scan_id: string;
  website_id?: string | null;
  website_name?: string | null;
  website_domain: string;
  scan_type: string;
  score?: number | null;
  risk_level?: string | null;
  created_at: string;
  has_report: boolean;
  report_id?: string | null;
  report_number?: string | null;
}

export interface ReportPortfolioItem {
  id: string;
  report_number: string;
  title: string;
  organization_id?: string | null;
  website_id?: string | null;
  website_name?: string | null;
  website_domain?: string | null;
  scan_id: string;
  scan_type?: string | null;
  scan_status?: string | null;
  score?: number | null;
  risk_level?: string | null;
  scan_created_at?: string | null;
  created_at: string;
  updated_at?: string | null;
  file_size_bytes?: number | null;
  pdf_available: boolean;
  report_status: "available" | "missing_artifact";
  active_alert_count: number;
}

export interface ReportsOverviewResponse {
  plan: string;
  can_download_full_pdf: boolean;
  white_label_enabled: boolean;
  summary: ReportsOverviewSummary;
  websites: ReportWebsiteOption[];
  eligible_scans: ReportEligibleScanOption[];
  total_matching: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: ReportPortfolioItem[];
}

export interface ReportRelatedAlertItem {
  id: string;
  title: string;
  severity: string;
  status: string;
  type: string;
  created_at: string;
}

export interface ReportFindingItem {
  id: string;
  check_type: string;
  name: string;
  title: string;
  status: string;
  severity: string;
  score_impact: number;
  summary?: string | null;
  why_it_matters?: string | null;
  how_to_fix?: string | null;
  estimated_fix_minutes: number;
  documentation_url?: string | null;
  evidence?: string | null;
  is_locked: boolean;
}

export interface ReportDetailResponse {
  id: string;
  report_number: string;
  title: string;
  organization_id?: string | null;
  website_id?: string | null;
  website_name?: string | null;
  website_domain?: string | null;
  scan_id: string;
  scan_type?: string | null;
  scan_status?: string | null;
  score?: number | null;
  risk_level?: string | null;
  scan_created_at?: string | null;
  created_at: string;
  updated_at?: string | null;
  file_size_bytes?: number | null;
  pdf_available: boolean;
  report_status: "available" | "missing_artifact";
  plan_findings_redacted: boolean;
  locked_findings_count: number;
  findings: ReportFindingItem[];
  related_alerts: ReportRelatedAlertItem[];
}

export interface SubscriptionInfo {
  plan: UserRole;
  status: string;
  current_period_start?: string;
  current_period_end?: string;
  cancel_at_period_end: boolean;
  max_websites: number;
  max_scans_per_month: number;
  used_scans: number;
  used_websites: number;
  provider?: "stripe" | "razorpay" | "dodo" | "none" | string;
  currency?: "usd" | "inr" | string;
  amount_cents?: number | null;
  billing_interval?: "month" | "year" | string;
  provider_subscription_id?: string | null;
  razorpay_subscription_id?: string | null;
  stripe_subscription_id?: string | null;
}

export interface PaymentTransactionItem {
  id: string;
  created_at: string;
  provider: "stripe" | "razorpay" | "dodo" | string;
  provider_payment_id: string;
  provider_subscription_id?: string | null;
  amount: number;
  gross_amount_minor?: number | null;
  tax_amount_minor?: number | null;
  discount_amount_minor?: number | null;
  net_amount_minor?: number | null;
  currency: "inr" | "usd" | string;
  status: "succeeded" | "failed" | "refunded" | string;
  plan?: string | null;
  billing_interval?: "month" | "year" | string | null;
  payment_method?: string | null;
  invoice_url?: string | null;
  receipt_url?: string | null;
}

export interface PaymentHistoryResponse {
  items: PaymentTransactionItem[];
  total: number;
}

export interface MediaAsset {
  id: string;
  filename: string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  width?: number | null;
  height?: number | null;
  storage_key: string;
  public_url: string;
  optimized_url?: string | null;
  thumbnail_url?: string | null;
  alt_text?: string | null;
  caption?: string | null;
  checksum_sha256?: string | null;
  uploaded_by?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BlogCategory {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  post_count?: number;
  created_at?: string;
  updated_at?: string;
}

export interface BlogPostFAQ {
  id: string;
  blog_post_id: string;
  question: string;
  answer: string;
  display_order: number;
  created_at: string;
  updated_at?: string | null;
}

export interface BlogRedirect {
  id: string;
  blog_post_id: string;
  old_slug: string;
  target_slug: string;
  status_code: number;
  created_at: string;
}

export interface BlogAuthor {
  id: string;
  name: string;
  slug: string;
  bio?: string | null;
  avatar_url?: string | null;
  created_at?: string;
}

export interface BlogTag {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  post_count?: number;
  created_at?: string;
}

export interface BlogPostSummary {
  id: string;
  title: string;
  slug: string;
  excerpt?: string | null;
  seo_title?: string | null;
  published_at?: string | null;
  created_at?: string;
  updated_at?: string;
  category?: BlogCategory | null;
  featured_image?: string | null;
  featured_media?: MediaAsset | null;
  author?: BlogAuthor | null;
  tags?: BlogTag[];
  is_featured?: boolean;
  reading_time_minutes?: number;
}

export interface BlogPostListResponse {
  items: BlogPostSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface BlogPost {
  id: string;
  title: string;
  slug: string;
  excerpt?: string | null;
  content: string;
  reading_time_minutes?: number;
  featured_image?: string | null;
  featured_media_id?: string | null;
  featured_media?: MediaAsset | null;
  seo_title?: string | null;
  meta_description?: string | null;
  canonical_url?: string | null;
  og_image?: string | null;
  status: string;
  is_published?: boolean;
  is_featured?: boolean;
  published_at?: string | null;
  category_id?: string | null;
  category?: BlogCategory | null;
  author_id?: string | null;
  author?: BlogAuthor | null;
  tags?: BlogTag[];
  created_at: string;
  updated_at: string;
  faqs?: BlogPostFAQ[] | null;
  related_posts?: BlogPostSummary[] | null;
}

export interface Resource {
  id: string;
  title: string;
  slug: string;
  description: string;
  resource_type: string;
  category?: string | null;
  featured_image?: string | null;
  featured_media_id?: string | null;
  featured_media?: MediaAsset | null;
  file_url?: string | null;
  external_url?: string | null;
  content?: string | null;
  status: string;
  published_at?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface ResourceListResponse {
  items: Resource[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface ResourceSitemapItem {
  slug: string;
  title: string;
  published_at?: string | null;
  updated_at?: string | null;
}

export interface NewsletterSubscriber {
  id: string;
  email: string;
  status: string;
  source: string;
  subscribed_at: string;
  unsubscribed_at?: string | null;
  created_at: string;
}

export interface ContentAnalyticsEventCreate {
  event_name: string;
  content_type?: string | null;
  content_id?: string | null;
  path?: string | null;
  referrer?: string | null;
  source?: string | null;
  campaign?: string | null;
}

export interface TopContentMetric {
  content_id: string;
  content_type: string;
  views: number;
}

export interface SourceCampaignMetric {
  source?: string | null;
  campaign?: string | null;
  events: number;
}

export interface ContentAnalyticsSummary {
  time_window_days: number;
  total_article_views: number;
  total_resource_views: number;
  total_cta_clicks: number;
  total_newsletter_signups: number;
  top_articles: TopContentMetric[];
  top_resources: TopContentMetric[];
  event_counts?: Record<string, number>;
  funnel_summary?: Record<string, number>;
  top_tools?: TopContentMetric[];
  top_sources?: SourceCampaignMetric[];
}

export type BadgeVerificationStatus =
  | "verified"
  | "expired"
  | "revoked"
  | "eligible"
  | "ineligible"
  | "not_configured"
  | "not_found";

export interface BadgeEmbedSnippets {
  html: string;
  markdown: string;
}

export interface WebsiteBadgeStatus {
  website_id: string;
  domain: string;
  status: BadgeVerificationStatus;
  public_token?: string | null;
  verified_at?: string | null;
  expires_at?: string | null;
  verification_url?: string | null;
  badge_url?: string | null;
  embed_snippets?: BadgeEmbedSnippets | null;
  last_scan_id?: string | null;
  score?: number | null;
  risk_level?: RiskLevel | null;
}

export interface PublicVerificationResponse {
  domain: string;
  status: "verified" | "expired" | "revoked" | "not_found";
  verified_at?: string | null;
  expires_at?: string | null;
  verification_tier: string;
  badge_url: string;
  verification_url: string;
  disclaimer: string;
}

export interface EligibilityChecks {
  website_exists: boolean;
  authorized_website: boolean;
  scan_exists: boolean;
  scan_completed: boolean;
  scan_recent: boolean;
  score_available: boolean;
  minimum_score: boolean;
  critical_findings: boolean;
  high_findings: boolean;
  website_scan_match: boolean;
  domain_match: boolean;
  monitoring_match: boolean;
}

export interface PolicySummary {
  minimum_score: number;
  maximum_scan_age_days: number;
  verification_validity_days: number;
  disallow_critical_findings: boolean;
  disallow_high_findings: boolean;
  require_successful_scan: boolean;
  require_authorized_website: boolean;
  require_monitoring: boolean;
}

export interface BadgePolicy {
  id: string;
  name: string;
  description?: string | null;
  is_active: boolean;
  minimum_score: number;
  maximum_scan_age_days: number;
  verification_validity_days: number;
  disallow_critical_findings: boolean;
  disallow_high_findings: boolean;
  require_successful_scan: boolean;
  require_authorized_website: boolean;
  require_monitoring: boolean;
  created_at: string;
  updated_at: string;
}

export interface BadgePolicyUpdateInput {
  name?: string;
  description?: string;
  minimum_score?: number;
  maximum_scan_age_days?: number;
  verification_validity_days?: number;
  disallow_critical_findings?: boolean;
  disallow_high_findings?: boolean;
  require_successful_scan?: boolean;
  require_authorized_website?: boolean;
  require_monitoring?: boolean;
  is_active?: boolean;
}

export interface BadgeEligibilityResult {
  eligible: boolean;
  website_id?: string | null;
  scan_id?: string | null;
  score?: number | null;
  risk_level?: string | null;
  reasons: string[];
  checks: EligibilityChecks;
  policy: PolicySummary;
  evaluated_at: string;
}

export interface SecurityVerificationResponse {
  id: string;
  website_id: string;
  scan_id: string;
  policy_id?: string | null;
  status: string;
  public_token: string;
  score: number;
  risk_level?: string | null;
  verified_at?: string | null;
  expires_at?: string | null;
  eligibility_reason?: Record<string, any> | null;
  monitoring_enabled: boolean;
  badge_settings?: Record<string, any> | null;
  created_at: string;
  updated_at: string;
  verification_url?: string | null;
  badge_url?: string | null;
  embed_snippets?: BadgeEmbedSnippets | null;
}

export interface BadgeRevocationResponse {
  message: string;
  website_id: string;
  status: string;
  revoked_at: string;
}

export interface DnsRecordItem {
  value: string;
  ttl?: number | null;
  preference?: number | null;
  exchange?: string | null;
  flags?: number | null;
  tag?: string | null;
  mname?: string | null;
  rname?: string | null;
  serial?: number | null;
  refresh?: number | null;
  retry?: number | null;
  expire?: number | null;
  minimum?: number | null;
}

export interface DnsTypeResult {
  record_type: string;
  status: "success" | "no_records" | "timeout" | "error";
  records: DnsRecordItem[];
  message?: string | null;
}

export interface DnsLookupSummary {
  requested_types: number;
  successful_types: number;
  total_records: number;
}

export interface DnsLookupRequest {
  domain: string;
  record_types?: string[];
}

export interface DnsLookupResponse {
  domain: string;
  queried_at: string;
  duration_ms: number;
  results: DnsTypeResult[];
  summary: DnsLookupSummary;
}

export interface HttpRedirectHop {
  step: number;
  url: string;
  status_code: number;
  status_text: string;
  location?: string | null;
  next_url?: string | null;
  response_time_ms: number;
  is_https: boolean;
  ip_address?: string | null;
  headers: Record<string, string>;
}

export interface HttpStatusCheckSummary {
  total_redirects: number;
  is_https_initial: boolean;
  is_https_final: boolean;
  has_ssl_downgrade: boolean;
  duration_ms: number;
}

export interface HttpStatusCheckRequest {
  url: string;
}

export interface HttpStatusCheckResponse {
  requested_url: string;
  normalized_url: string;
  checked_at: string;
  duration_ms: number;
  final_url: string;
  final_status_code?: number | null;
  final_status_text?: string | null;
  redirect_count: number;
  chain: HttpRedirectHop[];
  result_status:
    | "success"
    | "client_error"
    | "server_error"
    | "redirect_loop"
    | "redirect_limit"
    | "blocked_redirect"
    | "connection_error"
    | "timeout";
  message?: string | null;
  summary: HttpStatusCheckSummary;
}

export interface SecurityTxtField {
  name: string;
  value: string;
  line_number: number;
  is_valid: boolean;
  description?: string | null;
}

export interface SecurityTxtFinding {
  code: string;
  severity: "error" | "warning" | "info" | "success";
  title: string;
  message: string;
  line_number?: number | null;
  field_name?: string | null;
  recommendation?: string | null;
  reference?: string | null;
}

export interface SecurityTxtSummary {
  total_fields: number;
  errors_count: number;
  warnings_count: number;
  info_count: number;
  has_contact: boolean;
  has_expires: boolean;
  has_encryption: boolean;
  has_policy: boolean;
  has_canonical: boolean;
  has_hiring: boolean;
  is_https: boolean;
  used_fallback: boolean;
}

export interface SecurityTxtValidateRequest {
  domain: string;
}

export interface SecurityTxtValidateResponse {
  domain: string;
  target_url: string;
  checked_at: string;
  duration_ms: number;
  retrieval_status:
    | "retrieved"
    | "not_found"
    | "forbidden"
    | "rate_limited"
    | "server_error"
    | "tls_error"
    | "connection_error"
    | "timeout"
    | "blocked_target"
    | "oversized"
    | "html_response";
  source_location?: string | null;
  http_status_code?: number | null;
  content_type?: string | null;
  content_length?: number | null;
  validation_status: "valid" | "valid_with_warnings" | "invalid" | "not_found" | "retrieval_error";
  summary: SecurityTxtSummary;
  fields: SecurityTxtField[];
  findings: SecurityTxtFinding[];
  expires_at?: string | null;
  is_expired?: boolean | null;
  days_until_expiration?: number | null;
  raw_content?: string | null;
}

export interface RobotsDirective {
  directive: string;
  value: string;
  line_number: number;
}

export interface RobotsUserAgentGroup {
  user_agents: string[];
  allows: string[];
  disallows: string[];
  other_directives: Record<string, string>;
}

export interface RobotsTxtResult {
  requested_url: string;
  effective_url?: string | null;
  retrieval_status:
    | "success"
    | "not_found"
    | "forbidden"
    | "rate_limited"
    | "server_error"
    | "tls_error"
    | "connection_error"
    | "timeout"
    | "blocked_target"
    | "oversized"
    | "html_response";
  http_status_code?: number | null;
  content_type?: string | null;
  content_length?: number | null;
  is_valid: boolean;
  groups: RobotsUserAgentGroup[];
  sitemap_declarations: string[];
  raw_content?: string | null;
  warnings: string[];
}

export interface SitemapItem {
  loc: string;
  lastmod?: string | null;
  changefreq?: string | null;
  priority?: number | null;
}

export interface RobotsSitemapFinding {
  code: string;
  severity: "error" | "warning" | "info" | "success";
  title: string;
  message: string;
  affected_item?: string | null;
  recommendation?: string | null;
  reference?: string | null;
}

export interface SitemapDocumentResult {
  url: string;
  source: "robots_txt" | "conventional" | "index_child" | string;
  document_type: "urlset" | "sitemapindex" | "unknown" | string;
  retrieval_status:
    | "retrieved"
    | "not_found"
    | "forbidden"
    | "rate_limited"
    | "server_error"
    | "tls_error"
    | "connection_error"
    | "timeout"
    | "blocked_target"
    | "oversized"
    | "html_response"
    | "not_fetched_external"
    | "parse_error"
    | string;
  http_status_code?: number | null;
  content_type?: string | null;
  validity_status: "valid" | "valid_with_warnings" | "invalid" | "retrieval_error" | "not_fetched_external" | string;
  url_count: number;
  child_sitemap_count: number;
  child_sitemaps: string[];
  sample_urls: SitemapItem[];
  findings: RobotsSitemapFinding[];
  analysis_complete: boolean;
}

export interface SitemapDiscoverySummary {
  declared_urls: string[];
  conventional_checked: boolean;
  conventional_found: boolean;
  external_urls_skipped: string[];
}

export interface RobotsSitemapSummary {
  has_robots_txt: boolean;
  robots_status: string;
  total_user_agent_groups: number;
  total_disallow_rules: number;
  total_allow_rules: number;
  sitemaps_declared_count: number;
  sitemaps_discovered_count: number;
  sitemaps_validated_count: number;
  total_urls_discovered: number;
  errors_count: number;
  warnings_count: number;
  info_count: number;
  analysis_complete: boolean;
}

export interface RobotsSitemapCheckRequest {
  domain: string;
}

export interface RobotsSitemapCheckResponse {
  domain: string;
  target_url: string;
  checked_at: string;
  duration_ms: number;
  robots: RobotsTxtResult;
  sitemap_discovery: SitemapDiscoverySummary;
  sitemaps: SitemapDocumentResult[];
  summary: RobotsSitemapSummary;
  findings: RobotsSitemapFinding[];
  analysis_complete: boolean;
}

// ============================================================================
// CSP Policy Analyzer Types (Phase 3)
// ============================================================================

export interface CspDirectiveItem {
  name: string;
  values: string[];
  raw_text: string;
  is_duplicate: boolean;
  is_unknown: boolean;
  is_deprecated: boolean;
  is_fallback: boolean;
  fallback_source?: string | null;
  warnings: string[];
}

export interface CspFinding {
  id: string;
  title: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  confidence: "definite" | "conditional" | "informational";
  directive?: string | null;
  evidence?: string | null;
  explanation: string;
  security_impact: string;
  recommendation: string;
  safe_example?: string | null;
  reference?: string | null;
  is_conditional: boolean;
}

export interface CspPolicyDetail {
  policy_type: "enforce" | "report_only";
  raw_policy: string;
  directives: CspDirectiveItem[];
  effective_directives: Record<string, CspDirectiveItem>;
  findings: CspFinding[];
  has_unsafe_inline: boolean;
  has_unsafe_eval: boolean;
  has_strict_dynamic: boolean;
  has_nonces_or_hashes: boolean;
  has_wildcard: boolean;
  directive_count: number;
  duplicate_count: number;
  findings_count: number;
}

export interface CspPolicyMetrics {
  total_policies: number;
  enforcing_policies_count: number;
  report_only_policies_count: number;
  total_directives: number;
  total_findings: number;
  critical_findings_count: number;
  high_findings_count: number;
  medium_findings_count: number;
  low_findings_count: number;
  info_findings_count: number;
  quality_score: number;
  quality_rating: string;
}

export interface CspPolicyAnalyzeRequest {
  mode: "paste" | "remote";
  policy?: string | null;
  policy_type?: "enforce" | "report_only" | null;
  url?: string | null;
}

export interface CspPolicyAnalyzeResponse {
  mode: "paste" | "remote";
  status: "success" | "no_policy_found" | "invalid_policy" | "blocked_target" | "fetch_error" | "partial";
  url?: string | null;
  http_status_code?: number | null;
  retrieval_duration_ms?: number | null;
  checked_at: string;
  duration_ms: number;
  policies: CspPolicyDetail[];
  findings: CspFinding[];
  metrics: CspPolicyMetrics;
  summary_markdown?: string | null;
  error_message?: string | null;
  warnings: string[];
}

export interface PartnerApplicationCreateRequest {
  full_name: string;
  business_email: string;
  phone_country_code: string;
  phone_number: string;
  country: string;
  business_name: string;
  website_url?: string | null;
  business_type: string;
  city: string;
  region: string;
  social_profile_url?: string | null;
  client_website_count: string;
  client_categories: string[];
  current_security_approach?: string | null;
  partnership_interests: string[];
  business_description?: string | null;
  accuracy_confirmed: boolean;
  privacy_acknowledged: boolean;
  company_fax_trap?: string | null;
}

export interface PartnerApplicationResponse {
  application_reference: string;
  status: "pending";
  submitted_at: string;
  acknowledgement_email_status: "queued" | "deferred";
  message: string;
}

export type PartnerApplicationStatus =
  | "pending"
  | "under_review"
  | "approved"
  | "rejected"
  | "withdrawn";

export interface AdminPartnerApplicationStats {
  total: number;
  pending: number;
  under_review: number;
  approved: number;
  rejected: number;
  withdrawn: number;
}

export interface AdminPartnerApplicationListItem {
  id: string;
  application_reference: string;
  business_name: string;
  full_name: string;
  business_type: string;
  country: string;
  client_website_count: string;
  status: PartnerApplicationStatus;
  created_at: string;
  updated_at: string;
  reviewed_at?: string | null;
}

export interface AdminPartnerApplicationListResponse {
  items: AdminPartnerApplicationListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  stats: AdminPartnerApplicationStats;
}

export interface AdminPartnerReviewerSummary {
  id: string;
  name?: string | null;
  email: string;
}

export interface AdminPartnerAuditEvent {
  id: string;
  action: string;
  actor_id?: string | null;
  actor_name?: string | null;
  actor_email?: string | null;
  metadata: Record<string, any>;
  created_at: string;
}

export interface AdminPartnerEmailDeliverySummary {
  id?: string | null;
  recipient_email?: string | null;
  template_id?: string | null;
  status: string;
  provider?: string | null;
  provider_message_id?: string | null;
  attempt_count?: number;
  is_retryable_failure?: boolean;
  can_retry?: boolean;
  last_error_code?: string | null;
  last_error_message?: string | null;
  created_at: string;
  updated_at?: string | null;
  sent_at?: string | null;
  delivered_at?: string | null;
  bounced_at?: string | null;
  complained_at?: string | null;
  failed_at?: string | null;
}

export interface AdminPartnerApplicationDetail {
  id: string;
  application_reference: string;
  status: PartnerApplicationStatus;
  created_at: string;
  updated_at: string;
  reviewed_at?: string | null;
  reviewer?: AdminPartnerReviewerSummary | null;
  full_name: string;
  business_email: string;
  phone_country_code: string;
  phone_number: string;
  country: string;
  business_name: string;
  website_url?: string | null;
  business_type: string;
  city: string;
  region: string;
  social_profile_url?: string | null;
  client_website_count: string;
  client_categories: string[];
  current_security_approach?: string | null;
  partnership_interests: string[];
  business_description?: string | null;
  admin_notes?: string | null;
  notes_updated_at?: string | null;
  notes_updated_by?: AdminPartnerReviewerSummary | null;
  audit_history: AdminPartnerAuditEvent[];
  email_deliveries: AdminPartnerEmailDeliverySummary[];
  partner?: AdminPartnerAccountSummary | null;
  latest_invitation?: AdminPartnerInvitationSummary | null;
  invitations?: AdminPartnerInvitationSummary[];
}

export type PartnerAccountStatus = "invited" | "active" | "suspended" | "deactivated";
export type PartnerInvitationStatus = "pending" | "accepted" | "revoked" | "expired";

export interface AdminPartnerAccountSummary {
  id: string;
  partner_reference: string;
  status: PartnerAccountStatus;
  activated_at?: string | null;
  created_at: string;
}

export interface AdminPartnerInvitationSummary {
  id: string;
  status: PartnerInvitationStatus;
  invited_email: string;
  expires_at: string;
  accepted_at?: string | null;
  revoked_at?: string | null;
  resend_count: number;
  last_sent_at?: string | null;
  created_at: string;
  is_expired: boolean;
}

export interface AdminPartnerInviteActionResponse {
  application: AdminPartnerApplicationDetail;
  invitation: AdminPartnerInvitationSummary;
  partner?: AdminPartnerAccountSummary | null;
  email_status?: "queued" | "deferred" | "skipped" | null;
  message: string;
}

export interface PartnerInvitationValidateResponse {
  valid: boolean;
  status: "pending" | "expired" | "revoked" | "accepted" | "invalid" | "unavailable";
  message: string;
  business_name?: string | null;
  application_reference?: string | null;
  invited_email?: string | null;
  expires_at?: string | null;
}

export interface PartnerInvitationAcceptResponse {
  partner_reference: string;
  status: "active";
  business_name: string;
  application_reference: string;
  activated_at: string;
  activation_email_status: "queued" | "deferred";
  message: string;
}

export interface PartnerMeResponse {
  partner_reference: string;
  status: PartnerAccountStatus;
  activated_at: string;
  business_name: string;
  application_reference: string;
  user_email: string;
  user_name?: string | null;
}

export interface PartnerDashboardResponse {
  partner_reference: string;
  status: "active";
  activated_at: string;
  application_reference: string;
  business_name: string;
  full_name?: string | null;
  commission_structure: {
    first_eligible_payment_percent: number;
    recurring_eligible_payment_percent: number;
    duration_note: string;
    eligibility_note: string;
  };
  onboarding_checklist: Array<{
    key: string;
    label: string;
    completed: boolean;
    detail: string;
  }>;
  upcoming_capabilities: Array<{
    key: string;
    title: string;
    description: string;
    badge: "Coming soon";
  }>;
  referral_metrics?: PartnerReferralMetrics;
}

export interface PartnerProfileResponse {
  partner_reference: string;
  status: PartnerAccountStatus;
  activated_at: string;
  application_reference: string;
  business_name: string;
  full_name: string;
  business_email: string;
  phone_country_code: string;
  phone_number: string;
  country: string;
  website_url?: string | null;
  business_type: string;
  city: string;
  region: string;
}

export interface AdminPartnerStatusUpdateResponse {
  application: AdminPartnerApplicationDetail;
  previous_status: PartnerApplicationStatus;
  new_status: PartnerApplicationStatus;
  notification_email_status?: "queued" | "deferred" | "skipped" | null;
}

export type PartnerReferralStatus =
  | "awaiting_customer_confirmation"
  | "customer_confirmed"
  | "under_review"
  | "approved"
  | "rejected"
  | "declined"
  | "expired"
  | "withdrawn";

export type PartnerReferralConfirmationStatus =
  | "pending"
  | "confirmed"
  | "declined"
  | "expired"
  | "revoked";

export type PartnerAttributionStatus = "active" | "revoked";

export type DomainConsistencyStatus =
  | "matched_website_in_org"
  | "no_websites_in_org_admin_review_required"
  | "different_domain_in_org_admin_review_required"
  | "no_organization_selected";

export interface PartnerReferralMetrics {
  total: number;
  awaiting_customer_confirmation: number;
  customer_confirmed: number;
  under_review: number;
  approved: number;
  rejected: number;
  declined: number;
  expired: number;
  withdrawn: number;
  rejected_or_declined: number;
}

export interface PartnerReferralCreateRequest {
  customer_business_name: string;
  customer_contact_name: string;
  customer_email: string;
  website_url: string;
  relationship_description?: string | null;
  business_type?: string | null;
  estimated_website_count?: string | null;
  additional_context?: string | null;
  partner_consent_confirmed: boolean;
}

export interface PartnerReferralCreateResponse {
  id: string;
  referral_reference: string;
  status: PartnerReferralStatus;
  normalized_website_domain: string;
  expires_at: string;
  confirmation_email_status: "queued" | "deferred";
  message: string;
}

export interface PartnerReferralListItem {
  id: string;
  referral_reference: string;
  customer_business_name: string;
  customer_contact_name: string;
  normalized_website_domain: string;
  status: PartnerReferralStatus;
  created_at: string;
  updated_at: string;
  expires_at: string;
  customer_confirmed_at?: string | null;
}

export interface PartnerReferralListResponse {
  items: PartnerReferralListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  metrics: PartnerReferralMetrics;
}

export interface PartnerReferralDetail {
  id: string;
  referral_reference: string;
  customer_business_name: string;
  customer_contact_name: string;
  customer_email_masked: string;
  submitted_website_url: string;
  normalized_website_domain: string;
  business_type?: string | null;
  estimated_website_count?: string | null;
  relationship_description?: string | null;
  status: PartnerReferralStatus;
  created_at: string;
  updated_at: string;
  expires_at: string;
  customer_confirmed_at?: string | null;
  customer_declined_at?: string | null;
  admin_reviewed_at?: string | null;
  customer_visible_rejection_reason?: string | null;
  attribution_status?: PartnerAttributionStatus | null;
  attributed_at?: string | null;
  can_resend_confirmation: boolean;
  can_withdraw: boolean;
  confirmation_last_sent_at?: string | null;
  confirmation_resend_count: number;
}

export interface PartnerReferralActionResponse {
  referral: PartnerReferralDetail;
  email_status?: "queued" | "deferred" | "skipped" | null;
  message: string;
}

export interface CustomerReferralValidateResponse {
  valid: boolean;
  status: "pending" | "confirmed" | "declined" | "revoked" | "expired" | "invalid" | "unavailable";
  message: string;
  referral_reference?: string | null;
  partner_business_name?: string | null;
  customer_business_name?: string | null;
  submitted_website_domain?: string | null;
  invited_email?: string | null;
  expires_at?: string | null;
}

export interface CustomerEligibleOrganizationItem {
  organization_id: string;
  organization_name: string;
  organization_type: string;
  member_role: string;
  current_plan: string;
  eligible: boolean;
  ineligible_reason?: string | null;
  website_domains: string[];
  domain_match_status: DomainConsistencyStatus;
}

export interface CustomerEligibleOrganizationsResponse {
  organizations: CustomerEligibleOrganizationItem[];
}

export interface CustomerReferralConfirmResponse {
  referral_reference: string;
  status: "customer_confirmed";
  organization_name: string;
  confirmed_at: string;
  confirmation_email_status: "queued" | "deferred";
  message: string;
}

export interface CustomerReferralDeclineResponse {
  referral_reference: string;
  status: "declined";
  declined_at: string;
  message: string;
}

export interface AdminPartnerReferralStats {
  total: number;
  awaiting_customer_confirmation: number;
  customer_confirmed: number;
  under_review: number;
  approved: number;
  rejected: number;
  declined: number;
  expired: number;
  withdrawn: number;
}

export interface AdminPartnerReferralListItem {
  id: string;
  referral_reference: string;
  partner_id: string;
  partner_reference: string;
  partner_business_name: string;
  customer_business_name: string;
  customer_contact_name: string;
  customer_email_normalized: string;
  normalized_website_domain: string;
  status: PartnerReferralStatus;
  created_at: string;
  updated_at: string;
  customer_confirmed_at?: string | null;
}

export interface AdminPartnerReferralListResponse {
  items: AdminPartnerReferralListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  stats: AdminPartnerReferralStats;
}

export interface AdminReferralEligibilityChecks {
  partner_active: boolean;
  customer_confirmation_completed: boolean;
  customer_email_verified: boolean;
  organization_ownership_verified: boolean;
  organization_not_attributed: boolean;
  no_prior_paid_subscription: boolean;
  no_conflicting_referral: boolean;
  not_expired_or_withdrawn: boolean;
  domain_consistency_status: DomainConsistencyStatus;
  all_hard_checks_passed: boolean;
  blocking_reasons: string[];
}

export interface AdminPartnerReferralDetail {
  id: string;
  referral_reference: string;
  status: PartnerReferralStatus;
  created_at: string;
  updated_at: string;
  expires_at: string;
  customer_confirmed_at?: string | null;
  customer_declined_at?: string | null;
  admin_reviewed_at?: string | null;
  reviewer?: AdminPartnerReviewerSummary | null;
  customer_business_name: string;
  customer_contact_name: string;
  customer_email_normalized: string;
  submitted_website_url: string;
  normalized_website_domain: string;
  business_type?: string | null;
  estimated_website_count?: string | null;
  relationship_description?: string | null;
  additional_context?: string | null;
  partner_consent_confirmed: boolean;
  partner: {
    partner_id: string;
    partner_reference: string;
    partner_status: PartnerAccountStatus;
    application_reference: string;
    business_name: string;
    business_email: string;
  };
  customer_user?: {
    user_id: string;
    email: string;
    name?: string | null;
    is_active: boolean;
  } | null;
  selected_organization?: {
    organization_id: string;
    organization_name: string;
    organization_type: string;
    current_plan: string;
    owner_verified: boolean;
    member_role?: string | null;
    website_domains: string[];
  } | null;
  eligibility_checks: AdminReferralEligibilityChecks;
  attribution?: {
    id: string;
    partner_id: string;
    organization_id: string;
    status: PartnerAttributionStatus;
    attributed_at: string;
  } | null;
  customer_visible_rejection_reason?: string | null;
  rejection_reason?: string | null;
  admin_notes?: string | null;
  confirmation_status?: PartnerReferralConfirmationStatus | null;
  confirmation_expires_at?: string | null;
  confirmation_last_sent_at?: string | null;
  confirmation_resend_count: number;
  audit_history: AdminPartnerAuditEvent[];
  email_deliveries: AdminPartnerEmailDeliverySummary[];
}

export interface AdminPartnerReferralStatusUpdateResponse {
  referral: AdminPartnerReferralDetail;
  previous_status: PartnerReferralStatus;
  new_status: PartnerReferralStatus;
  notification_email_status?: "queued" | "deferred" | "skipped" | null;
}

export type PartnerCommissionEntryType =
  | "first_payment"
  | "recurring_payment"
  | "refund_reversal"
  | "chargeback_reversal"
  | "adjustment";

export type PartnerCommissionStatus =
  | "pending"
  | "eligible"
  | "held"
  | "settled"
  | "reversed"
  | "adjusted"
  | "voided";

export type PartnerCommissionSortMode =
  | "newest"
  | "oldest"
  | "highest_amount"
  | "lowest_amount";

export interface PartnerCommissionCurrencySummary {
  currency: string;
  total_entries: number;
  first_payment_entries: number;
  recurring_payment_entries: number;
  reversal_entries: number;
  adjustment_entries: number;
  gross_earned_minor: number;
  first_payment_minor: number;
  recurring_payment_minor: number;
  pending_minor: number;
  held_minor: number;
  eligible_minor?: number;
  settled_minor?: number;
  reversed_minor: number;
  adjustment_minor: number;
  net_recorded_minor: number;
  gross_earned_display: string;
  first_payment_display: string;
  recurring_payment_display: string;
  pending_display: string;
  held_display: string;
  eligible_display?: string;
  settled_display?: string;
  reversed_display: string;
  adjustment_display: string;
  net_recorded_display: string;
  minimum_threshold_minor?: number | null;
  minimum_threshold_display?: string | null;
  meets_minimum_threshold?: boolean | null;
  remaining_to_threshold_minor?: number | null;
  remaining_to_threshold_display?: string | null;
}

export interface PartnerCommissionSummaryResponse {
  currencies: PartnerCommissionCurrencySummary[];
  total_entries: number;
  first_payment_count: number;
  recurring_payment_count: number;
  reversal_count: number;
  attributed_customers_count: number;
  hold_days_configured?: number | null;
  commission_rules: {
    first_eligible_payment_percent?: number;
    recurring_eligible_payment_percent?: number;
    first_payment_rate_percent?: number;
    recurring_payment_rate_percent?: number;
    duration_note?: string;
    eligibility_note?: string;
  };
  payout_notice?: string;
}

export interface PartnerCommissionListItem {
  id: string;
  entry_reference: string;
  entry_type: PartnerCommissionEntryType;
  status: PartnerCommissionStatus;
  commission_rate_bps: number;
  rate_percentage_label: string;
  eligible_amount_minor: number;
  eligible_amount_display: string;
  commission_amount_minor: number;
  commission_amount_display: string;
  currency: string;
  customer_organization_name: string;
  customer_website_domain?: string | null;
  plan_label?: string | null;
  billing_interval?: string | null;
  original_entry_id?: string | null;
  original_entry_reference?: string | null;
  hold_until?: string | null;
  created_at: string;
}

export interface PartnerCommissionListResponse {
  items: PartnerCommissionListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  currencies: PartnerCommissionCurrencySummary[];
}

export interface PartnerCommissionLinkedEntryItem {
  id: string;
  entry_reference: string;
  entry_type: PartnerCommissionEntryType;
  status: PartnerCommissionStatus;
  commission_amount_minor: number;
  commission_amount_display: string;
  currency: string;
  reason?: string | null;
  created_at: string;
}

export interface PartnerCommissionDetailResponse {
  id: string;
  entry_reference: string;
  entry_type: PartnerCommissionEntryType;
  status: PartnerCommissionStatus;
  commission_rate_bps: number;
  rate_percentage_label: string;
  eligible_amount_minor: number;
  eligible_amount_display: string;
  commission_amount_minor: number;
  commission_amount_display: string;
  net_after_reversals_minor: number;
  net_after_reversals_display: string;
  currency: string;
  customer_organization_name: string;
  customer_website_domain?: string | null;
  attribution_id: string;
  attributed_at?: string | null;
  plan_label?: string | null;
  billing_interval?: string | null;
  hold_until?: string | null;
  reason?: string | null;
  calculation_explanation: string;
  calculation_breakdown: Record<string, any>;
  original_entry?: PartnerCommissionLinkedEntryItem | null;
  linked_entries: PartnerCommissionLinkedEntryItem[];
  created_at: string;
}

export interface AdminPartnerCommissionStats {
  total_entries: number;
  pending_count: number;
  eligible_count: number;
  held_count: number;
  settled_count?: number;
  reversed_count: number;
  adjusted_count: number;
  voided_count: number;
  requires_admin_review_count: number;
  first_payment_count: number;
  recurring_payment_count: number;
  reversal_count: number;
  adjustment_count: number;
  currencies: PartnerCommissionCurrencySummary[];
}

export interface AdminPartnerCommissionListItem {
  id: string;
  entry_reference: string;
  entry_type: PartnerCommissionEntryType;
  status: PartnerCommissionStatus;
  partner_id: string;
  partner_reference: string;
  partner_business_name: string;
  partner_status_at_creation: string;
  customer_organization_id: string;
  customer_organization_name: string;
  attribution_id: string;
  payment_transaction_id?: string | null;
  provider: string;
  provider_payment_reference?: string | null;
  commission_rate_bps: number;
  rate_percentage_label: string;
  eligible_amount_minor: number;
  eligible_amount_display: string;
  commission_amount_minor: number;
  commission_amount_display: string;
  currency: string;
  requires_admin_review: boolean;
  hold_until?: string | null;
  created_at: string;
}

export interface AdminPartnerCommissionListResponse {
  items: AdminPartnerCommissionListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  stats: AdminPartnerCommissionStats;
}

export interface AdminPartnerCommissionDetail {
  id: string;
  entry_reference: string;
  entry_type: PartnerCommissionEntryType;
  status: PartnerCommissionStatus;
  commission_rate_bps: number;
  rate_percentage_label: string;
  eligible_amount_minor: number;
  eligible_amount_display: string;
  commission_amount_minor: number;
  commission_amount_display: string;
  net_after_reversals_minor: number;
  net_after_reversals_display: string;
  currency: string;
  partner_id: string;
  partner_reference: string;
  partner_business_name: string;
  partner_status: string;
  partner_status_at_creation: string;
  attribution_id: string;
  attribution_status: string;
  attributed_at?: string | null;
  customer_organization_id: string;
  customer_organization_name: string;
  customer_website_domain?: string | null;
  subscription_id?: string | null;
  payment_transaction_id?: string | null;
  provider: string;
  provider_payment_reference?: string | null;
  provider_event_reference?: string | null;
  provider_reversal_reference?: string | null;
  plan_label?: string | null;
  billing_interval?: string | null;
  requires_admin_review: boolean;
  hold_until?: string | null;
  reason?: string | null;
  calculation_explanation: string;
  calculation_metadata: Record<string, any>;
  original_entry?: PartnerCommissionLinkedEntryItem | null;
  linked_entries: PartnerCommissionLinkedEntryItem[];
  audit_history: AdminPartnerAuditEvent[];
  created_at: string;
}

export interface AdminPartnerCommissionAdjustmentRequest {
  adjustment_amount_minor: number;
  currency: string;
  reason: string;
}

export interface AdminPartnerCommissionAdjustmentResponse {
  adjustment: AdminPartnerCommissionListItem;
  original_entry_id: string;
  original_entry_status: PartnerCommissionStatus;
}

export interface AdminPartnerCommissionReconcileRequest {
  dry_run: boolean;
  organization_id?: string | null;
  partner_id?: string | null;
  limit?: number;
}

export interface AdminPartnerCommissionDiscrepancyItem {
  discrepancy_type: string;
  severity: "info" | "warning" | "error";
  payment_transaction_id?: string | null;
  commission_entry_id?: string | null;
  organization_id?: string | null;
  partner_id?: string | null;
  currency?: string | null;
  summary: string;
  repaired: boolean;
  repair_outcome?: string | null;
}

export interface AdminPartnerCommissionReconcileResponse {
  dry_run: boolean;
  scanned_transactions: number;
  scanned_ledger_entries: number;
  discrepancies_found: number;
  repairs_applied: number;
  missing_commissions_detected: number;
  missing_refund_reversals_detected: number;
  missing_dispute_actions_detected: number;
  inconsistencies_detected: number;
  items: AdminPartnerCommissionDiscrepancyItem[];
}

export type PartnerPayoutMethod = "bank_transfer" | "upi";
export type PartnerPayoutProfileStatus =
  | "not_submitted"
  | "pending_review"
  | "verified"
  | "rejected"
  | "needs_update";
export type PartnerPayoutBatchStatus =
  | "draft"
  | "pending_review"
  | "approved"
  | "processing"
  | "completed"
  | "partially_completed"
  | "cancelled";
export type PartnerPayoutStatus =
  | "draft"
  | "pending_review"
  | "approved"
  | "processing"
  | "paid"
  | "rejected"
  | "failed"
  | "cancelled"
  | "on_hold";
export type PartnerPayoutSortMode = "newest" | "oldest" | "highest_amount" | "lowest_amount";

export interface PartnerPayoutProfileUpsertRequest {
  payout_method: PartnerPayoutMethod;
  account_holder_name: string;
  country_code: string;
  currency: "inr" | "usd";
  bank_name?: string | null;
  account_type?: "checking" | "savings" | "business" | null;
  account_number?: string | null;
  confirm_account_number?: string | null;
  ifsc_code?: string | null;
  routing_number?: string | null;
  swift_bic?: string | null;
  iban?: string | null;
  upi_id?: string | null;
  is_default?: boolean;
}

export interface PartnerPayoutProfileItem {
  id: string;
  profile_reference: string;
  payout_method: PartnerPayoutMethod;
  account_holder_name: string;
  country_code: string;
  currency: string;
  bank_name?: string | null;
  account_type?: string | null;
  masked_account_number?: string | null;
  masked_routing_number?: string | null;
  ifsc_code?: string | null;
  swift_bic?: string | null;
  masked_iban?: string | null;
  masked_upi_id?: string | null;
  masked_destination: string;
  verification_status: PartnerPayoutProfileStatus;
  verification_method?: string | null;
  verification_notes?: string | null;
  verified_at?: string | null;
  is_default: boolean;
  is_active: boolean;
  is_locked_by_payout: boolean;
  created_at: string;
  updated_at: string;
}

export interface PartnerPayoutProfileListResponse {
  items: PartnerPayoutProfileItem[];
  encryption_configured: boolean;
  supported_countries: string[];
  supported_currencies: string[];
}

export interface AdminPartnerPayoutProfileItem extends PartnerPayoutProfileItem {
  partner_id: string;
  partner_reference: string;
  partner_business_name: string;
  partner_status: string;
  admin_notes?: string | null;
}

export interface AdminPartnerPayoutProfileListResponse {
  items: AdminPartnerPayoutProfileItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PartnerPayoutCurrencySummary {
  currency: string;
  total_payouts: number;
  paid_count: number;
  pending_review_count: number;
  approved_count: number;
  processing_count: number;
  on_hold_count: number;
  failed_count: number;
  paid_total_minor: number;
  paid_total_display: string;
  pending_review_minor: number;
  pending_review_display: string;
  approved_minor: number;
  approved_display: string;
  processing_minor: number;
  processing_display: string;
  last_paid_at?: string | null;
}

export interface PartnerPayoutSummaryResponse {
  currencies: PartnerPayoutCurrencySummary[];
  payout_profile_status: PartnerPayoutProfileStatus;
  payout_profile_reference?: string | null;
  has_verified_profile: boolean;
  commission_hold_days?: number | null;
  minimum_threshold_inr_paise?: number | null;
  minimum_threshold_usd_cents?: number | null;
  minimum_threshold_inr_display?: string | null;
  minimum_threshold_usd_display?: string | null;
  policy_configured?: boolean;
  hold_policy_notice: string;
  threshold_notice: string;
  status_explanations: Record<string, string>;
}

export interface PartnerPayoutListItem {
  id: string;
  payout_reference: string;
  batch_id?: string | null;
  batch_reference?: string | null;
  currency: string;
  status: PartnerPayoutStatus;
  status_explanation: string;
  payout_method_snapshot: string;
  masked_destination_snapshot: string;
  gross_commission_amount_minor: number;
  gross_commission_display: string;
  reversal_amount_minor: number;
  reversal_display: string;
  adjustment_amount_minor: number;
  adjustment_display: string;
  net_payout_amount_minor: number;
  net_payout_display: string;
  entry_count: number;
  settlement_period_start: string;
  settlement_period_end: string;
  paid_at?: string | null;
  external_payment_reference?: string | null;
  created_at: string;
}

export interface PartnerPayoutListResponse {
  items: PartnerPayoutListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  currencies: PartnerPayoutCurrencySummary[];
}

export interface PartnerPayoutCommissionItem {
  id: string;
  commission_ledger_entry_id: string;
  entry_reference: string;
  entry_type: PartnerCommissionEntryType;
  commission_amount_minor: number;
  commission_amount_display: string;
  currency: string;
  is_released: boolean;
  created_at: string;
}

export interface PartnerPayoutTimelineEvent {
  event_key: string;
  label: string;
  timestamp?: string | null;
  detail?: string | null;
}

export interface PartnerPayoutDetailResponse extends PartnerPayoutListItem {
  minimum_threshold_minor?: number | null;
  minimum_threshold_display?: string | null;
  submitted_at?: string | null;
  approved_at?: string | null;
  processing_started_at?: string | null;
  external_payment_method?: string | null;
  confirmed_paid_amount_minor?: number | null;
  confirmed_paid_amount_display?: string | null;
  rejection_reason?: string | null;
  failure_reason?: string | null;
  hold_reason?: string | null;
  items: PartnerPayoutCommissionItem[];
  timeline: PartnerPayoutTimelineEvent[];
}

export interface AdminPartnerPayoutPreviewIncludedPartner {
  partner_id: string;
  partner_reference: string;
  partner_business_name: string;
  payout_profile_id: string;
  payout_profile_reference: string;
  masked_destination: string;
  verification_status: PartnerPayoutProfileStatus;
  entry_count: number;
  gross_commission_amount_minor: number;
  reversal_amount_minor: number;
  adjustment_amount_minor: number;
  net_payout_amount_minor: number;
  net_payout_display: string;
  commission_references: string[];
}

export interface AdminPartnerPayoutPreviewExcludedItem {
  partner_id?: string | null;
  partner_reference?: string | null;
  partner_business_name?: string | null;
  commission_entry_id?: string | null;
  commission_reference?: string | null;
  amount_minor: number;
  amount_display: string;
  currency: string;
  reason_code: string;
  reason_detail: string;
}

export interface AdminPartnerPayoutPreviewResponse {
  currency: string;
  settlement_period_start: string;
  settlement_period_end: string;
  eligible_partner_count: number;
  eligible_entry_count: number;
  total_payout_amount_minor: number;
  total_payout_display: string;
  minimum_threshold_minor?: number | null;
  minimum_threshold_display?: string | null;
  hold_days_configured?: number | null;
  policy_ready?: boolean;
  policy_warnings?: string[];
  require_verified_profile: boolean;
  included_partners: AdminPartnerPayoutPreviewIncludedPartner[];
  excluded_items: AdminPartnerPayoutPreviewExcludedItem[];
}

export interface AdminPartnerPayoutBatchItem {
  id: string;
  batch_reference: string;
  currency: string;
  settlement_period_start: string;
  settlement_period_end: string;
  total_partners: number;
  total_payout_amount_minor: number;
  total_payout_display: string;
  status: PartnerPayoutBatchStatus;
  notes?: string | null;
  created_at: string;
  approved_at?: string | null;
  completed_at?: string | null;
}

export interface AdminPartnerPayoutBatchListResponse {
  items: AdminPartnerPayoutBatchItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminPartnerPayoutStats {
  total_payouts: number;
  draft_count: number;
  pending_review_count: number;
  approved_count: number;
  processing_count: number;
  paid_count: number;
  rejected_count: number;
  failed_count: number;
  cancelled_count: number;
  on_hold_count: number;
  post_payout_discrepancy_count: number;
  currencies: PartnerPayoutCurrencySummary[];
}

export interface AdminPartnerPayoutListItem extends PartnerPayoutListItem {
  partner_id: string;
  partner_reference: string;
  partner_business_name: string;
  partner_status: string;
  payout_profile_id: string;
  payout_profile_verification_status: PartnerPayoutProfileStatus;
  post_payout_discrepancy: boolean;
}

export interface AdminPartnerPayoutListResponse {
  items: AdminPartnerPayoutListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  stats: AdminPartnerPayoutStats;
}

export interface AdminPartnerPayoutDetail extends AdminPartnerPayoutListItem {
  minimum_threshold_minor?: number | null;
  minimum_threshold_display?: string | null;
  submitted_at?: string | null;
  approved_at?: string | null;
  approved_by?: AdminPartnerReviewerSummary | null;
  processing_started_at?: string | null;
  paid_by?: AdminPartnerReviewerSummary | null;
  external_payment_method?: string | null;
  confirmed_paid_amount_minor?: number | null;
  confirmed_paid_amount_display?: string | null;
  rejection_reason?: string | null;
  failure_reason?: string | null;
  hold_reason?: string | null;
  admin_notes?: string | null;
  items: PartnerPayoutCommissionItem[];
  timeline: PartnerPayoutTimelineEvent[];
  audit_history: AdminPartnerAuditEvent[];
}

export interface AdminPartnerPayoutBatchDetailResponse {
  batch: AdminPartnerPayoutBatchItem;
  payouts: AdminPartnerPayoutListItem[];
}

export interface AdminPartnerPayoutBatchCreateResponse {
  batch: AdminPartnerPayoutBatchItem;
  payouts: AdminPartnerPayoutListItem[];
  excluded_items: AdminPartnerPayoutPreviewExcludedItem[];
}

export interface AdminPartnerPayoutTransitionResponse {
  payout: AdminPartnerPayoutDetail;
  previous_status: PartnerPayoutStatus;
  new_status: PartnerPayoutStatus;
  notification_email_status?: "queued" | "deferred" | "skipped" | null;
}

export interface AdminPartnerPayoutReconcileResponse {
  dry_run: boolean;
  scanned_payouts: number;
  discrepancies_found: number;
  repairs_applied: number;
  items: Array<{
    discrepancy_type: string;
    severity: "info" | "warning" | "error";
    payout_id?: string | null;
    payout_reference?: string | null;
    commission_entry_id?: string | null;
    currency?: string | null;
    summary: string;
    repaired: boolean;
    repair_outcome?: string | null;
  }>;
}

// =========================================================================
// Phase 1M: Agency Partner Admin Center, Directory, Settings & Preview Types
// =========================================================================

export interface AdminAgencyPartnerEmailCounts {
  total: number;
  queued_or_pending: number;
  sent_or_delivered: number;
  failed_or_bounced: number;
}

export interface AdminAgencyPartnerPendingActions {
  pending_applications: number;
  under_review_applications: number;
  approved_awaiting_invitation: number;
  pending_invitations: number;
  expired_or_revoked_invitations: number;
  referrals_awaiting_admin_review: number;
  pending_payout_profiles: number;
  pending_payouts: number;
  draft_or_pending_batches: number;
}

export interface AdminAgencyPartnerOverviewResponse {
  applications_total: number;
  applications_by_status: Record<string, number>;
  partners_total: number;
  partners_by_status: Record<string, number>;
  invitations_by_status: Record<string, number>;
  referrals_total: number;
  referrals_by_status: Record<string, number>;
  active_attributions: number;
  payout_profiles_by_status: Record<string, number>;
  commission_totals_by_currency: Record<string, number>;
  eligible_unsettled_by_currency: Record<string, number>;
  payout_paid_by_currency: Record<string, number>;
  payouts_by_status: Record<string, number>;
  payout_batches_by_status: Record<string, number>;
  email_deliveries: AdminAgencyPartnerEmailCounts;
  pending_actions: AdminAgencyPartnerPendingActions;
  recent_activity: AdminPartnerAuditEvent[];
}

export interface AdminPartnerDirectoryItem {
  id: string;
  partner_reference: string;
  status: PartnerAccountStatus;
  activated_at?: string | null;
  created_at: string;
  application_id: string;
  application_reference: string;
  business_name: string;
  full_name: string;
  business_email: string;
  country: string;
  linked_user_id?: string | null;
  linked_user_email?: string | null;
  referral_count: number;
  active_attribution_count: number;
  payout_profile_status?: string | null;
  commission_earned_minor_by_currency: Record<string, number>;
}

export interface AdminPartnerDirectoryListResponse {
  items: AdminPartnerDirectoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  status_counts: Record<string, number>;
}

export interface AdminPartnerProgramSettingsResponse {
  first_payment_commission_percent: number;
  recurring_payment_commission_percent: number;
  commission_eligibility_note: string;
  invitation_expiry_hours: number;
  invitation_resend_cooldown_seconds: number;
  referral_expiry_hours: number;
  referral_resend_cooldown_seconds: number;
  payout_require_verified_profile: boolean;
  payout_encryption_configured: boolean;
  commission_hold_days?: number | null;
  payout_min_threshold_inr_paise?: number | null;
  payout_min_threshold_usd_cents?: number | null;
  email_provider: string;
  email_from: string;
  email_reply_to?: string | null;
  email_app_url: string;
  email_hash_secret_configured: boolean;
  policy_notes: string[];
}

export interface AdminPartnerInvitationPreviewResponse {
  application_id: string;
  application_reference: string;
  applicant_name: string;
  applicant_email: string;
  business_name: string;
  application_status: PartnerApplicationStatus;
  sender_from: string;
  reply_to?: string | null;
  email_provider: string;
  subject: string;
  html_body: string;
  text_body: string;
  preview_cta_url: string;
  expires_at_preview: string;
  warning_banner: string;
}

export interface AdminPartnerInvitationTestSendResponse {
  success: boolean;
  delivery_id?: string | null;
  status: string;
  provider?: string | null;
  provider_message_id?: string | null;
  recipient_email: string;
  subject: string;
  message: string;
  is_test_preview: true;
}

// ==========================================
// PAY-6 Admin Subscription & Billing Operations
// ==========================================

export interface AdminSubscriptionItem {
  id: string;
  organization_id: string;
  organization_name: string;
  plan: string;
  status: string;
  stripe_customer_id?: string | null;
  stripe_subscription_id?: string | null;
  current_period_start?: string | null;
  current_period_end?: string | null;
  cancel_at_period_end: boolean;
  scans_used: number;
  scans_limit: number;
  created_at: string;
  owner_email?: string | null;
  provider: string;
  currency: string;
  billing_interval: string;
  amount_cents?: number | null;
  provider_customer_id_masked?: string | null;
  provider_subscription_id_masked?: string | null;
  razorpay_subscription_id_masked?: string | null;
  last_webhook_event_at?: string | null;
  last_payment_succeeded_at?: string | null;
  updated_at?: string | null;
  failed_webhook_count: number;
}

export interface AdminSubscriptionCurrencyVolume {
  currency: string;
  active_paid_count: number;
  succeeded_volume_30d_minor: number;
  refunded_volume_30d_minor: number;
}

export interface AdminSubscriptionOverviewResponse {
  total_subscriptions: number;
  active_paid_subscriptions: number;
  cancel_at_period_end_count: number;
  past_due_or_on_hold_count: number;
  failed_webhooks_count: number;
  failed_payments_30d_count: number;
  disputed_open_count: number;
  by_plan: Record<string, number>;
  by_status: Record<string, number>;
  by_provider: Record<string, number>;
  currency_breakdown: AdminSubscriptionCurrencyVolume[];
}

export interface AdminSubscriptionDirectoryResponse {
  items: AdminSubscriptionItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface AdminSubscriptionCapabilities {
  can_override_plan: boolean;
  can_reconcile: boolean;
  reconcile_reason?: string | null;
  can_cancel_period_end: boolean;
  can_cancel_immediate: boolean;
  cancel_reason?: string | null;
  can_refund: boolean;
  refund_reason: string;
}

export interface AdminPaymentTransactionSummary {
  id: string;
  provider: string;
  provider_payment_id_masked: string;
  provider_subscription_id_masked?: string | null;
  amount: number;
  currency: string;
  status: string;
  plan?: string | null;
  billing_interval?: string | null;
  payment_method?: string | null;
  error_code?: string | null;
  error_description?: string | null;
  refund_id_masked?: string | null;
  refund_amount?: number | null;
  gross_amount_minor?: number | null;
  tax_amount_minor?: number | null;
  discount_amount_minor?: number | null;
  net_amount_minor?: number | null;
  dispute_status?: string | null;
  disputed_amount_minor?: number | null;
  payment_succeeded_at?: string | null;
  created_at: string;
}

export interface AdminWebhookEventSummary {
  id: string;
  provider: string;
  provider_event_id_masked: string;
  event_type: string;
  processing_status: string;
  attempt_count: number;
  last_error_code?: string | null;
  received_at: string;
  processed_at?: string | null;
  safe_metadata: Record<string, unknown>;
  can_retry_resync: boolean;
  retry_disabled_reason?: string | null;
}

export interface AdminBillingEmailDeliverySummary {
  id: string;
  recipient_email_masked: string;
  template_id?: string | null;
  category: string;
  status: string;
  attempt_count: number;
  is_retryable_failure: boolean;
  last_error_code?: string | null;
  sent_at?: string | null;
  delivered_at?: string | null;
  failed_at?: string | null;
  created_at: string;
}

export interface AdminSubscriptionAuditLogItem {
  id: string;
  user_id?: string | null;
  user_email?: string | null;
  organization_id?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  metadata_json?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export interface AdminSubscriptionDetailResponse {
  subscription: AdminSubscriptionItem;
  organization_type: string;
  onboarding_status: string;
  owner_id?: string | null;
  owner_email?: string | null;
  websites_count: number;
  entitlements: {
    plan: string;
    max_websites: number;
    max_scans_per_month: number;
    used_websites: number;
    used_scans: number;
  };
  capabilities: AdminSubscriptionCapabilities;
  transactions: AdminPaymentTransactionSummary[];
  webhook_events: AdminWebhookEventSummary[];
  email_deliveries: AdminBillingEmailDeliverySummary[];
  audit_logs: AdminSubscriptionAuditLogItem[];
}

export interface AdminSubscriptionActionResponse {
  status: string;
  message: string;
  subscription_id: string;
  organization_id: string;
  provider: string;
  plan: string;
  subscription_status: string;
  cancel_at_period_end: boolean;
  changes: Record<string, unknown>;
}

export interface AdminDashboardStats {
  total_users: number;
  active_users: number;
  new_users_30d: number;
  users_by_plan: Record<string, number>;
  total_organizations: number;
  total_websites: number;
  monitored_websites: number;
  total_scans: number;
  scans_today: number;
  scans_this_month: number;
  scan_success_rate: number;
  scans_by_status: Record<string, number>;
  active_subscriptions: number;
  total_ai_generations: number;
  open_support_tickets: number;
  new_contact_messages: number;
}

export interface AdminSystemHealth {
  database: {
    status?: string;
    engine?: string;
    migration_head?: string;
  };
  redis: {
    status?: string;
    broker_reachable?: boolean;
    queue_depth_celery?: number | "unknown";
  };
  celery: {
    status?: string;
    monitoring_status?: string;
    beat_status?: string;
    beat_heartbeat_age_seconds?: number | null;
    watchdog_heartbeat_age_seconds?: number | null;
    active_workers?: number;
    queues?: string[];
    consuming_expected_queue?: boolean;
    redis_queue_depth?: number | "unknown";
    last_scheduler_dispatch_at?: string | null;
    last_scheduler_dispatched_count?: number | null;
    last_watchdog_run_at?: string | null;
    active_scans_queued_or_running?: number | "unknown";
    stale_queued_scans?: number | "unknown";
    stale_running_scans?: number | "unknown";
    oldest_pending_task_age_seconds?: number | null | "unknown";
    enabled_monitored_websites?: number | "unknown";
    overdue_monitored_websites?: number | "unknown";
    stuck_monitoring_records?: number | "unknown";
    failing_monitoring_records?: number | "unknown";
    recent_completed_monitoring_scans_24h?: number | "unknown";
    recent_failed_monitoring_scans_24h?: number | "unknown";
    failed_scans_24h?: number | "unknown";
    last_successful_monitoring_scan_at?: string | null;
    last_successful_monitoring_scan_age_seconds?: number | null;
    last_successful_monitoring_scan_stale?: boolean;
  };
  ai_providers: Record<string, unknown>;
  api: {
    status?: string;
    app_name?: string;
    environment?: string;
    version?: string;
  };
}

export * from "./ai";


