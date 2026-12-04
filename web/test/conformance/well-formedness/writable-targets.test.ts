// Conformance tests of the rule writable-targets (docs/spec/well-formedness.md): a write to one
// item of a list or of a point puts a new list or point, with only that item changed, into the
// variable or the attribute that holds it.
import { describe, expect, it, vi } from "vitest";
import type { Doc } from "../../../src/doc.ts";
import { type MtpCanvas, frames, markSeen } from "../../../src/elements.ts";
import { compile } from "../compile.ts";
import { control, guard, input, mtpc, none, num, page, pass, place, press, str, valueOf } from "../controls/shared.ts";

// The page times its frames from performance.now() when it wakes: here that is the clock of
// these tests, so every frame is exactly one step long.
vi.spyOn(performance, "now").mockImplementation(() => frames.now());

function slider(source: string) {
  const model = page(`<mtp-slider model="m" name="w"></mtp-slider>`, compile(source));
  const track = input("mtp-slider", "track");
  place(track, 0, 0, 116, 24);
  return { model, track, thumb: input("mtp-slider", "thumb") };
}

function buttons(source: string, ...names: string[]) {
  const html = names.map((n) => `<mtp-button model="m" name="${n}"></mtp-button>`).join("");
  const model = page(html, compile(source));
  const click = (name: string) => document.querySelector<HTMLElement>(`mtp-button[name="${name}"] [data-mtp-input="button"]`)!.click();
  return { model, click };
}

function attr(model: ReturnType<typeof page>, name: string, a: string): unknown {
  const rt = model.runtime!;
  return rt.value(rt.id(name), a);
}

describe("rule writable-targets: a write to one item of a list", () => {
  it("a slider writes one item of a list, and shows the value of that item", () => {
    const { model, track, thumb } = slider("((list[real] (length 2)) l {1 2}) (slider w l[0] (from 0) (to 5))");
    expect(thumb.getAttribute("aria-valuenow")).toBe("1");
    press(track, 83);
    expect(valueOf(model, "l")).toEqual([3.75, 2]);
    expect(thumb.getAttribute("aria-valuenow")).toBe("3.75");
  });

  it("a movement moves one item of a list, and leaves the others", () => {
    const { model, click } = buttons("(list[real] v {1 2 3}) (button b (move v[1] (to 7) (duration 1)))", "b");
    click("b");
    pass(0.5);
    const [a, b, c] = valueOf(model, "v") as number[];
    expect([a, c]).toEqual([1, 3]);
    expect(b).toBeGreaterThan(2);
    expect(b).toBeLessThan(7);
    pass(0.6);
    expect(valueOf(model, "v")).toEqual([1, 7, 3]);
  });

  it("an index below 0 counts back from the end", () => {
    const { model, click } = buttons("(list[real] v {1 2 3}) (button b (move v[-1] (to 7) (duration 0)))", "b");
    click("b");
    pass(0.1);
    expect(valueOf(model, "v")).toEqual([1, 2, 7]);
  });

  it("an item of a list of points", () => {
    const { model, click } = buttons(
      "((list[point] (length 2)) ps {[0 0] [1 1]}) (button b (move ps[1] (to [2 3]) (duration 0)))",
      "b",
    );
    click("b");
    pass(0.1);
    expect(valueOf(model, "ps")).toEqual([
      [0, 0],
      [2, 3],
    ]);
  });

  it("the new list is brought into the conditions of the type of the list", () => {
    const { model, track } = slider("((list[(real (>= 0) (<= 3))] (length 2)) l {1 2}) (slider w l[1] (from 0) (to 5))");
    press(track, 83);
    expect(valueOf(model, "l")).toEqual([1, 3]);
  });
});

describe("rule writable-targets: a write to the x or the y of a point", () => {
  it("a slider writes the x of an end of a line, and leaves its y", () => {
    const { model, track } = slider("(scene s (line ln (from [0 0.5]) (to [1 1]))) (slider w ln.from.x (from 0) (to 1))");
    press(track, 83);
    expect(attr(model, "ln", "from")).toEqual([0.75, 0.5]);
    expect(attr(model, "ln", "to")).toEqual([1, 1]);
  });

  it("a movement moves the y of an end of a line", () => {
    const { model, click } = buttons("(scene s (line ln (from [0 0]) (to [1 1]))) (button b (move ln.from.y (to 2) (duration 1)))", "b");
    click("b");
    pass(1.1);
    expect(attr(model, "ln", "from")).toEqual([0, 2]);
  });

  it("a slider writes the x of one point of a list of points", () => {
    const { model, track } = slider("((list[point] (length 2)) ps {[0 0] [1 1]}) (slider w ps[1][0] (from 0) (to 1))");
    press(track, 83);
    expect(valueOf(model, "ps")).toEqual([
      [0, 0],
      [0.75, 1],
    ]);
  });

  it("a slider writes the x of a point variable", () => {
    const { model, track } = slider("(point p [0 0.5]) (slider w p.x (from 0) (to 1))");
    press(track, 83);
    expect(valueOf(model, "p")).toEqual([0.75, 0.5]);
  });
});

describe("rule writable-targets: a guard of a writer of one item", () => {
  it("clamps the item that the writer writes", () => {
    const list = { refine: { list: "real" }, constraints: [["length", 2]] };
    const doc = mtpc(
      { kind: "variable", type: list, access: "scene", name: "l", token: false, value: { type: list, free: [1, 2] } },
      control("slider", "w", {
        target: [0, null, 0],
        attrs: { label: str("w"), from: num(0), to: num(5), step: none(), ticks: none() },
        conditions: [guard([0, null, 0] as unknown as [number, null], "<=", 3)],
      }),
    ) as Doc;
    const model = page(`<mtp-slider model="m" name="w"></mtp-slider>`, doc);
    const track = input("mtp-slider", "track");
    place(track, 0, 0, 116, 24);
    press(track, 83);
    expect(valueOf(model, "l")).toEqual([3, 2]);
  });
});

// Rules target-containers and write-decision (docs/spec/concurrency.md).
describe("rule writable-targets: two writers of two items", () => {
  it("two writers of two items of one list both write the list, so the later one cancels the earlier", () => {
    const { model, click } = buttons(
      "(list[real] v {0 0}) (button a (move v[0] (to 100) (duration 100))) (button b (move v[1] (to 4) (duration 1)))",
      "a",
      "b",
    );
    click("a");
    pass(1);
    const [x] = valueOf(model, "v") as number[];
    expect(x).toBeGreaterThan(0);
    expect(x).toBeLessThan(100);
    click("b");
    pass(2);
    expect(valueOf(model, "v")).toEqual([x, 4]);
  });

  it("a writer of the y of one item of a list of points cancels a writer of the x of another item", () => {
    const { model, click } = buttons(
      "(list[point] ps {[0 0] [1 1]})" +
        " (button a (move ps[0].x (to 100) (duration 100))) (button b (move ps[1].y (to 4) (duration 1)))",
      "a",
      "b",
    );
    click("a");
    pass(1);
    const x = (valueOf(model, "ps") as number[][])[0]![0];
    expect(x).toBeGreaterThan(0);
    expect(x).toBeLessThan(100);
    click("b");
    pass(2);
    expect(valueOf(model, "ps")).toEqual([
      [x, 0],
      [1, 4],
    ]);
  });

  it("a writer of the y of an item of the points of a polyline cancels a writer of its x", () => {
    const { model, click } = buttons(
      "(scene s (polyline pl (points {[0 0] [2 2]})))" +
        " (button a (move pl.x (to 100) (duration 100))) (button b (move pl.points[1].y (to 4) (duration 1)))",
      "a",
      "b",
    );
    click("a");
    pass(1);
    const [first, second] = attr(model, "pl", "points") as number[][];
    const [x0, x1] = [first![0], second![0]];
    expect(x0).toBeGreaterThan(0);
    click("b");
    pass(2);
    expect(attr(model, "pl", "points")).toEqual([
      [x0, 0],
      [x1, 4],
    ]);
  });

  it("a writer of the x and a writer of the y of one point do not meet", () => {
    const { model, click } = buttons(
      "(scene s (line ln (from [0 0]) (to [1 1])))" +
        " (button a (move ln.from.x (to 100) (duration 100))) (button b (move ln.from.y (to 4) (duration 1)))",
      "a",
      "b",
    );
    click("a");
    pass(1);
    const [x] = attr(model, "ln", "from") as number[];
    click("b");
    pass(2);
    const [after, y] = attr(model, "ln", "from") as number[];
    expect(after).toBeGreaterThan(x!);
    expect(y).toBe(4);
  });
});

describe("rule writable-targets: an on-show that moves the x of an end of a line", () => {
  it("moves the x of that end of the stand-in, and the scene does not change", () => {
    const source =
      "(bool on false) (scene s (line|none ln (from [0 0]) (to [1 1])) (exists-when ln on))" +
      " (canvas v s (on-show ln (at-once (move ln.drawn (to 1) (duration 0)) (move ln.opacity (to 1) (duration 0))" +
      " (move ln.from.x (from 2) (duration 1)))))";
    const model = page(`<mtp-canvas model="m" name="v"></mtp-canvas>`, compile(source));
    const rt = model.runtime!;
    const canvas = document.querySelector("mtp-canvas") as MtpCanvas;
    markSeen(canvas);
    pass(0.05);
    rt.write(rt.id("on"), null, true);
    pass(0.5);
    const [x, y] = canvas.drawnAs(rt.id("ln"), "from") as number[];
    expect(x).toBeGreaterThan(0.5);
    expect(x).toBeLessThan(1.5);
    expect(y).toBe(0);
    expect(rt.value(rt.id("ln"), "from")).toEqual([0, 0]);
    pass(0.6);
    expect(canvas.drawnAs(rt.id("ln"), "from")).toEqual([0, 0]);
  });
});
