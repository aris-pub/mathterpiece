// Conformance tests of the rule spreads (docs/spec/scene.md): a read and a write of an attribute of
// a group reach the shapes of each group in it.
import { describe, expect, it } from "vitest";
import { corruptProblem } from "../../../src/corrupt.ts";
import { Player } from "../../../src/player.ts";
import { schemaProblem } from "../../../src/schema.ts";
import { compile, live } from "../compile.ts";

const NESTED = "(scene s (group h (circle a (r 1)) (group k (circle b (r 2))))) ";
const COLUMN = "(scene s (column h (row k (circle b (r 2)) (rect d)) (row m (circle c (r 3))))) ";
const MOTIF = "(motif gg () (group u (circle f (r 1) (fill #'ff0000')))) (scene s (row h (gg a) (gg b))) ";

/** Plays the movement of the button b to its end. */
function press(source: string) {
  const [rt, v] = live(source);
  const player = new Player(rt, rt.objects[rt.id("z")]!.animation!);
  player.seek(player.duration);
  return v;
}

describe("rule spreads: groups in a group", () => {
  it("reads a list for each group", () => {
    const [rt, v] = live(NESTED + "(list[real|list[real]] w h.r)");
    expect(v("w")).toEqual([1, [2]]);
    rt.write(rt.id("b"), "r", 5);
    expect(v("w")).toEqual([1, [5]]);
  });

  it("reads none for a member with no such attribute", () => {
    expect(live(COLUMN + "(list w h.r)")[1]("w")).toEqual([[2, null], [3]]);
  });

  it("writes each shape at any depth", () => {
    const v = press(NESTED + "(list[real|list[real]] w h.r) (button z (move h.r (to 4) (duration 1)))");
    expect(v("w")).toEqual([4, [4]]);
  });

  it.each([
    ["opacity", 0.5],
    ["r", 4],
  ])("a write of a slider to h.%s reaches each shape at any depth", (attr, x) => {
    const doc = compile(NESTED + `(slider t h.${attr} (from 0) (to 5))`);
    expect(schemaProblem(doc) ?? corruptProblem(doc)).toBeNull();
    const [rt, v] = live(NESTED + `(slider t h.${attr} (from 0) (to 5))`);
    const [id, target] = rt.objects[rt.id("t")]!.target!;
    rt.write(id, target, x);
    expect([v("a", attr), v("b", attr)]).toEqual([x, x]);
  });

  it("writes each shape of the rows in a column", () => {
    const v = press(COLUMN + "(button z (move h.r (to 4) (duration 1)))");
    expect([v("b", "r"), v("c", "r")]).toEqual([4, 4]);
  });

  it("writes only the shapes that have the attribute", () => {
    const source = "(scene s (group h (circle a (r 1)) (rect b))) (button z (move h.r (to 4) (duration 1)))";
    const doc = compile(source);
    expect(schemaProblem(doc) ?? corruptProblem(doc)).toBeNull();
    expect(press(source)("a", "r")).toBe(4);
  });

  it("reads and writes the shapes of a motif", () => {
    const [, v] = live(MOTIF + "(list w h.fill)");
    expect(v("w")).toEqual([[["#ff0000ff"]], [["#ff0000ff"]]]);
    const after = press(MOTIF + "(list w h.fill) (button z (move h.fill (to #'0000ff') (duration 1)))");
    expect(after("w")).toEqual([[["#0000ffff"]], [["#0000ffff"]]]);
  });

  it.each([
    COLUMN + "(button z (move h.r (to 4) (duration 1)))",
    MOTIF + "(button z (move h.fill (to #'0000ff') (duration 1)))",
    NESTED + "(list[real|list[real]] w h.r)",
    COLUMN + "(list w h.r)",
    MOTIF + "(list w h.fill)",
  ])("the loader takes %s", (source) => {
    const doc = compile(source);
    expect(schemaProblem(doc) ?? corruptProblem(doc)).toBeNull();
  });
});
