import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("apiUrl", () => {
  it("keeps the local same-origin /api proxy as the default", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    const { apiUrl } = await import("./apiUrl");

    expect(apiUrl("/auth/me")).toBe("/api/auth/me");
    expect(apiUrl("/api/auth/me")).toBe("/api/auth/me");
    expect(apiUrl("reports/pdf?start=2026-01-01")).toBe(
      "/api/reports/pdf?start=2026-01-01",
    );
  });

  it("targets a separately hosted API and avoids duplicate /api segments", async () => {
    vi.stubEnv(
      "VITE_API_BASE_URL",
      "https://smartbiz360-api.onrender.com/api/",
    );
    const { apiUrl } = await import("./apiUrl");

    expect(apiUrl("/auth/me")).toBe(
      "https://smartbiz360-api.onrender.com/api/auth/me",
    );
    expect(apiUrl("/api/reporting/123/download/pdf")).toBe(
      "https://smartbiz360-api.onrender.com/api/reporting/123/download/pdf",
    );
  });

  it("adds /api when only the backend origin is configured", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "https://smartbiz360-api.onrender.com/");
    const { apiUrl } = await import("./apiUrl");

    expect(apiUrl("/health")).toBe(
      "https://smartbiz360-api.onrender.com/api/health",
    );
  });
});
