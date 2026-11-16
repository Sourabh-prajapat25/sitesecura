import { permanentRedirect } from "next/navigation";

/**
 * Backward compatibility redirect:
 * Permanently redirects legacy /tools/dns-lookup to preferred canonical /tools/dns-checker.
 * Avoids duplicate indexable content while preserving existing links.
 */
export default function DnsLookupRedirectPage() {
  permanentRedirect("/tools/dns-checker");
}
