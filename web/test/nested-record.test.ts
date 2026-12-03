// A record in a record, read while drawing (docs/spec/heads.md, the contexts of record).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

describe("a record in a record", () => {
  it("is read through the outer one, and follows a write", () => {
    const rt = load("nested-record");
    expect(rt.value(rt.id("w"), null)).toBe(2);
    expect(rt.value(rt.id("c"), "stroke")).toBe("#112233ff");
    rt.write(rt.id("style.edge.width"), null, 3);
    expect(rt.value(rt.id("w"), null)).toBe(6);
  });
});
