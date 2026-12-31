import { expect, it } from "vitest";
import { checklist, money, Draft } from "./api";
it("keeps renamed exclusions and approval labels consistent", () => {
  const d = {
    items: [
      {
        id: "a",
        title: "Mobile application",
        classification: "Confirmed",
        section: "Deliverables",
      },
      { id: "b", title: "Mobile app", classification: "Excluded" },
    ],
    cards: [{ id: "tracking", kind: "binary", question: "Tracking?" }],
    answers: { tracking: "Include" },
  } as unknown as Draft;
  expect(checklist(d)).toBe("- [ ] Tracking? (pending joint approval)");
  expect(checklist(d, true)).toBe("- [ ] Tracking?");
});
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
