import { describe, expect, it } from "vitest";
import { DAILY_QUOTES, getDailyQuote, getLocalDateKey, getQuoteStorageKey } from "./dailyQuote";

describe("Quote of the Day", () => {
  it("uses the local calendar date for daily rotation", () => {
    expect(getLocalDateKey(new Date(2026, 9, 11, 8))).toBe("2026-10-11");
    expect(getLocalDateKey(new Date(2026, 9, 11, 23, 59))).toBe("2026-10-11");
  });

  it("returns the same quote for one account on the same date", () => {
    const morning = getDailyQuote("Admin@Nexora.demo", new Date(2026, 9, 11, 8));
    const evening = getDailyQuote(" admin@nexora.demo ", new Date(2026, 9, 11, 20));
    expect(morning).toEqual(evening);
  });

  it("rotates to a different quote on the next calendar day", () => {
    const today = getDailyQuote("admin@nexora.demo", new Date(2026, 9, 11, 8));
    const tomorrow = getDailyQuote("admin@nexora.demo", new Date(2026, 9, 12, 8));
    expect(tomorrow).not.toEqual(today);
    expect(DAILY_QUOTES).toContain(today);
    expect(DAILY_QUOTES).toContain(tomorrow);
  });

  it("stores the shown date under a case-insensitive account-specific key", () => {
    expect(getQuoteStorageKey(" Admin@Nexora.demo ")).toBe("nexora-quote-of-day:admin@nexora.demo");
    expect(getQuoteStorageKey("admin@nexora.demo")).not.toBe(getQuoteStorageKey("finance@nexora.demo"));
  });
});
