import { expect, it } from "vitest";
import { checklist, money, Draft } from "./api";
it("formats Indian minor units", () => {
  expect(money({ currency: "INR" } as Draft, 123456789)).toBe("₹12,34,567.89");
  expect(money({} as Draft, null)).toBe("Unpriced");
});
it("keeps exclusions out", () => {
  expect(
    checklist({
      items: [
        { title: "App", classification: "Excluded", section: "Deliverables" },
      ],
      cards: [],
    } as unknown as Draft),
  ).toBe("");
});
