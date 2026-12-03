import { describe, expect, test } from "vitest";

import { typedOrcid } from "@/identity";

describe("typedOrcid", () => {
  test.each([
    "0000-0002-1825-0097",
    " ORCID:0000-0002-1825-0097 ",
    "orcid:0000-0002-1825-0097",
    "https://orcid.org/0000-0002-1825-0097",
    "http://www.orcid.org/0000-0002-1825-0097",
    "orcid.org/0000-0002-1825-0097",
  ])("reads %j as the CURIE", (text) => {
    expect(typedOrcid(text)).toBe("ORCID:0000-0002-1825-0097");
  });

  test("reads a checksum of x as X", () => {
    expect(typedOrcid("0000-0002-1694-233x")).toBe("ORCID:0000-0002-1694-233X");
  });

  test("reads nothing as nothing", () => {
    expect(typedOrcid("  ")).toBe("");
  });
});
