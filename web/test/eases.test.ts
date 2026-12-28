// The ease and the path of a movement that are known only while drawing
// (docs/spec/compiled-format.md, rule mtpc-transitions).
import { FileRuntime } from "./file-runtime.ts";
import { describe, expect, it } from "vitest";
import { Player } from "../src/player.ts";
import { Runtime } from "../src/runtime.ts";
import { corruptProblem } from "../src/corrupt.ts";
import { schemaProblem } from "../src/schema.ts";
import { compile } from "./conformance/compile.ts";

const HEAD = `(real k 0) (real n 0.5 (>= 0) (<= 1)) (bool b true) (point p [0 0])
(func square ((unit t)) (* t t))
`;

/** The live model of a source with one animation, and the value of name at a time of it. */
function played(move: string): [Runtime, (name: string, time: number) => unknown] {
  const doc = compile(`${HEAD}(button go ${move})`);
  expect(schemaProblem(doc)).toBe(null);
  expect(corruptProblem(doc)).toBe(null);
  const rt = new FileRuntime(doc);
  const player = new Player(rt, rt.objects.findIndex((o) => o.kind === "animation"));
  return [
    rt,
    (name, time) => {
      player.seek(time);
      return rt.value(rt.id(name), null);
    },
  ];
}

const LET = "(let ((c (* 0.5 n))) (fn ((unit t)) (* t c)))";

describe("an ease that is known only while drawing", () => {
  it("keeps the names that its function reads, with their values when the move starts", () => {
    const [rt, at] = played(`(move k (to 10) (duration 1) (ease ${LET}))`);
    expect(at("k", 0.5)).toBeCloseTo(1.25);
    rt.write(rt.id("n"), null, 1);
    expect(at("k", 0.5)).toBeCloseTo(1.25);
    expect(at("k", 1)).toBeCloseTo(2.5);
  });

  it("is chosen when the move starts", () => {
    const [rt, at] = played("(move k (to 10) (duration 1) (ease (if b square (fn ((unit t)) t))))");
    expect(at("k", 0.5)).toBeCloseTo(2.5);
    rt.write(rt.id("b"), null, false);
    expect(at("k", 0.4)).toBeCloseTo(1.6);
  });

  it("is worked out again in each round", () => {
    const [rt, at] = played(`(in-order (rounds 2) (move k (to 10) (duration 1) (ease ${LET})) (move k (to 0) (duration 1)))`);
    expect(at("k", 0.5)).toBeCloseTo(1.25);
    rt.write(rt.id("n"), null, 1);
    for (const t of [1, 1.5]) at("k", t);
    expect(at("k", 2)).toBeCloseTo(0);
    expect(at("k", 2.5)).toBeCloseTo(2.5);
  });

  it("may be a built-in function", () => {
    const [, at] = played("(move k (to 10) (duration 1) (ease sqrt))");
    expect(at("k", 0.25)).toBeCloseTo(5);
  });
});

describe("a path that is known only while drawing", () => {
  it("keeps the names that its function reads", () => {
    const [, at] = played("(move p (to [10 20]) (duration 1) (path (let ((c (* 0.5 n))) (fn (u v e) (lerp u v (* c e))))))");
    expect(at("p", 1)).toEqual([2.5, 5]);
  });
});
