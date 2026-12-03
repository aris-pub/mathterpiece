// (color-of S) gives the color that the string S names, and none for any other text
// (docs/spec/lexical.md, Rule color-literals). The runtime reads the text as the compiler does when
// it folds the call (docs/spec/evaluation.md, rule same-value-at-both-times).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

const rt = load("color-of");
const v = (name: string) => rt.value(rt.id(name), null);

describe("color-of while drawing", () => {
  it("gives the same color as the folded call", () => {
    for (const k of ["a", "b", "c", "d", "e"]) {
      expect([k, v(`k${k}`)]).toEqual([k, v(`f${k}`)]);
    }
    expect(v("ka")).toBe("#ff0000ff");
  });

  it("gives none for text that names no color", () => {
    expect(v("kz")).toBeNull();
  });

  it("follows a string that changes", () => {
    const z = rt.id("z");
    rt.write(z, null, "blue");
    expect(v("kz")).toBe("#0000ffff");
    rt.write(z, null, "#12");
    expect(v("kz")).toBeNull();
    rt.write(z, null, "zzz");
  });
});
