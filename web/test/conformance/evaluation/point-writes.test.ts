// What the rule point-writes (docs/spec/evaluation.md) makes of controls, of drags and of an on-show. The
// movements are in tests/conformance/evaluation/test_point_writes.py.
import { describe, expect, it } from "vitest";
import { type MtpCanvas, runtimeOf } from "../../../src/elements.ts";
import { el, open, pass } from "../accessibility/shared.ts";
import { input, key, place, press } from "../controls/shared.ts";

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e6) / 1e6 + 0 : Array.isArray(v) ? v.map(near) : v);
const GROUP = "(scene s (circle d (x 1) (y 2)) (group g (shift [5 0]) (circle c (x -4)))) (point w c.pos) ";

function figure(source: string, element: string) {
  const o = open(source, element);
  const rt = runtimeOf(o.model)!;
  return { ...o, rt, at: (name: string, attr: string | null = null) => near(rt.value(rt.id(name), attr)) };
}

describe("rule point-writes: controls", () => {
  it("a slider shows and writes the coordinate as a view reads it", () => {
    const f = figure(`${GROUP}(slider k c.x (from 0) (to 10) (step 1))`, "mtp-slider k");
    const thumb = input("mtp-slider", "thumb");
    expect(thumb.getAttribute("aria-valuenow")).toBe("1");
    key(thumb, "ArrowRight");
    expect([f.at("w"), f.at("c", "x"), thumb.getAttribute("aria-valuenow")]).toEqual([[2, 0], -3, "2"]);
    place(input("mtp-slider", "track"), 0, 0, 100, 10);
    press(input("mtp-slider", "track"), 100, 5);
    expect([f.at("w"), f.at("c", "x")]).toEqual([[10, 0], 5]);
  });

  it("a number field shows and writes it, and its guard limits it", () => {
    const f = figure(`${GROUP}(number-field k c.x (step 1) (<= c.x 1.5))`, "mtp-number-field k");
    input("mtp-number-field", "plus").click();
    expect([f.at("w"), f.at("c", "x")]).toEqual([[1.5, 0], -3.5]);
  });

  it("an option of a select is chosen while a view reads its point", () => {
    const f = figure(`${GROUP}(select k c.pos (opt [1 0] 'here') (opt d.pos 'there'))`, "mtp-select k");
    const options = () => [...el("mtp-select").querySelectorAll('[aria-checked="true"], [aria-selected="true"], option:checked')].map((x) => x.textContent?.trim());
    expect(options()).toEqual(["here"]);
    f.rt.write(f.rt.id("c"), "x", 0);
    pass(0.05);
    expect(options()).toEqual([]);
  });
});

describe("rule point-writes: an on-show", () => {
  it("moves the stand-in from the position of a shape outside its group", () => {
    const f = figure(
      "(bool on false) (scene s (circle z) (group g (shift [5 0]) (circle c (x 0))))" +
        " (canvas v z (when on c) (on-show c (at-once (move c.pos (from z.pos) (to c.pos) (duration 1))" +
        " (move c.drawn (from 0) (to c.drawn) (duration 1)) (move c.opacity (from 0) (to c.opacity) (duration 1)))))",
      "mtp-canvas v",
    );
    const view = el("mtp-canvas") as MtpCanvas;
    f.write("on", true);
    pass(0.45);
    // From [0 0] of the scene, which is [-5 0] in g, to [0 0] in g.
    expect(near(view.drawnAs(f.rt.id("c"), "x"))).toBe(-2.5);
  });
});

/** Each way to put the circle N at [2 1] inside frames, with what a movement writes to, and where the
 * circle is in the scene: worked out by hand. */
const TURNED: [string, { shape: string; moves: string; at: [number, number] }][] = [
  ["a group turned by 90 degrees", { shape: "(group gN (rotate 90) (circle N (x 2) (y 1)))", moves: "N", at: [-1, 2] }],
  // 5 + 2 cos 30 - sin 30 and 1 + 2 sin 30 + cos 30.
  ["a group turned by 30 degrees and shifted", { shape: "(group gN (shift [5 1]) (rotate 30) (circle N (x 2) (y 1)))", moves: "N", at: [6.232051, 2.866025] }],
  // The scales give [4 0.5], which is then turned by 30 degrees.
  ["a group turned and scaled unevenly", { shape: "(group gN (rotate 30) (scale-x 2) (scale-y 0.5) (circle N (x 2) (y 1)))", moves: "N", at: [3.214102, 2.433013] }],
  // [4 1] turned by 60 and by 30 degrees is [-1 4], and the shift adds 1 to its x.
  ["a turned group in a turned group", { shape: "(group gN (shift [1 0]) (rotate 30) (group hN (rotate 60) (scale-x 2) (circle N (x 2) (y 1))))", moves: "N", at: [0, 4] }],
  ["the body of a motif that is turned", { shape: "(group gN (inside N (rotate 90)))", moves: "N.p", at: [-1, 2] }],
  ["a motif that is turned, placed by its x and y", { shape: "(group gN (placed N (rotate 90) (x 2) (y 1)))", moves: "N", at: [-1, 2] }],
  ["a circle that is turned", { shape: "(group gN (circle N (rotate 90) (x 2) (y 1)))", moves: "N", at: [-1, 2] }],
  ["a group that is only shifted", { shape: "(group gN (shift [5 1]) (circle N (x 2) (y 1)))", moves: "N", at: [7, 2] }],
];
const MOVES = [
  "(move T.x (to 1) (duration 1))",
  "(move T.y (to 4) (duration 1))",
  "(move T.pos (to [1 4]) (duration 1))",
  "(at-once (move T.x (to 1) (duration 1)) (move T.y (to 4) (duration 0.5)))",
  "(in-order (move T.x (to 1) (duration 0.5)) (move T.y (to 4) (duration 0.5)))",
  "(move T.x (from -4) (to 1) (duration 1))",
  "(jump T.x 1)",
  "(move T.shift-x (to 1) (duration 1))",
  "(move T.shift-y (to 1) (duration 1))",
  "(move T.shift (to [1 2]) (duration 1))",
  // Two paths that are other ones when they get the ends in other coordinates.
  "(move T.x (to 1) (duration 1) (path (fn (a b t) (+ (* a (- 1 t)) (* b t t)))))",
  "(move T.pos (to [1 4]) (duration 1) (path (fn (a b t) (if (< t 0.6) [3 3] b))))",
];

/** Where the center of the circle that is drawn for a shape is in the scene. */
function center(id: number): number[] {
  const around = el("mtp-canvas").querySelector(`[data-mtp-id="${id}"]`)!;
  const e = around.tagName === "circle" ? around : around.querySelector("circle")!;
  let [x, y] = [Number(e.getAttribute("cx")), Number(e.getAttribute("cy"))];
  for (let up: Element = e; up.parentElement!.tagName !== "svg"; up = up.parentElement!) {
    const [a, b, c, d, dx, dy] = (up.getAttribute("transform") ?? "matrix(1 0 0 1 0 0)").match(/-?[\d.]+(e-?\d+)?/g)!.map(Number) as [number, number, number, number, number, number];
    [x, y] = [a * x + c * y + dx, b * x + d * y + dy];
  }
  return [x, y];
}

/** For each movement, a shape that has it in its on-show or its on-hide, and one that a button moves in
 * the same way, both started at once. */
function moved(kind: "on-show" | "on-hide", frame: { shape: string; moves: string }, moves: string[]) {
  const [a, b] = kind === "on-show" ? [0, 1] : [1, 0];
  const each = (f: (m: string, k: number) => string) => moves.map(f).join(" ");
  const named = (s: string, name: string) => s.replace(/N/g, name);
  const target = (m: string, name: string) => m.replace(/T\./g, `${named(frame.moves, name)}.`);
  const f = figure(
    `(motif inside () (circle p (x 2) (y 1))) (motif placed () (circle p)) (bool on ${kind === "on-hide"})
(scene s (circle z) ${each((_, k) => `${named(frame.shape, `c${k}`)} ${named(frame.shape, `e${k}`)}`)})
(canvas v z ${each((_, k) => `ge${k} (when on gc${k})`)}
${each((m, k) => `(${kind} c${k} (at-once (move c${k}.drawn (from ${a}) (to ${b}) (duration 1)) (move c${k}.opacity (from ${a}) (to ${b}) (duration 1)) ${target(m, `c${k}`)}))`)})
(button b (at-once (wait 1) ${each((m, k) => target(m, `e${k}`))}))`,
    "mtp-canvas v",
  );
  el("mtp-canvas").insertAdjacentHTML("afterend", '<mtp-button model="m" name="b"></mtp-button>');
  f.rt.write(f.rt.id("on"), null, kind === "on-show");
  input("mtp-button", "button").click();
  return { standIn: (k: number) => center(f.rt.id(`c${k}`)), shape: (k: number) => center(f.rt.id(`e${k}`)) };
}

const close = (a: number[], b: number[]) => a.every((x, k) => Math.abs(x - b[k]!) < 1e-5);

describe("rule point-writes: the stand-ins of an on-show and an on-hide in frames that turn", () => {
  for (const [name, frame] of TURNED) {
    for (const kind of ["on-show", "on-hide"] as const) {
      it(`${kind}: ${name}, by hand`, () => {
        const [x, y] = frame.at;
        const f = moved(kind, frame, ["(move T.x (to 1) (duration 1))", "(move T.y (to 4) (duration 1))", "(move T.pos (to [1 4]) (duration 1))"]);
        pass(0.5);
        // Halfway, one coordinate in the scene is halfway to its end, and the other is where it was.
        const half = [
          [(x + 1) / 2, y],
          [x, (y + 4) / 2],
          [(x + 1) / 2, (y + 4) / 2],
        ];
        for (const [k, at] of half.entries()) for (const i of [0, 1]) expect(f.standIn(k)[i]).toBeCloseTo(at[i]!, 5);
      });

      it(`${kind}: ${name}, as a button moves the shape`, () => {
        const f = moved(kind, frame, MOVES);
        const wrong: unknown[] = [];
        for (const step of [0, 0.2, 0.3, 0.25, 0.2]) {
          if (step > 0) pass(step);
          MOVES.forEach((m, k) => {
            if (!close(f.standIn(k), f.shape(k))) wrong.push([m, f.standIn(k), f.shape(k)]);
          });
        }
        expect(wrong).toEqual([]);
      });
    }
  }

  it("the stand-in follows its shape when a writer moves it, and ends on it", () => {
    const f = figure(
      "(bool on false) (scene s (circle z) (group g (rotate 90) (circle c (x 2) (y 1))))" +
        " (canvas v z (when on g) (on-show c (at-once (move c.x (from -3) (to c.x) (duration 1))" +
        " (move c.drawn (from 0) (to 1) (duration 1)) (move c.opacity (from 0) (to 1) (duration 1)))))",
      "mtp-canvas v",
    );
    f.write("on", true);
    pass(0.45);
    // From -3 to the x of c in the scene, which is -1.
    expect(near(center(f.rt.id("c")))).toEqual([-2, 2]);
    // In the scene, c goes from [-1 2] to [-5 6].
    f.rt.write(f.rt.id("c"), "pos", [6, 5]);
    pass(0.25);
    expect(near(center(f.rt.id("c")))).toEqual([-5.5, 6]);
    pass(0.3);
    expect(near(center(f.rt.id("c")))).toEqual([-5, 6]);
    expect(f.at("c", "pos")).toEqual([6, 5]);
  });

  it("moves an end of a line and a point of a polyline", () => {
    const f = figure(
      "(bool on false) (scene s (circle z) (group g (rotate 90) (line l (from [2 1]) (to [0 0])) (polyline q (points {[2 1] [0 0]}))))" +
        " (canvas v z (when on g) (on-show g (at-once (move l.from.x (to 1) (duration 1)) (move q.points[0].x (to 1) (duration 1))" +
        " (move g.drawn (from 0) (to 1) (duration 1)) (move g.opacity (from 0) (to 1) (duration 1)))))",
      "mtp-canvas v",
    );
    const view = el("mtp-canvas") as MtpCanvas;
    f.write("on", true);
    pass(0.45);
    // Halfway, [-1 2] of the scene is at [0 2], which is [2 0] in the group.
    expect(near(view.drawnAs(f.rt.id("l"), "from"))).toEqual([2, 0]);
    expect(near(view.drawnAs(f.rt.id("q"), "points"))).toEqual([[2, 0], [0, 0]]);
  });

  it("the stand-in of a shape that has stopped existing moves in the frames that the shape had", () => {
    const f = figure(
      "(bool on true) (scene s (circle z) (group g (rotate 90) (circle|none c (x 2) (y 1)) (exists-when c on)))" +
        " (canvas v z g (on-hide c (at-once (move c.x (to 1) (duration 1))" +
        " (move c.drawn (to 0) (duration 1)) (move c.opacity (to 0) (duration 1)))))",
      "mtp-canvas v",
    );
    f.write("on", false);
    pass(0.45);
    expect(near(center(f.rt.id("c")))).toEqual([0, 2]);
  });
});
