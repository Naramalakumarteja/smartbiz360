import { describe, expect, it } from "vitest";
import { tutorialTracks, tutorialStorageKey } from "./tutorial";

describe("new-user tutorial content", () => {
  it("keeps the completion key scoped to a normalized user email", () => {
    expect(tutorialStorageKey(" Admin@Nexora.demo ")).toBe("nexora-tutorial-status:admin@nexora.demo");
    expect(tutorialStorageKey("admin@nexora.demo")).not.toBe(tutorialStorageKey("finance@nexora.demo"));
  });

  it("offers all six learning paths", () => {
    expect(tutorialTracks.map((track) => track.id)).toEqual([
      "start", "business", "analytics", "personalize", "admin", "databricks",
    ]);
  });

  it("gives every path four complete instructional steps and practical tips", () => {
    for (const track of tutorialTracks) {
      expect(track.steps, track.label).toHaveLength(4);
      for (const step of track.steps) {
        expect(step.title.trim().length, `${track.label}: title`).toBeGreaterThan(0);
        expect(step.body.trim().length, `${track.label}: body`).toBeGreaterThan(40);
        expect(step.tips.length, `${track.label}: tips`).toBeGreaterThanOrEqual(2);
        expect(step.tips.every((tip) => tip.trim().length > 0)).toBe(true);
      }
    }
  });

  it("marks administrator guidance separately from general-user learning paths", () => {
    expect(tutorialTracks.find((track) => track.id === "admin")?.adminOnly).toBe(true);
    expect(tutorialTracks.filter((track) => track.adminOnly).map((track) => track.id)).toEqual(["admin"]);
  });

  it("documents the demo-data boundary within the Databricks track", () => {
    const track = tutorialTracks.find((item) => item.id === "databricks");
    expect(track?.steps[3].body).toContain("synthetic dataset");
    expect(track?.steps[3].tips.join(" ")).toContain("shared company/tenant membership");
  });
});
