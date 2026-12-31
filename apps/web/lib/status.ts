const statuses = ["healthy", "degraded", "unavailable", "unknown", "starting"] as const;
export type ServiceStatus = typeof statuses[number];

export interface SystemStatus {
  status: ServiceStatus;
  build: { commit: string; environment: "local" | "test" | "production" };
  checked_at: string;
  services: {
    api: { status: ServiceStatus };
    database: { status: ServiceStatus; schema: "compatible" | "incompatible" | "unknown" };
    redis: { status: ServiceStatus };
    worker: { status: ServiceStatus; last_success_at: string | null };
  };
}

function exact<K extends string>(value: unknown, ...keys: K[]): value is Record<K, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
}

function isStatus(value: unknown): value is ServiceStatus {
  return statuses.some(status => status === value);
}

function isUtc(value: unknown): value is string {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(value)) return false;
  // Date.parse can normalize invalid days and 24:00 into the next day.
  const date = new Date(value);
  return Number.isFinite(date.getTime()) && date.toISOString().startsWith(value.slice(0, 19));
}

function after(success: string, checked: string): boolean {
  // Compare fractions without losing sub-millisecond precision to Date.
  const width = Math.max(success.length, checked.length);
  const comparable = (stamp: string) => stamp.slice(0, -1).replace(".", "").padEnd(width, "0");
  return comparable(success) > comparable(checked);
}

// Compare against the server snapshot, never the browser's local clock.
// Shift the whole seconds only so the original fractional precision survives.
function stale(success: string, checked: string, seconds: number) {
  const whole = Date.parse(checked.slice(0, 19) + "Z");
  const limit = new Date(whole - seconds * 1000).toISOString().slice(0, 19) + checked.slice(19);
  return !after(success, limit);
}

export function parseStatus(input: unknown): SystemStatus | null {
  if (!exact(input, "status", "build", "checked_at", "services")) return null;
  const { status, build, checked_at, services } = input;
  if (!isStatus(status) || !isUtc(checked_at) || !exact(build, "commit", "environment")) return null;
  const { commit, environment } = build;
  if (typeof commit !== "string" || !/^[0-9a-f]{40}$/.test(commit) ||
      (environment !== "local" && environment !== "test" && environment !== "production")) return null;

  if (!exact(services, "api", "database", "redis", "worker")) return null;
  const { api, database, redis, worker } = services;
  if (!exact(api, "status") || !isStatus(api.status) ||
      !exact(database, "status", "schema") || !isStatus(database.status) ||
      !exact(redis, "status") || !isStatus(redis.status) ||
      !exact(worker, "status", "last_success_at") || !isStatus(worker.status)) return null;

  const { schema } = database;
  const { last_success_at } = worker;
  if (schema !== "compatible" && schema !== "incompatible" && schema !== "unknown") return null;
  if (last_success_at !== null && (!isUtc(last_success_at) || after(last_success_at, checked_at))) return null;
  if (database.status === "healthy" && schema !== "compatible") return null;
  if (worker.status === "healthy" && (redis.status !== "healthy" || last_success_at === null)) return null;
  if (last_success_at !== null) {
    if (worker.status === "healthy" && stale(last_success_at, checked_at, 60)) return null;
    if (worker.status === "degraded" && stale(last_success_at, checked_at, 90)) return null;
  }
  if (worker.status === "unknown" && last_success_at !== null) return null;
  const allHealthy = [api, database, redis, worker].every(service => service.status === "healthy");
  if ((status === "healthy") !== allHealthy) return null;

  return {
    status, build: { commit, environment }, checked_at,
    services: {
      api: { status: api.status },
      database: { status: database.status, schema },
      redis: { status: redis.status },
      worker: { status: worker.status, last_success_at },
    },
  };
}
