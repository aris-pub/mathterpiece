// fmt writes a value as an mtp literal (docs/spec/builtins.md, rule string-functions), and the
// runtime writes the same text as the compiler does when it folds the call (docs/spec/evaluation.md,
// rule same-value-at-both-times).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

const rt = load("fmt-literal");
const v = (name: string) => rt.value(rt.id(name), null);

describe("fmt with no format", () => {
  it("writes each kind of value as the compiler does", () => {
    const cases: [string, string, string][] = [
      ["a", "fa", "true"],
      ["b", "fb", "[1.5 1.5]"],
      ["e", "fe", "1.0+2.0i"],
      ["e2", "fe2", "1.0-2.0i"],
      ["f", "ff", "{3 3}"],
      ["g", "fg", "{[1.5 2.0] [1.0 3.0]}"],
      ["h", "fh", "1.5e+20"],
      ["i", "fi", "{true false}"],
      ["j", "fj", "{ab cd}"],
      ["l", "fl", "{1.5 none}"],
      ["m", "fm", "1.5 and true"],
    ];
    for (const [drawn, folded, text] of cases) {
      expect([drawn, v(drawn)]).toEqual([drawn, text]);
      expect([folded, v(folded)]).toEqual([folded, text]);
    }
  });

  it("follows a value that changes", () => {
    const k = rt.id("k");
    rt.write(k, null, -2);
    expect([v("a"), v("b"), v("i")]).toEqual(["false", "[-2.0 -2.0]", "{false false}"]);
    rt.write(k, null, 1.5);
  });

  // The runtime holds a ratio as a real until exact ratios land (bead mtp-ydd4.7.13).
  it.fails("writes a ratio as N/D", () => {
    expect([v("d"), v("fd")]).toEqual(["1/2", "1/2"]);
  });

  // The compiler keeps the int 2 of {1.5 2} an int and writes it as 2, while the runtime holds
  // every item of a list[real] as a real. Waiting for the author.
  it.fails("writes an int item of a list of reals as an int", () => {
    expect([v("c"), v("fc")]).toEqual(["{1.5 2}", "{1.5 2}"]);
  });
});
