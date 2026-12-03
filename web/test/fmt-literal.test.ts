// fmt writes a value as an mtp literal (docs/spec/builtins.md, rule string-functions), and the
// runtime writes the same text as the compiler does when it folds the call (docs/spec/evaluation.md,
// rule same-value-at-both-times).
import { describe, expect, it } from "vitest";
import { Player } from "../src/player.ts";
import { load, played } from "./helpers.ts";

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

  it("writes a ratio as N/D", () => {
    expect([v("d"), v("fd")]).toEqual(["1/2", "1/2"]);
  });

  // docs/spec/types.md, rule conversions: an int is accepted where a real is expected, and is
  // not converted, so fmt writes it as an int.
  it("writes an int item of a list of reals as an int", () => {
    expect([v("c"), v("fc")]).toEqual(["{1.5 2}", "{1.5 2}"]);
  });

  it("writes an int that a real is expected to hold as an int, as the compiler folds it", () => {
    const cases: [string, string, string][] = [
      ["n1", "fn1", "{1.5 2}"],
      ["n3", "fn3", "1/2"],
      ["n4", "fn4", "2"],
      ["n5", "fn5", "{3.0 4}"],
      ["n6", "fn6", "3"],
      ["n7", "fn7", "2"],
      ["n8", "fn8", "2"],
    ];
    for (const [drawn, folded, text] of cases) {
      expect([drawn, v(drawn)]).toEqual([drawn, text]);
      expect([folded, v(folded)]).toEqual([folded, text]);
    }
  });

  it("writes a value that a movement wrote by its kind", () => {
    const own = load("fmt-literal");
    const text = (name: string) => own.value(own.id(name), null);
    const run = (name: string, t: number) => new Player(own, played(own, name)).seek(t);
    expect([text("sw"), text("sws")]).toEqual(["1", "{1.5 2}"]);
    run("jump", 0);
    expect(text("sw")).toBe("3");
    run("real", 0);
    expect(text("sw")).toBe("3.0");
    run("jump", 0);
    expect(text("sw")).toBe("3");
    run("slow", 1);
    expect(text("sw")).toBe("4.0");
    run("list", 0);
    expect(text("sws")).toBe("{1 2.0}");
  });

  it("writes a real that is a whole number as a real", () => {
    expect(v("n2")).toBe("2.0");
  });

  it("writes reals once the value changes to a real", () => {
    const k = rt.id("k");
    rt.write(k, null, -2);
    expect([v("n3"), v("n4"), v("n6"), v("n8")]).toEqual(["0.75", "1.5", "2.5", "1.5"]);
    rt.write(k, null, 1.5);
    expect([v("n3"), v("n4")]).toEqual(["1/2", "2"]);
  });
});
