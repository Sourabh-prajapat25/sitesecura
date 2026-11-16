import { permanentRedirect } from "next/navigation";

/**
 * Backward compatibility redirect:
 * Consolidates legacy /features/white-label-pdf-reports into canonical /features/white-label-branding.
 * Eliminates duplicate content while preserving existing backlinks.
 */
export default function WhiteLabelPdfReportsRedirectPage() {
  permanentRedirect("/features/white-label-branding");
}
