// Conformance tests of the rule membership (docs/spec/types.md): (is X T) worked out while drawing
// is true when the value of X is in T, conditions included.
import { describe, expect, it } from "vitest";
import { corruptProblem } from "../../../src/corrupt.ts";
import { Player } from "../../../src/player.ts";
import { schemaProblem } from "../../../src/schema.ts";
import { compile, live } from "../compile.ts";

/** Whether the value e, written to x while drawing, is in T. */
function isIn(declared: string, t: string, e: string): unknown {
  const [rt, v] = live(`${declared} (bool b (is x ${t})) (button go (jump x ${e}))`);
  new Player(rt, rt.objects[rt.id("go")]!.animation!).seek(0);
  return v("b");
}

describe("rule membership: conditions while drawing", () => {
  it.each([
    ["(real x 0)", "(real (>= 2))", "2", true],
    ["(real x 0)", "(real (>= 2))", "1.5", false],
    ["(real x 0)", "(real (> 2))", "2", false],
    ["(real x 0)", "(int (<= 2))", "2", true],
    ["(real x 0)", "(int (<= 2))", "1.5", false],
    ["(real x 0)", "(int (<= 2))", "3", false],
    ["(real x 0)", "(real (<= 1/3))", "1/3", true],
    ["(int x 0)", "(int (<= 9007199254740993))", "9007199254740993", true],
    ["(int x 0)", "(int (<= 9007199254740993))", "9007199254740994", false],
    ["(ratio x 0)", "(ratio (< 2/3))", "2/3", false],
    ["(ratio x 0)", "(ratio (< 2/3))", "6004799503160661/9007199254740992", true],
    ["(ratio x 0)", "(ratio (one-of 1/2 1/3))", "1/3", true],
    ["(ratio x 0)", "(ratio (one-of 1/2 1/3))", "1/4", false],
    ["(ratio x 0)", "(real (<= 1/3))", "1/3", true],
    ["(string x '')", "(string (one-of 'a' 'b'))", "'b'", true],
    ["(string x '')", "(string (one-of 'a' 'b'))", "'c'", false],
    ["(string x '')", "(string (length 2))", "'ab'", true],
    ["(string x '')", "(string (length 2))", "'abc'", false],
    ["(bool x true)", "(bool (one-of true))", "false", false],
    ["(point x [1 1])", "(point (one-of [0 0]))", "[0 0]", true],
    ["(point x [1 1])", "(point (one-of [0 0]))", "[0 1]", false],
    ["(list[real] x {1})", "(list[real] (length 2))", "{1 2}", true],
    ["(list[real] x {1})", "(list[real] (length 2))", "{1 2 3}", false],
    ["(list[real] x {1})", "list[(real (>= 0))]", "{1 2}", true],
    ["(list[real] x {1})", "list[(real (>= 0))]", "{1 -2}", false],
    ["(list[real|none] x {1})", "list[(real (>= 0))]", "{1 none}", false],
    ["(list[real|none] x {1})", "list[(real|none (>= 0))]", "{1 none}", true],
    ["(real|none x 1)", "(real|none (>= 0))", "none", true],
    ["(real|none x 1)", "(real (>= 0))", "none", false],
    ["(real|none x 1)", "(real (>= 0))", "2", true],
    ["(type small int (<= 2)) (type big real (>= 10)) (real x 0)", "small|big", "12.5", true],
    ["(type small int (<= 2)) (type big real (>= 10)) (real x 0)", "small|big", "5", false],
  ])("with %s, (is x %s) after a write of %s is %s", (declared, t, e, expected) => {
    expect(isIn(declared, t, e)).toBe(expected);
  });

  it("a test with a type matches the schema and is not corrupt", () => {
    const d = compile("(type pos2 real (>= 0)) (real x 1) (bool b (is x pos2))");
    expect(schemaProblem(d)).toBe(null);
    expect(corruptProblem(d)).toBe(null);
  });
});
