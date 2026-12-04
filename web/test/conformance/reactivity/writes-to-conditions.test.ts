// Conformance tests of the rule writes-to-conditions (docs/spec/reactivity.md): a number below the c
// of (>= c), or above the c of (<= c), becomes c, and a container declared real holds it as a real
// (docs/spec/evaluation.md, rule number-types).
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { live } from "../compile.ts";

/** The text of p, declared with the conditions, after a write of x. */
function after(conditions: string, x: number): unknown {
  const [rt, v] = live(`(real p 0.5 ${conditions}) (string shown (fmt p))`);
  rt.write(rt.id("p"), null, x);
  return v("shown");
}

describe("rule writes-to-conditions: a number written to a real", () => {
  it.each([
    ["(>= 0) (<= 1)", 1.4, "1.0"],
    ["(>= 0) (<= 1)", -3, "0.0"],
    ["(>= 0.0) (<= 1.0)", 1.4, "1.0"],
    ["(>= 1/4) (<= 2/3)", 1.4, "0.6666666666666666"],
    ["(>= 1/4) (<= 2/3)", 0, "0.25"],
    ["(>= 0) (<= 1)", 1, "1.0"],
    ["(>= 0) (<= 1)", 0.75, "0.75"],
  ])("is held as a real with the conditions %s after a write of %s", (conditions, x, text) => {
    expect(after(conditions, x)).toBe(text);
  });

  it.each([
    ["(jump p 3)", "3.0"],
    ["(jump p n)", "3.0"],
    ["(jump p 1/2)", "0.5"],
    ["(jump p q)", "0.5"],
    ["(move p (to 3) (duration 1))", "3.0"],
  ])("is held as a real when the writer is %s", (movement, text) => {
    const [rt, v] = live(`(real p 7) (int n 3) (ratio q 1/2) (string shown (fmt p)) (button b ${movement})`);
    const player = new Player(rt, rt.objects[rt.id("b")]!.animation!);
    player.seek(player.duration);
    expect(v("shown")).toBe(text);
  });

  it.each([
    ["(jump ps {1 2})", "{1.0 2.0}"],
    ["(jump ps {1/2 1/3})", "{0.5 0.3333333333333333}"],
    ["(jump ps {q q})", "{0.5 0.5}"],
  ])("is held as a real in a list when the writer is %s", (movement, text) => {
    const [rt, v] = live(`(list[real] ps {7.5 8}) (ratio q 1/2) (string shown (fmt ps)) (button b ${movement})`);
    new Player(rt, rt.objects[rt.id("b")]!.animation!).seek(0);
    expect(v("shown")).toBe(text);
  });
});

/** The text of n after a movement writes the value of the expression e to it. The movement writes
 * a free variable w, which has the type of n without its conditions, so the compiler does not know
 * the value (rule written-values). */
function moved(declared: string, e: string): unknown {
  const type = declared.slice(1, declared.indexOf(" n "));
  const [rt, v] = live(`${declared} (${type} w ${e}) (string shown (fmt n)) (button b (jump n w))`);
  new Player(rt, rt.objects[rt.id("b")]!.animation!).seek(0);
  return v("shown");
}

describe("rule writes-to-conditions: a number written to a ratio or an int", () => {
  it.each([
    ["(ratio n 1/2 (<= 2/3))", "5", "2/3"],
    ["(ratio n 1/2 (<= 2/3))", "3/4", "2/3"],
    ["(ratio n 1/2 (<= 2/3))", "1/3", "1/3"],
    ["(ratio n 1/2 (>= 1/3))", "0", "1/3"],
    ["(ratio n 1/2 (>= 1/3) (<= 2/3))", "-4", "1/3"],
    ["(ratio n 1/2 (< 2/3))", "2/3", "1/2"],
    ["(ratio n 1/2 (< 2/3))", "6004799503160661/9007199254740992", "6004799503160661/9007199254740992"],
    ["(int n 1 (<= 9007199254740993))", "9007199254740994", "9007199254740993"],
    ["(ratio n 1/2 (one-of 1/2 1/3))", "1/3", "1/3"],
    ["(ratio n 1/2 (one-of 1/2 1/3))", "1/4", "1/2"],
    ["(real n 1 (one-of 1 1/4))", "1/4", "0.25"],
    ["(point n [0 0] (one-of [0 0] [1 2]))", "[1 2]", "[1.0 2.0]"],
    ["(point n [0 0] (one-of [0 0] [1 2]))", "[1 3]", "[0.0 0.0]"],
    ["(list[ratio] n {1/2} (one-of {1/2} {1/3}))", "{1/3}", "{1/3}"],
    ["(list[ratio] n {1/2} (one-of {1/2} {1/3}))", "{1/4}", "{1/2}"],
  ])("%s holds after a write of %s: %s", (declared, e, text) => {
    expect(moved(declared, e)).toBe(text);
  });

  it("a slider writes to a ratio", () => {
    const [rt, v] = live("(ratio n 1/2 (<= 2/3)) (string shown (fmt n))");
    rt.write(rt.id("n"), null, 0.9);
    expect(v("shown")).toBe("2/3");
  });
});

describe("rule writes-to-conditions: a string written to a string of a fixed length", () => {
  it.each([
    ["ab", "cd", "cd"],
    ["ab", "cde", "ab"],
    ["ab", "", "ab"],
    ["ab", "é\u{1f600}", "é\u{1f600}"],
    ["", "a", ""],
  ])("a string that holds %j holds, after a write of %j, %j", (held, written, after) => {
    const [rt, v] = live(`(string x '${held}' (length ${[...held].length}))`);
    rt.write(rt.id("x"), null, written);
    expect(v("x")).toBe(after);
  });

  it("is written by a movement", () => {
    const [rt, v] = live("(string n 'ab' (length 2)) (button b (jump n 'cd'))");
    new Player(rt, rt.objects[rt.id("b")]!.animation!).seek(0);
    expect(v("n")).toBe("cd");
  });

  it("is written in a list of strings, each of a fixed length", () => {
    const [rt, v] = live("(list[(string (length 2))] n {'ab' 'cd'} (length 2))");
    rt.write(rt.id("n"), null, ["ef", "gh"]);
    expect(v("n")).toEqual(["ef", "gh"]);
  });
});

describe("rule writes-to-conditions: a whole list written to a list whose items have conditions", () => {
  it.each([
    ["list[(real (>= 0) (<= 3))]", "{1 1}", [5, 5], [3, 3]],
    ["list[(real (>= 0) (<= 3))]", "{1 1}", [-1, 2], [0, 2]],
    ["list[(int (>= 0))]", "{1 1}", [2.6, -4], [3, 0]],
    ["list[(real (> 0))]", "{1 1}", [2, 0], [1, 1]],
    ["list[(real (one-of 1 2))]", "{1 1}", [2, 3], [1, 1]],
    ["list[(list[(real (<= 1))])]", "{{0} {0}}", [[5], [0.5]], [[1], [0.5]]],
  ])("%s that holds %s holds, after a write of %j, %j", (t, held, written, after) => {
    const [rt, v] = live(`(${t} l ${held})`);
    rt.write(rt.id("l"), null, written);
    expect(v("l")).toEqual(after);
  });

  it("is brought into the conditions when a movement writes it", () => {
    const [rt, v] = live("(list[(real (>= 0) (<= 3))] l {1 1}) (list[real] w {5 5}) (button b (jump l w))");
    new Player(rt, rt.objects[rt.id("b")]!.animation!).seek(0);
    expect(v("l")).toEqual([3, 3]);
  });
});
