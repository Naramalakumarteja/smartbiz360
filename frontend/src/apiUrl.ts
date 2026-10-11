const configuredBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();
const normalizedBase = (configuredBase || "/api").replace(/\/+$/, "");
const API_ROOT = normalizedBase.endsWith("/api") ? normalizedBase : `${normalizedBase}/api`;

/** Build an API URL for local same-origin proxy or separately hosted backend. */
export function apiUrl(path: string): string {
  const endpoint = path.trim().replace(/^\/+/, "").replace(/^api(?:\/|$)/, "");
  return endpoint ? `${API_ROOT}/${endpoint}` : API_ROOT;
}
