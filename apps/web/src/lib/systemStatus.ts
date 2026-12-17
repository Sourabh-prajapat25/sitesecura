export type ComponentHealthStatus =
  | "Operational"
  | "Degraded"
  | "Unknown"
  | "Unavailable"
  | "Checking";

export interface EvaluatedReadinessState {
  overall: ComponentHealthStatus;
  apiStatus: ComponentHealthStatus;
  workerStatus: ComponentHealthStatus;
  databaseStatus: ComponentHealthStatus;
  secondaryStatus: ComponentHealthStatus;
  badgeText: string;
  liveCheckLabel: string;
}

export const INITIAL_CHECKING_STATE: EvaluatedReadinessState = {
  overall: "Checking",
  apiStatus: "Checking",
  workerStatus: "Checking",
  databaseStatus: "Checking",
  secondaryStatus: "Checking",
  badgeText: "Verifying Live Service Status",
  liveCheckLabel: "Checking Readiness",
};

function isObjectRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

/**
 * Maps `/api/v1/ready` HTTP + JSON responses and network/timeout failures into
 * accurate component statuses without ever reporting failed checks as Operational.
 */
export function evaluateReadinessResponse(input: {
  ok: boolean;
  statusCode?: number;
  payload?: unknown;
  networkError?: boolean;
}): EvaluatedReadinessState {
  if (input.networkError) {
    return {
      overall: "Unknown",
      apiStatus: "Unknown",
      workerStatus: "Unknown",
      databaseStatus: "Unknown",
      secondaryStatus: "Unknown",
      badgeText: "Unable to Verify Live Status (Unknown)",
      liveCheckLabel: "Check Unreachable",
    };
  }

  const data = input.payload;
  const hasValidShape = isObjectRecord(data) && typeof data.status === "string";

  if (!input.ok) {
    if (hasValidShape && data.status === "degraded") {
      const dbOk = data.database === "healthy";
      const redisOk = data.redis === "healthy";
      const databaseStatus: ComponentHealthStatus = dbOk
        ? "Operational"
        : typeof data.database === "string"
        ? "Degraded"
        : "Unknown";
      const workerStatus: ComponentHealthStatus = redisOk
        ? "Operational"
        : typeof data.redis === "string"
        ? "Degraded"
        : "Unknown";
      return {
        overall: "Degraded",
        apiStatus: "Degraded",
        workerStatus,
        databaseStatus,
        secondaryStatus: databaseStatus === "Operational" ? "Degraded" : databaseStatus,
        badgeText: "Service Degradation Detected",
        liveCheckLabel: "Partial Degradation",
      };
    }

    return {
      overall: "Unavailable",
      apiStatus: "Unavailable",
      workerStatus: "Unknown",
      databaseStatus: "Unknown",
      secondaryStatus: "Unavailable",
      badgeText: "Service Readiness Unavailable",
      liveCheckLabel: "Readiness Probe Failed",
    };
  }

  if (!hasValidShape) {
    return {
      overall: "Unknown",
      apiStatus: "Unknown",
      workerStatus: "Unknown",
      databaseStatus: "Unknown",
      secondaryStatus: "Unknown",
      badgeText: "Invalid Readiness Payload (Status Unknown)",
      liveCheckLabel: "Invalid Response",
    };
  }

  const apiReady = data.status === "ready";
  const apiUnavailable = data.status === "unavailable" || data.status === "down";
  const apiStatus: ComponentHealthStatus = apiReady
    ? "Operational"
    : apiUnavailable
    ? "Unavailable"
    : "Degraded";

  const databaseStatus: ComponentHealthStatus =
    data.database === "healthy"
      ? "Operational"
      : typeof data.database === "string"
      ? "Degraded"
      : "Unknown";

  const workerStatus: ComponentHealthStatus =
    data.redis === "healthy"
      ? "Operational"
      : typeof data.redis === "string"
      ? "Degraded"
      : "Unknown";

  const allOperational =
    apiStatus === "Operational" &&
    databaseStatus === "Operational" &&
    workerStatus === "Operational";

  if (allOperational) {
    return {
      overall: "Operational",
      apiStatus: "Operational",
      workerStatus: "Operational",
      databaseStatus: "Operational",
      secondaryStatus: "Operational",
      badgeText: "All Core Systems Operational",
      liveCheckLabel: "Live Checks Active",
    };
  }

  const overall: ComponentHealthStatus =
    apiStatus === "Unavailable" ? "Unavailable" : "Degraded";

  return {
    overall,
    apiStatus,
    workerStatus,
    databaseStatus,
    secondaryStatus: databaseStatus === "Operational" ? overall : databaseStatus,
    badgeText:
      overall === "Unavailable"
        ? "Service Readiness Unavailable"
        : "Partial Service Degradation Detected",
    liveCheckLabel: "Partial Degradation",
  };
}
