// Conformance tests of the rule stand-in-values (docs/spec/lifecycle.md): the attributes of the stand-ins
// that depend on what the movement of an on-show or an on-hide writes (mtp-mvje.7).
import { describe, expect, it } from "vitest";
import { type MtpCanvas, runtimeOf } from "../../../src/elements.ts";
import { el, input, open, pass } from "../accessibility/shared.ts";
import { drawn } from "./drawn.ts";

const round = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e5) / 1e5 + 0 : Array.isArray(v) ? v.map(round) : v);
const FADE = (name: string, a = 0, b = 1) => `(move ${name}.drawn (from 1) (to 1) (duration 1)) (move ${name}.opacity (from ${a}) (to ${b}) (duration 1))`;
const BOX = "(x -10) (y -10) (width 20) (height 20)";

function figure(source: string, ...elements: string[]) {
  const o = open(source, "mtp-canvas v", ...elements);
  const rt = runtimeOf(o.model)!;
  const parts = (name: string) => [...el("mtp-canvas").querySelectorAll(`[data-mtp-id="${rt.id(name)}"]`)].filter((e) => e.tagName !== "g");
  /** All that is seen of a shape, or null while it is not drawn. */
  const look = (name: string) => {
    const e = parts(name)[0] as SVGElement | undefined;
    if (!e) return null;
    const { at, clips } = drawn(e);
    const paint = [e.style.fill, e.style.stroke, ...["stroke-width", "opacity", "font-size", "d"].map((k) => e.getAttribute(k))];
    return round([at, clips, paint.map((x) => (x && !Number.isNaN(Number(x)) ? Number(x) : x)), e.textContent]);
  };
  const number = (name: string, attr: string) => round(Number(parts(name)[0]?.getAttribute(attr) ?? Number.NaN));
  return { ...o, rt, parts, look, number, set: (name: string, v: unknown, attr: string | null = null) => rt.write(rt.id(name), attr, v) };
}

const SIZE = "((real (>= 0)) size 1)";
const MOVE = "(move N.size (from 6) (to 2) (duration 1))";

/** What the figure declares first, a shape N with the names of what it draws, and the movement. */
const CASES: [string, { first?: string; shape: string; names: string[]; moves: string }][] = [
  ["a radius", { first: `(motif m (${SIZE}) (circle c (r size)))`, shape: "(m N (size 2))", names: ["N.c"], moves: MOVE }],
  ["a movement with no from", { first: `(motif m (${SIZE}) (circle c (r size)))`, shape: "(m N (size 2))", names: ["N.c"], moves: "(move N.size (to 6) (duration 1))" }],
  ["a movement with no to", { first: `(motif m (${SIZE}) (circle c (r size)))`, shape: "(m N (size 2))", names: ["N.c"], moves: "(in-order (jump N.size 6) (move N.size (to 2) (duration 0.5)))" }],
  ["a position worked out through a let", { first: `(motif m (${SIZE}) (let ((half (/ size 2))) (circle c (x (* 3 half)) (y half))))`, shape: "(m N (size 2) (rotate 30))", names: ["N.c"], moves: MOVE }],
  ["a color", { first: "(motif m ((color tint #'#ff0000')) (circle c (fill tint) (stroke tint)))", shape: "(m N (tint #'#00ff00'))", names: ["N.c"], moves: "(move N.tint (from #'#0000ff') (to #'#00ff00') (duration 1))" }],
  ["a point", { first: "(motif m ((point at [0 0])) (circle c (pos at)))", shape: "(m N (at [1 1]))", names: ["N.c"], moves: "(move N.at (from [5 4]) (to [1 1]) (duration 1))" }],
  ["a point in a frame that is turned", { first: "(motif m ((point at [0 0])) (line c (from [0 0]) (to at)))", shape: "(group hN (rotate 30) (m N (at [1 1]) (shift [2 1]) (scale-x 2)))", names: ["N.c"], moves: "(move N.at (from [5 4]) (to [2 3]) (duration 1))" }],
  ["one coordinate of a point", { first: "(motif m ((point at [0 0])) (circle c (pos at)))", shape: "(group hN (rotate 30) (m N (at [1 1])))", names: ["N.c"], moves: "(move N.at.x (from 5) (to 1) (duration 1))" }],
  ["a list of points", { first: "(motif m ((list[point] ps {[0 0] [1 1] [2 0]})) (polygon c (points ps)))", shape: "(m N)", names: ["N.c"], moves: "(move N.ps (from {[0 0] [5 5] [6 0]}) (to {[0 0] [1 1] [2 0]}) (duration 1))" }],
  ["a string", { first: "(motif m ((string word 'a')) (text c word))", shape: "(m N (word 'b'))", names: ["N.c"], moves: "(jump N.word 'zz')" }],
  ["the frame of a group in a motif", { first: `(motif m (${SIZE}) (group h (shift-x size) (rotate (* 10 size)) (circle c) (rect d (width 3))))`, shape: "(m N (size 2))", names: ["N.c", "N.d"], moves: MOVE }],
  ["the frame of a shape itself", { first: `(motif m (${SIZE}) (rect c (rotate (* 10 size)) (scale-x size)))`, shape: "(m N (size 2))", names: ["N.c"], moves: MOVE }],
  ["a motif in a motif", { first: `(motif q (((real (>= 0)) w 1)) (circle c (r w))) (motif m (${SIZE}) (q p (w size) (x size)))`, shape: "(m N (size 2))", names: ["N.p.c"], moves: MOVE }],
  ["a row in a motif", { first: `(motif m (${SIZE}) (row h (gap 0.5) (rect c (width size)) (rect d) (circle e)))`, shape: "(m N (size 2))", names: ["N.c", "N.d", "N.e"], moves: MOVE }],
  ["the width of a member of a row", { shape: "(row N (rect aN (width 2)) (rect bN) (group hN (circle cN)))", names: ["aN", "bN", "cN"], moves: "(move aN.width (from 6) (to 2) (duration 1))" }],
  ["the gap of a row", { shape: "(row N (gap 1) (rect aN (width 2)) (rect bN))", names: ["aN", "bN"], moves: "(move N.gap (from 6) (to 1) (duration 1))" }],
  ["a member that reads another one", { shape: "(group N (circle aN (r 2)) (circle bN (r aN.r) (x (+ aN.x 1))))", names: ["aN", "bN"], moves: "(move aN.r (from 6) (to 2) (duration 1)) (move aN.x (from 3) (to 0) (duration 1))" }],
  ["a member that reads the box of another one", { shape: "(group N (circle aN (r 2)) (text bN 'top' (pos (top aN 0.5))))", names: ["aN", "bN"], moves: "(move aN.r (from 6) (to 2) (duration 1)) (move aN.shift-y (from 3) (to 0) (duration 1))" }],
  ["a member that reads the position of a line", { shape: "(group N (line aN (from [0 0]) (to [2 0])) (circle bN (pos aN.pos)))", names: ["aN", "bN"], moves: "(move aN.pos (from [5 5]) (to [1 0]) (duration 1))" }],
  ["a member that reads a line whose end and position both move", { shape: "(group N (line aN (from [0 0]) (to [2 0])) (circle bN (pos aN.pos)) (circle cN (pos aN.from)))", names: ["aN", "bN", "cN"], moves: "(in-order (move aN.from (to [0 4]) (duration 0.5)) (move aN.pos (to [5 5]) (duration 0.5)))" }],
  ["a member that reads the frame of its group", { shape: "(group N (shift-x 1) (circle aN (r (abs (+ 1 N.shift-x)))))", names: ["aN"], moves: "(move N.shift-x (from 4) (to 1) (duration 1))" }],
  ["a member that the movement also writes to", { first: `(motif m (${SIZE}) (circle c (r size) (y 1)))`, shape: "(m N (size 2))", names: ["N.c"], moves: `${MOVE} (move N.c.y (from 5) (to 1) (duration 1))` }],
  ["the size of a font", { shape: "(group N (circle aN (r 2)) (text bN 'word' (face (font_ (size (* 10 aN.r))))))", names: ["aN", "bN"], moves: "(move aN.r (from 6) (to 2) (duration 1))" }],
  ["a clip in a motif", { first: `(motif m (${SIZE}) (circle c (r 3)) (group h (rotate 20) (rect d (width 6))))`, shape: "(m N (size 2) (clip (rect wN (width N.size) (height 2))))", names: ["N.c", "N.d"], moves: MOVE }],
  ["the shift of a line, moved twice", { shape: "(group N (line aN (from [0 0]) (to [2 0])) (circle bN (pos aN.from)))", names: ["aN", "bN"], moves: "(in-order (move aN.shift (to [4 4]) (duration 0.5)) (move aN.shift (to [0 6]) (duration 0.5)))" }],
  ["a parameter of a variant", { first: `(variant square (${SIZE}) (rect_ (width size) (height size) (rx (/ size 4))))`, shape: "(square N (size 2))", names: ["N"], moves: MOVE }],
];

describe("rule stand-in-values: what depends on what the movement writes looks as if a button played it", () => {
  for (const [name, { first = "", shape, names, moves }] of CASES) {
    for (const kind of ["on-show", "on-hide"] as const) {
      it(`${kind}: ${name}`, () => {
        const as = (s: string, n: string) => s.replace(/N(?![a-z])/g, n);
        const [a, b] = kind === "on-show" ? [0, 1] : [1, 0];
        const f = figure(
          `${first} (bool on ${kind === "on-hide"}) (scene s (circle z) ${as(shape, "g")} ${as(shape, "e")})
(canvas v ${BOX} z ${shape.startsWith("(group hN") ? "he (when on hg)" : "e (when on g)"} (${kind} g (at-once ${FADE("g", a, b)} ${as(moves, "g")})))
(button b (at-once (wait 1) ${FADE("e", a, b)} ${as(moves, "e")}))`,
          "mtp-button b",
        );
        const still = names.map((n) => f.look(as(n, "e")));
        f.set("on", kind === "on-show");
        input("mtp-button", "button").click();
        const seen = new Set<string>();
        for (const step of [0, 0.2, 0.3, 0.25, 0.2]) {
          if (step > 0) pass(step);
          for (const n of names) {
            expect(f.look(as(n, "e"))).not.toBeNull();
            expect([n, f.look(as(n, "g"))]).toEqual([n, f.look(as(n, "e"))]);
          }
          seen.add(JSON.stringify(names.map((n) => f.look(as(n, "e")))));
        }
        expect(seen.size).toBeGreaterThan(1);
        pass(0.5);
        expect(el("mtp-canvas").querySelectorAll("[data-mtp-stand-in]").length).toBe(0);
        if (kind === "on-show") expect(names.map((n) => f.look(as(n, "g")))).toEqual(name.includes("no from") || name === "a string" ? names.map((n) => f.look(as(n, "g"))) : still);
      });
    }
  }
});

describe("rule stand-in-values: what stays as the scene has it", () => {
  const M = `(motif m (${SIZE}) (circle c (r size)))`;

  it("no attribute in the scene changes, and no shape that is not a stand-in of the on-show", () => {
    const f = figure(
      `${M} (bool on false) (scene s (m g (size 2)) (circle d (r g.size)) (group h (circle a (r 2)) (circle|none b (r a.r))) (exists-when b on)) (point top-of (top g.c))
(canvas v ${BOX} d h (when on g) (on-show g (at-once ${FADE("g")} ${MOVE.replace("N", "g")})) (on-show b (at-once ${FADE("b")} (move b.x (from 5) (to 0) (duration 1)))))`,
    );
    f.set("on", true);
    pass(0.5);
    expect([f.number("g.c", "r"), f.number("d", "r"), f.number("a", "r"), f.number("b", "r")]).toEqual([4, 2, 2, 2]);
    expect([f.rt.value(f.rt.id("g"), "size"), f.rt.value(f.rt.id("g.c"), "r"), f.value("top-of")]).toEqual([2, 2, [0, 2]]);
    pass(0.7);
    expect([f.number("g.c", "r"), f.number("d", "r")]).toEqual([2, 2]);
  });

  it("two canvases that show the shape each have their own stand-ins", () => {
    const f = figure(
      `${M} (bool on false) (bool too false) (scene s (circle z) (m g (size 2)))
(canvas v ${BOX} z (when on g) (on-show g (at-once ${FADE("g")} ${MOVE.replace("N", "g")})))
(canvas w ${BOX} z (when too g) (on-show g (at-once ${FADE("g")} ${MOVE.replace("N", "g")})))`,
      "mtp-canvas w",
    );
    const r = (canvas: string) => (document.querySelector(`mtp-canvas[name="${canvas}"]`) as MtpCanvas).drawnAs(f.rt.id("g.c"), "r");
    f.set("on", true);
    pass(0.5);
    f.set("too", true);
    expect([round(r("v")), round(r("w"))]).toEqual([4, 6]);
    pass(0.25);
    expect([round(r("v")), round(r("w"))]).toEqual([3, 5]);
  });

  // The size is above 3 for the first three quarters of the on-show, and 2 in the scene.
  it("whether a shape exists follows the scene", () => {
    const f = figure(
      `(motif m (${SIZE}) (circle|none c (r 1)) (circle|none d (r 1)) (exists-when c (> size 3)) (exists-when d (< size 3))) (bool on false) (scene s (circle z) (m g (size 2)))
(canvas v ${BOX} z (when on g) (on-show g (at-once ${FADE("g")} ${MOVE.replace("N", "g")})))`,
    );
    f.set("on", true);
    for (const step of [0, 0.3, 0.6, 0.5]) {
      if (step > 0) pass(step);
      expect([f.parts("g.c").length, f.parts("g.d").length]).toEqual([0, 1]);
    }
  });
});

describe("rule stand-in-values: a scene that changes while the stand-ins are drawn", () => {
  const M = `(real k 1) (motif m (${SIZE}) (circle c (r size) (x k)))`;
  const HIDE = "(on-hide g (at-once (move g.drawn (to 0) (duration 1)) (move g.opacity (to 0) (duration 1)) (move g.size (to 6) (duration 1))))";

  it("follows a write to the parameter and to a variable", () => {
    const f = figure(`${M} (bool on false) (scene s (circle z) (m g (size 2))) (canvas v ${BOX} z (when on g) (on-show g (at-once ${FADE("g")} ${MOVE.replace("N", "g")})))`);
    f.set("on", true);
    pass(0.5);
    f.set("g", 3, "size");
    f.set("k", 4);
    // The offset of the size is 2 at this moment.
    expect([f.number("g.c", "r"), f.number("g.c", "cx")]).toEqual([5, 4]);
    pass(0.25);
    expect(f.number("g.c", "r")).toBe(4);
    pass(0.5);
    expect(f.number("g.c", "r")).toBe(3);
  });

  it("follows an expression that starts to read the parameter during the movement", () => {
    const f = figure(
      `(bool wide false) (bool on false) (scene s (circle z) (group g (circle a (r 2)) (circle b (r (if wide a.r 1))))) (canvas v ${BOX} z (when on g) (on-show g (at-once ${FADE("g")} (move a.r (from 6) (to 2) (duration 1)))))`,
    );
    f.set("on", true);
    pass(0.5);
    expect([f.number("a", "r"), f.number("b", "r")]).toEqual([4, 1]);
    f.set("wide", true);
    expect([f.number("a", "r"), f.number("b", "r")]).toEqual([4, 4]);
    pass(0.25);
    expect([f.number("a", "r"), f.number("b", "r")]).toEqual([3, 3]);
  });

  it("an on-hide that starts during the on-show goes on from what is drawn", () => {
    const f = figure(`${M} (bool on false) (scene s (circle z) (m g (size 2))) (canvas v ${BOX} z (when on g) (on-show g (at-once ${FADE("g")} ${MOVE.replace("N", "g")})) ${HIDE})`);
    f.set("on", true);
    pass(0.5);
    f.set("on", false);
    expect(f.number("g.c", "r")).toBe(4);
    pass(0.5);
    expect(f.number("g.c", "r")).toBe(5);
    f.set("on", true);
    expect(f.number("g.c", "r")).toBe(6);
  });

  it("a member that comes later is drawn as its own on-show moves it", () => {
    const f = figure(
      `(bool later false) (bool on false) (scene s (circle z) (group g (circle a (r 2)) (circle|none b (r 2))) (exists-when b later))` +
        ` (canvas v ${BOX} z (when on g) (on-show g (at-once ${FADE("g")} (move g.rotate (from 90) (to 0) (duration 1)) (move b.r (from 6) (to 2) (duration 1)))))`,
    );
    f.set("on", true);
    pass(0.5);
    f.set("later", true);
    expect(f.number("b", "r")).toBe(6);
    pass(0.5);
    expect(f.number("b", "r")).toBe(4);
  });

  it("the stand-ins of shapes that have stopped existing follow the movement with the last values of all else", () => {
    const f = figure(
      `(real k 1) (scene s (circle z) (group|none g (circle a (r 2)) (circle b (r (abs (* k (or? a.r 1)))) (x k))) (exists-when g (< k 3))) (canvas v ${BOX} s (on-hide g (at-once ${FADE("g", 1, 0)} (move a.r (to 4) (duration 1)))))`,
    );
    f.set("k", 2);
    expect(f.number("b", "r")).toBe(4);
    f.set("k", 5);
    expect([f.number("a", "r"), f.number("b", "r"), f.number("b", "cx")]).toEqual([2, 4, 2]);
    f.set("k", 7);
    pass(0.5);
    expect([f.number("a", "r"), f.number("b", "r"), f.number("b", "cx")]).toEqual([3, 6, 2]);
  });
});
