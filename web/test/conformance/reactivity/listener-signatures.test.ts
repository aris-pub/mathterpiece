// Conformance tests of the rule listener-signatures (docs/spec/reactivity.md): the movement of an
// on-drag or an on-pointermove is any instant, and the runtime executes the whole movement at each
// motion of the pointer. The .mtpc holds such a movement as an animation when it is not one move
// (Rule mtpc-listener-entries).
import { describe, expect, it } from "vitest";
import { corruptProblem } from "../../../src/corrupt.ts";
import { type MtpModel, define, runtimeOf } from "../../../src/elements.ts";
import type { Runtime } from "../../../src/runtime.ts";
import { schemaProblem } from "../../../src/schema.ts";
import { compile } from "../compile.ts";

define();

const DECLARED = "(real k 0) (real j 0) ";
const SCENE = "(scene s (circle c (r 1)) (circle d (r 1) (shift [5 5]))) ";
const source = (listeners: string, more = "") => `${DECLARED}${more}${SCENE}(canvas v s ${listeners})`;
const GROUP = "(at-once (move k (to p.x)) (move j (to p.y)))";

/** The page of a source: its values by name, and a way to send an event of the pointer to a shape,
 * or to the canvas. The page has no layout, so one pixel is one unit, with y up in the scene. */
function page(text: string) {
  document.body.innerHTML = `<mtp-model id="m"></mtp-model><mtp-canvas model="m" name="v"></mtp-canvas>`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = compile(text);
  const rt = runtimeOf(model) as Runtime;
  const svg = document.querySelector("mtp-canvas svg")!;
  const send = (shape: string | null, type: string, x: number, y: number) => {
    const el = shape === null ? svg : document.querySelector(`mtp-canvas [data-mtp-id="${rt.id(shape)}"]`)!;
    el.dispatchEvent(new PointerEvent(type, { bubbles: true, clientX: x, clientY: y, pointerId: 1, pointerType: "mouse" }));
  };
  return {
    send,
    v: (name: string) => rt.value(rt.id(name), null),
    at: (name: string, attr: string) => rt.value(rt.id(name), attr),
  };
}

describe("rule listener-signatures: the movement of an on-drag or an on-pointermove is any instant", () => {
  it("the loader takes an on-drag and an on-pointermove whose movement is a group of two moves", () => {
    for (const kind of ["on-drag", "on-pointermove"]) {
      const doc = compile(source(`(${kind} c (as p) ${GROUP})`));
      expect(schemaProblem(doc) ?? corruptProblem(doc)).toBe(null);
    }
    const doc = compile(source(`(on-pointermove (as p) ${GROUP})`));
    expect(schemaProblem(doc) ?? corruptProblem(doc)).toBe(null);
  });

  it("a drag with a group of two moves writes both targets at each motion of the pointer", () => {
    const p = page(source(`(on-drag c (as p) ${GROUP})`));
    p.send("c", "pointerdown", 0, 0);
    p.send(null, "pointermove", 2, -3);
    expect([p.v("k"), p.v("j")]).toEqual([2, 3]);
    p.send(null, "pointermove", 4, 1);
    expect([p.v("k"), p.v("j")]).toEqual([4, -1]);
    p.send(null, "pointerup", 4, 1);
    p.send(null, "pointermove", 9, 9);
    expect([p.v("k"), p.v("j")]).toEqual([4, -1]);
  });

  it("the name of a drag with a group is the position of the shape at the press plus the motion since", () => {
    const p = page(source(`(on-drag d (as p) ${GROUP})`));
    p.send("d", "pointerdown", 5, -5);
    p.send(null, "pointermove", 6, -7);
    expect([p.v("k"), p.v("j")]).toEqual([1, 2]);
  });

  it("an on-pointermove with a group of two moves writes both targets at each motion", () => {
    const p = page(source(`(on-pointermove c (as p) ${GROUP})`));
    p.send("c", "pointermove", 1, -2);
    expect([p.v("k"), p.v("j")]).toEqual([1, 2]);
    const q = page(source(`(on-pointermove (as p) ${GROUP})`));
    q.send(null, "pointermove", 3, -4);
    expect([q.v("k"), q.v("j")]).toEqual([3, 4]);
    q.send(null, "pointermove", 5, -6);
    expect([q.v("k"), q.v("j")]).toEqual([5, 6]);
  });

  it("in an in-order of moves, a later move reads what the earlier one wrote", () => {
    const p = page(source("(on-drag c (as p) (in-order (move k (to p.x)) (move j (to (* 2 k)))))"));
    p.send("c", "pointerdown", 0, 0);
    p.send(null, "pointermove", 3, 0);
    expect([p.v("k"), p.v("j")]).toEqual([3, 6]);
  });

  it("a use of an animation of two moves is executed whole", () => {
    const animation = "(animation put ((point at)) (at-once (move k (to at.x)) (move j (to at.y)))) ";
    const p = page(source("(on-drag c (as p) (put p))", animation));
    p.send("c", "pointerdown", 0, 0);
    p.send(null, "pointermove", 2, -1);
    expect([p.v("k"), p.v("j")]).toEqual([2, 1]);
  });

  it("the guards limit each target of the group", () => {
    const p = page(source(`(on-drag c (as p) ${GROUP} (<= k 1) (>= j 0))`));
    p.send("c", "pointerdown", 0, 0);
    p.send(null, "pointermove", 3, 2);
    expect([p.v("k"), p.v("j")]).toEqual([1, 0]);
    const q = page(source(`(on-pointermove (as p) ${GROUP} (<= j 2))`));
    q.send(null, "pointermove", 3, -4);
    expect([q.v("k"), q.v("j")]).toEqual([3, 2]);
  });

  it("a drag with a group holds both targets against a writer of lower priority", () => {
    const p = page(
      source(`(on-drag c (as p) ${GROUP}) (on-pointermove (priority 100) (at-once (move k (to 50)) (move j (to 50))))`),
    );
    p.send("c", "pointerdown", 0, 0);
    p.send(null, "pointermove", 2, -3);
    expect([p.v("k"), p.v("j")]).toEqual([2, 3]);
    p.send(null, "pointermove", 4, -1);
    expect([p.v("k"), p.v("j")]).toEqual([4, 1]);
  });

  it("an if of two moves picks its branch again at each motion of the pointer", () => {
    const choice = "(if (> p.x 0) (move k (to p.x)) (move j (to p.y)))";
    const p = page(source(`(on-drag c (as p) ${choice})`));
    p.send("c", "pointerdown", 0, 0);
    p.send(null, "pointermove", 2, -3);
    expect([p.v("k"), p.v("j")]).toEqual([2, 0]);
    p.send(null, "pointermove", -1, -4);
    expect([p.v("k"), p.v("j")]).toEqual([2, 4]);
    const q = page(source(`(on-pointermove (as p) ${choice})`));
    q.send(null, "pointermove", 3, -4);
    expect([q.v("k"), q.v("j")]).toEqual([3, 0]);
    q.send(null, "pointermove", -5, -6);
    expect([q.v("k"), q.v("j")]).toEqual([3, 6]);
  });

  it("a drag of one move keeps the shape under the pointer", () => {
    const p = page(source("(on-drag c (as p) (move c.pos (to p)))"));
    p.send("c", "pointerdown", 0.5, 0);
    p.send(null, "pointermove", 2.5, -1);
    expect([p.at("c", "x"), p.at("c", "y")]).toEqual([2, 1]);
  });
});
