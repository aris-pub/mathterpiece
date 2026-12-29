// Conformance tests of the rule target-containers (docs/spec/concurrency.md): the x, the y and the
// pos of a polyline, a polygon or a bezier each stand for the list that holds its points or its
// controls, so a writer of its x and a writer of its y meet. The ends of a line and the corners of
// a triangle are attributes, so a writer of the x and a writer of the y of those do not meet.
import { runtimeOf } from "../../../src/elements.ts";
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { page, pass } from "../controls/shared.ts";

function buttons(source: string, ...names: string[]) {
  const html = names.map((n) => `<mtp-button model="m" name="${n}"></mtp-button>`).join("");
  const model = page(html, compile(source));
  const click = (name: string) => document.querySelector<HTMLElement>(`mtp-button[name="${name}"] [data-mtp-input="button"]`)!.click();
  const rt = runtimeOf(model)!;
  const value = (attr: string) => rt.value(rt.id("sh"), attr) as number;
  return { click, value };
}

const moves = (first: string, second: string) =>
  ` (button a (move sh.${first} (to 100) (duration 100))) (button b (move sh.${second} (to 4) (duration 1)))`;

const WITH_LISTS = [
  "(polyline sh (points {[0 0] [2 2]}))",
  "(polygon sh (points {[0 0] [2 0] [2 2]}))",
  "(bezier sh (from [0 0]) (to [2 0]) (controls {[1 1]}))",
];

const WITHOUT_LISTS = ["(line sh (from [0 0]) (to [2 0]))", "(triangle sh (a [0 0]) (b [3 0]) (c [3 3]))"];

describe("rule target-containers: the x and the y of a shape whose points are items of a list", () => {
  it.each(WITH_LISTS)("a writer of the y of %s, started later, stops a writer of its x", (shape) => {
    const { click, value } = buttons(`(scene s ${shape})${moves("x", "y")}`, "a", "b");
    click("a");
    pass(1);
    const x = value("x");
    expect(x).toBeGreaterThan(1);
    click("b");
    pass(2);
    expect(value("x")).toBeCloseTo(x, 6);
    expect(value("y")).toBeCloseTo(4, 6);
  });

  it.each(WITH_LISTS)("a writer of the x of %s, started later, stops a writer of its y", (shape) => {
    const { click, value } = buttons(`(scene s ${shape})${moves("y", "x")}`, "a", "b");
    click("a");
    pass(1);
    const y = value("y");
    expect(y).toBeGreaterThan(1);
    click("b");
    pass(2);
    expect(value("y")).toBeCloseTo(y, 6);
    expect(value("x")).toBeCloseTo(4, 6);
  });
});

describe("rule target-containers: the x and the y of a line or a triangle", () => {
  it.each(WITHOUT_LISTS)("a writer of the x and a writer of the y of %s do not meet", (shape) => {
    const { click, value } = buttons(`(scene s ${shape})${moves("x", "y")}`, "a", "b");
    click("a");
    pass(1);
    const x = value("x");
    click("b");
    pass(2);
    expect(value("x")).toBeGreaterThan(x + 1);
    expect(value("y")).toBeCloseTo(4, 6);
  });
});

describe("rule target-containers: an end or a corner and the x or the pos of its shape", () => {
  it.each([
    ["(line sh (from [0 0]) (to [2 0]))", "from", "x"],
    ["(line sh (from [0 0]) (to [2 0]))", "to", "y"],
    ["(triangle sh (a [0 0]) (b [3 0]) (c [3 3]))", "c", "pos"],
  ])("a writer of the whole of an end of %s (%s) stops a writer of its %s", (shape, end, attr) => {
    const { click, value } = buttons(
      `(scene s ${shape}) (button a (move sh.${attr} (to ${attr === "pos" ? "[90 90]" : 90}) (duration 90))) (button b (move sh.${end} (to [6 6]) (duration 1)))`,
      "a",
      "b",
    );
    click("a");
    pass(1);
    click("b");
    pass(1.1);
    expect(value(end)).toEqual([6, 6]);
    // The writer of the x still writes nothing: it met the other on the end that it also moves.
    const at = value("pos");
    pass(5);
    expect([value(end), value("pos")]).toEqual([[6, 6], at]);
  });

  it("two attributes that are no points do not meet", () => {
    const { click, value } = buttons(
      "(scene s (line sh (from [0 0]) (to [2 0]))) (button a (move sh.stroke-width (to 9) (duration 2))) (button b (move sh.opacity (to 0) (duration 2)))",
      "a",
      "b",
    );
    click("a");
    pass(1);
    click("b");
    pass(3);
    expect([value("stroke-width"), value("opacity")]).toEqual([9, 0]);
  });
});
