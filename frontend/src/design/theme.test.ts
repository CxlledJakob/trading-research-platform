import { describe, expect, it } from "vitest";

import { parseChoice, resolveTheme } from "./theme";

describe("theme", () => {
  it("falls back to the system choice for unknown stored values", () => {
    expect(parseChoice(null)).toBe("system");
    expect(parseChoice("blue")).toBe("system");
    expect(parseChoice("dark")).toBe("dark");
    expect(parseChoice("light")).toBe("light");
  });

  it("follows the system only when the choice is system", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });
});
