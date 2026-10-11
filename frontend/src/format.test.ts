import { describe, it, expect } from "vitest";
import { money, title } from "./format";
describe("business display formatting", () => {
  it("handles losses and zero in INR", () => {
    expect(money(-250000)).toContain("-");
    expect(money(0)).toContain("₹");
    expect(money(250000)).not.toContain("NaN");
  });
  it("makes API field names readable", () => {
    expect(title("gross_profit")).toBe("Gross Profit");
    expect(title("supply-chain")).toBe("Supply Chain");
  });
});
