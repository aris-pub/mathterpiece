// Conformance tests of the rule pointer-binding (docs/spec/reactivity.md): the name of an (as N) in a
// listener is the position of the pointer when the movement starts, measured as the position
// of the source is.
import { beforeEach, describe, expect, it } from "vitest";
import { corruptProblem } from "../../../src/corrupt.ts";
import type { Doc, Obj } from "../../../src/doc.ts";
import { type MtpModel, define, frames, runtimeOf } from "../../../src/elements.ts";
import type { Runtime } from "../../../src/runtime.ts";
import { schemaProblem } from "../../../src/schema.ts";
import { compile } from "../compile.ts";

define();

let queued: ((ms: number) => void)[] = [];
let clock = 0;
frames.request = (callback) => {
  queued.push(callback);
};

beforeEach(() => {
  queued = [];
  clock = 0;
});

function pass(seconds: number): void {
  for (let t = 0; t < seconds - 1e-9; t += 0.1) {
    clock += 100;
    const now = queued;
    queued = [];
    for (const f of now) f(clock);
  }
}

const DECLARED = "(real k 0) (real m 0) (point q [0 0]) ";
const SCENE = "(scene s (group g (shift [2 0]) (circle c (r 1))) (circle d (r 1) (shift [5 5]))) ";
const source = (listener: string, more = "") => `${DECLARED}${more}${SCENE}(canvas v s ${listener})`;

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

function click(p: ReturnType<typeof page>, shape: string, x: number, y: number): void {
  p.send(shape, "pointerdown", x, y);
  p.send(shape, "pointerup", x, y);
  pass(0.1);
}

describe("rule pointer-binding", () => {
  it.each(["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"])(
    "the loader takes an %s whose movement reads the name",
    (kind) => {
      for (const to of ["1", "q.x"]) {
        const doc = compile(source(`(${kind} c (as q) (move k (to ${to}) (duration 1)))`));
        expect(schemaProblem(doc) ?? corruptProblem(doc)).toBe(null);
      }
    },
  );

  it("the name is the point of a click, measured as the position of the source is", () => {
    const p = page(source("(on-click c (as at) (move q (to at))) (on-click d (as at) (move k (to at.x)))"));
    click(p, "c", 3, -1);
    expect(p.v("q")).toEqual([1, 1]);
    // The shift of d is undone too.
    click(p, "d", 3, -1);
    expect(p.v("k")).toBe(-2);
  });

  it("a source whose position is set to the name is drawn under the pointer", () => {
    const p = page(source("(on-click d (as at) (at-once (move d.x (to at.x)) (move d.y (to at.y))))"));
    click(p, "d", 3, -1);
    expect([p.at("d", "x"), p.at("d", "y")]).toEqual([-2, -4]);
  });

  it("a shape in a motif is measured inside the motif, and the motif itself by its own position", () => {
    const motif = "(motif dot () (circle c (r 1))) ";
    const p = page(`${DECLARED}${motif}(scene s (dot e (x 10))) (canvas v s (on-click e.c (as at) (move k (to at.x))))`);
    click(p, "e.c", 3, 0);
    expect(p.v("k")).toBe(-7);
    const q = page(`${DECLARED}${motif}(scene s (dot e (x 10) (shift [2 0]))) (canvas v s (on-click e (as at) (move k (to at.x))))`);
    click(q, "e.c", 3, 0);
    expect(q.v("k")).toBe(1);
  });

  it("the name is the point of the release, of the first motion and of the end of a drag", () => {
    const drag = "(on-drag d (as at) (move m (to at.x) (duration 0)))";
    const p = page(
      source(
        `${drag} (on-dragstart d (as at) (move k (to at.x))) (on-dragend d (as at) (move q (to at)))` +
          " (on-release c (as at) (move m (to (+ 100 at.x))))",
      ),
    );
    p.send("d", "pointerdown", 5, -5);
    p.send(null, "pointermove", 6, -5);
    pass(0.1);
    expect(p.v("k")).toBe(1);
    p.send(null, "pointerup", 8, -4);
    pass(0.1);
    expect(p.v("q")).toEqual([3, -1]);
    p.send("c", "pointerup", 9, 0);
    pass(0.1);
    expect(p.v("m")).toBe(107);
  });

  it("the name is the point at which the pointer comes onto the source or goes off it", () => {
    const p = page(source("(on-enter c (as at) (move k (to at.x))) (on-leave c (as at) (move m (to at.x)))"));
    p.send("c", "pointermove", 3, 0);
    pass(0.1);
    expect([p.v("k"), p.v("m")]).toEqual([1, 0]);
    p.send(null, "pointermove", 7, 0);
    pass(0.1);
    expect([p.v("k"), p.v("m")]).toEqual([1, 5]);
  });

  it("an on-pointermove writes the to of its movement", () => {
    const p = page(
      source(
        "(on-pointermove c (as at) (move k (to (* 2 at.x)) (duration 0)))" +
          " (on-pointermove d (move m (to 7) (duration 0)))",
      ),
    );
    p.send("c", "pointermove", 3, -1);
    expect([p.v("k"), p.v("m")]).toEqual([2, 0]);
    p.send("d", "pointermove", 9, -1);
    expect([p.v("k"), p.v("m")]).toEqual([2, 7]);
  });

  it("the point of an on-pointermove is measured as the position of its source is", () => {
    const p = page(source("(on-pointermove c (as at) (move q (to at) (duration 0)))"));
    p.send("c", "pointermove", 3, -1);
    expect(p.v("q")).toEqual([1, 1]);
  });

  it("the point of an on-pointermove without a source is in the frame of the scene", () => {
    const p = page(source("(on-pointermove (as at) (move c.pos (to [(+ at.x 1) at.y]) (duration 0)))"));
    p.send(null, "pointermove", 3, -1);
    expect([p.at("c", "x"), p.at("c", "y")]).toEqual([4, 1]);
    const q = page(source("(on-pointermove c.pos (<= c.x 2))"));
    q.send(null, "pointermove", 3, -1);
    expect([q.at("c", "x"), q.at("c", "y")]).toEqual([2, 1]);
  });

  it("the guards of an on-pointermove limit the number that it writes", () => {
    const p = page(source("(on-pointermove c (as at) (move k (to (* 10 at.x)) (duration 0)) (<= k 5))"));
    p.send("c", "pointermove", 3, -1);
    expect(p.v("k")).toBe(5);
  });

  it("the loader takes an on-pointermove whose movement reads the name", () => {
    const doc = compile(source("(on-pointermove c (as at) (move k (to at.x) (duration 0)))"));
    expect(schemaProblem(doc) ?? corruptProblem(doc)).toBe(null);
  });

  it("the name keeps its value while the movement runs", () => {
    const p = page(
      source("(on-click c (as at) (in-order (move k (to at.x) (duration 1)) (move m (to at.x) (duration 1))))"),
    );
    click(p, "c", 3, 0);
    p.send("c", "pointermove", 9, 0);
    pass(2.5);
    expect([p.v("k"), p.v("m")]).toEqual([1, 1]);
  });

  it("the name is read in an animation that it is given to, in an ease and in a path", () => {
    const animation = "(animation put ((point at)) (move q (to at) (duration 1))) ";
    const p = page(source("(on-click c (as at) (put at))", animation));
    click(p, "c", 3, -1);
    pass(1.5);
    expect(p.v("q")).toEqual([1, 1]);
    const path = page(source("(on-click c (as at) (move k (to 1) (duration 1) (path (fn (a b t) (* t at.x)))))"));
    click(path, "c", 6, 0);
    pass(1.5);
    expect(path.v("k")).toBe(4);
  });

  it("the name is in pixels from the group when the source is in a fixed-size group", () => {
    const p = page(
      `${DECLARED}(scene s (group g (fixed-size true) (shift [2 0]) (circle c (r 5))))` +
        " (canvas v (x 0) (y 0) (width 320) (height 320) s (on-click c (as at) (move q (to at))))",
    );
    // With no layout the canvas counts as 640 pixels wide, so one pixel is half a unit of the scene.
    click(p, "c", 5, 0);
    const [x, y] = p.v("q") as [number, number];
    expect(x).toBeCloseTo(6);
    expect(y).toBeCloseTo(0);
  });

  it("the loader refuses a file in which the movement of a button reads the pointer", () => {
    const doc = compile(`${source("(on-click c (as at) (move k (to at.x)))")} (button b (move m (to 1)))`);
    expect(corruptProblem(doc)).toBe(null);
    const button = doc.objects.find((o) => o.kind === "button") as Obj;
    const click = doc.objects.find((o) => o.kind === "on-click") as Obj;
    button.animation = click.animation!;
    expect(corruptProblem(doc as Doc)).toContain("the name pointer is not bound here");
  });
});
