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

describe("rule membership: values of a union that are held alike while drawing", () => {
  it.each([
    ["(string|color x 'a')", "color", "'#ff0000ff'", false],
    ["(string|color x 'a')", "string", "'#ff0000ff'", true],
    ["(string|color x 'a')", "string", "'light-dark(#000000ff, #ffffffff)'", true],
    ["(string|color x 'a')", "color", "'light-dark(#000000ff, #ffffffff)'", false],
    ["(string|color x 'a')", "color", "#'red'", true],
    ["(string|color x 'a')", "string", "#'red'", false],
    ["(string|color x #'red')", "string", "'a'", true],
    ["(point|list[real] x [0 0])", "point", "{1 2}", false],
    ["(point|list[real] x [0 0])", "list[real]", "{1 2}", true],
    ["(point|list[real] x {1})", "list[real]", "[1 2]", false],
    ["(point|list[real] x {1})", "point", "[1 2]", true],
    ["(point|list[string] x [0 0])", "list[string]", "[1 2]", false],
    ["(list[int]|list[real] x {1})", "list[int]", "{1.5}", false],
    ["(list[int]|list[real] x {1})", "list[int]", "{1 2}", true],
    ["(list[int]|list[real] x {1})", "list[real]", "{1.5}", true],
    ["(list[string]|list[color] x {'a'})", "list[color]", "{'#ff0000ff'}", false],
    ["(list[string]|list[color] x {'a'})", "list[string]", "{#'red'}", false],
    ["(list[string]|list[color] x {'a'})", "list[color]", "{#'red'}", true],
    ["(list[point]|list[list[real]] x {[1 2]})", "list[point]", "{{1 2}}", false],
    ["(list[point]|list[list[real]] x {[1 2]})", "list[list[real]]", "{[1 2]}", false],
  ])("with %s, (is x %s) after a write of %s is %s", (declared, t, e, expected) => {
    expect(isIn(declared, t, e)).toBe(expected);
  });

  it("an item of a list of strings and colors keeps its kind", () => {
    const [rt, v] = live("(list[string|color] x {#'red'}) (bool b (is x[0] color)) (button go (jump x {'#ff0000ff'}))");
    expect(v("b")).toBe(true);
    new Player(rt, rt.objects[rt.id("go")]!.animation!).seek(0);
    expect(v("b")).toBe(false);
  });

  it("a string keeps its kind when it is passed to a parameter of a union", () => {
    const [, v] = live("(func h ((string|color c)) (is c color)) (string k '#ff0000ff') (bool b (h k))");
    expect(v("b")).toBe(false);
  });

  it("a list of strings keeps the kind of its items when it is passed to a list of a union", () => {
    const [, v] = live("(func h ((list[string|color] l)) (is l[0] color)) (list[string] k {'#ff0000ff'}) (bool b (h k))");
    expect(v("b")).toBe(false);
  });

  it("an item of a list made from a variable keeps the kind of the variable", () => {
    const [, v] = live("(string|color x '#ff0000ff') (list[string|color] l {x #'red'}) (bool b (is l[0] color))");
    expect(v("b")).toBe(false);
  });

  it("a read of x where (is x T) is true holds the value itself", () => {
    const [rt, v] = live(
      "(string|color x 'a') (string s (if (is x string) x 'n')) (color k (if (is x color) x #'blue')) (button go (jump x #'red'))",
    );
    expect(v("s")).toBe("a");
    expect(v("k")).toBe("#0000ffff");
    new Player(rt, rt.objects[rt.id("go")]!.animation!).seek(0);
    expect(v("s")).toBe("n");
    expect(v("k")).toBe("#ff0000ff");
  });

  it("a point of a union with lists is written in a string as a point", () => {
    const text = (source: string) => live(source)[1]("g");
    const [rt, v] = live("(point|list[real] x [1 2]) (string g f'{x}') (button go (jump x {1 2}))");
    expect(v("g")).toBe(text("(point x [1 2]) (string g f'{x}') (button go (jump x [0 0]))"));
    new Player(rt, rt.objects[rt.id("go")]!.animation!).seek(0);
    expect(v("g")).toBe(text("(list[real] x {1 2}) (string g f'{x}') (button go (jump x {0}))"));
  });

  it("a point of a union with lists keeps its kind while a move runs", () => {
    const [rt, v] = live("(point|list[real] x [1 2]) (bool b (is x point)) (string g f'{x}') (button go (move x (to [3 4]) (duration 1)))");
    new Player(rt, rt.objects[rt.id("go")]!.animation!).seek(0.5);
    expect(v("b")).toBe(true);
    expect(v("g")).toBe(live("(point x [2 3]) (string g f'{x}') (button go (jump x [0 0]))")[1]("g"));
  });

  it("a function of a union with strings is a function", () => {
    const [, v] = live(
      "(func h ((func[real real]|string f)) (is f func[real real])) (real k 1) (bool b (h (fn ((real a)) (* a k)))) (bool c (h 'z'))",
    );
    expect(v("b")).toBe(true);
    expect(v("c")).toBe(false);
  });

  it("a string is not equal to a color with the same text", () => {
    const [, v] = live("(string|color x '#ff0000ff') (string|color y #'red') (bool b (= x y)) (bool c (= x '#ff0000ff'))");
    expect(v("b")).toBe(false);
    expect(v("c")).toBe(true);
  });
});

describe("rule membership: the .mtpc of a tagged union", () => {
  it("matches the schema and is not corrupt", () => {
    const d = compile(
      "(string|color x 'a') (point|list[real] p [1 2]) (list[string|color] l {'a' #'red'}) " +
        "(bool b (is x color)) (bool c (is l list[color])) (bool e (is p point))",
    );
    expect(schemaProblem(d)).toBe(null);
    expect(corruptProblem(d)).toBe(null);
  });
});
