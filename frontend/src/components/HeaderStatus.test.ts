import { expect, it } from "vitest";

import { updateLabel } from "./HeaderStatus";

it("names today's update by its time and older ones by date", () => {
  const now = new Date(2026, 9, 31, 18, 0);
  expect(updateLabel(new Date(2026, 9, 31, 14, 5).toISOString(), now)).toBe("heute 14:05");
  expect(updateLabel(new Date(2026, 9, 29, 9, 30).toISOString(), now)).toBe("29.10. 09:30");
  expect(updateLabel(null, now)).toBe("noch kein Update");
});
