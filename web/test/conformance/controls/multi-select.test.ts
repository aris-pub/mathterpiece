// Conformance tests of the rule multi-select (docs/spec/controls.md).
import { runtimeOf } from "../../../src/elements.ts";
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { control, input, mtpc, page, str, valueOf, variable } from "./shared.ts";

const OPTIONS = ["circle", "ellipse", "parabola", "hyperbola"].map((v) => ({ value: str(v) }));

function multi(list: string[]) {
  const obj = control("multi-select", "shown", { target: [0, null], options: OPTIONS, attrs: { label: str("curves"), kind: str("buttons") } });
  return page(`<mtp-multi-select model="m" name="shown"></mtp-multi-select>`, mtpc(variable("curves", { list: "string" }, list), obj));
}

const option = (i: number) => input("mtp-multi-select", `option-${i}`);
const pressed = () => [1, 2, 3, 4].map((i) => option(i).getAttribute("aria-pressed") === "true");

describe("rule multi-select: choosing an option adds it to the list, and choosing it again removes it", () => {
  it("adds an option and removes it again", () => {
    const model = multi(["circle"]);
    option(3).click();
    expect(valueOf(model, "curves")).toEqual(["circle", "parabola"]);
    option(1).click();
    expect(valueOf(model, "curves")).toEqual(["parabola"]);
  });

  it("keeps the options' order in the source, whatever order the reader chooses in", () => {
    const model = multi([]);
    option(4).click();
    option(2).click();
    option(1).click();
    expect(valueOf(model, "curves")).toEqual(["circle", "ellipse", "hyperbola"]);
  });

  it("may hold any number of options, none included", () => {
    const model = multi(["ellipse"]);
    option(2).click();
    expect(valueOf(model, "curves")).toEqual([]);
    for (const i of [1, 2, 3, 4]) option(i).click();
    expect(valueOf(model, "curves")).toEqual(["circle", "ellipse", "parabola", "hyperbola"]);
  });

  it("shows a value in the list that is no option as nothing chosen, never as an error", () => {
    multi(["line", "parabola"]);
    expect(pressed()).toEqual([false, false, true, false]);
    expect(document.querySelector("mtp-multi-select .mtp-error")).toBe(null);
  });
});

describe("rule multi-select: a source that the compiler compiles", () => {
  const compiled = (source: string) => page(`<mtp-multi-select model="m" name="shown"></mtp-multi-select>`, compile(source));

  it("adds an option and removes it again, in the order of the source", () => {
    const model = compiled(
      "(list[string] curves {'line' 'parabola'}) (multi-select shown curves (kind 'buttons') (opt 'circle') (opt 'ellipse' 'oval') (opt 'parabola'))",
    );
    expect([1, 2, 3].map((i) => option(i).textContent)).toEqual(["circle", "oval", "parabola"]);
    option(2).click();
    expect(valueOf(model, "curves")).toEqual(["ellipse", "parabola", "line"]);
    option(3).click();
    expect(valueOf(model, "curves")).toEqual(["ellipse", "line"]);
  });

  it("writes to a list of reals the int and the ratio of an option as reals", () => {
    const model = compiled("(list[real] curves {}) (multi-select shown curves (kind 'checkbox') (opt 1) (opt 1/2))");
    option(2).click();
    option(1).click();
    expect(valueOf(model, "curves")).toEqual([1, 0.5]);
    option(2).click();
    expect(valueOf(model, "curves")).toEqual([1]);
  });

  it("is a menu with no kind", () => {
    const model = compiled("(list[int] curves {}) (multi-select shown curves (foreach i 3 (opt i)))");
    input("mtp-multi-select", "menu").click();
    option(3).click();
    option(1).click();
    expect(valueOf(model, "curves")).toEqual([0, 2]);
  });
});

describe("rule multi-select: a multi-select whose target stands for several containers", () => {
  function spread(lists: [string, string]) {
    const lines = `(polyline a (points {${lists[0]}})) (polyline b (points {${lists[1]}}))`;
    const source = `(scene sc (group g ${lines})) (multi-select shown g.points (kind 'buttons') (opt [0 0]) (opt [1 1]) (opt [2 2]))`;
    const model = page(`<mtp-multi-select model="m" name="shown"></mtp-multi-select>`, compile(source));
    const rt = runtimeOf(model)!;
    return { rt, lists: () => ["a", "b"].map((n) => rt.value(rt.id(n), "points")) };
  }
  const chosen = () => [1, 2, 3].map((i) => option(i).getAttribute("aria-pressed") === "true");

  it("shows no option chosen while they hold different lists", () => {
    spread(["[0 0]", "[0 0] [1 1]"]);
    expect(document.querySelector("mtp-multi-select .mtp-error")).toBeNull();
    expect(chosen()).toEqual([false, false, false]);
  });

  it("adds the chosen option to each list that does not hold it, and each keeps what it held", () => {
    const { lists } = spread(["[0 0]", "[0 0] [1 1]"]);
    option(2).click();
    expect(lists()).toEqual([
      [
        [0, 0],
        [1, 1],
      ],
      [
        [0, 0],
        [1, 1],
      ],
    ]);
    expect(chosen()).toEqual([true, true, false]);
  });

  it("adds the option in the options' order, before the values that are no option", () => {
    const { lists } = spread(["[5 5] [2 2]", "[0 0]"]);
    option(2).click();
    expect(lists()).toEqual([
      [
        [1, 1],
        [2, 2],
        [5, 5],
      ],
      [
        [0, 0],
        [1, 1],
      ],
    ]);
    expect(chosen()).toEqual([false, false, false]);
  });

  it("shows their list while they all hold the same one", () => {
    const { rt } = spread(["[0 0] [2 2]", "[0 0] [2 2]"]);
    expect(chosen()).toEqual([true, false, true]);
    rt.write(rt.id("a"), "points", [[1, 1]]);
    expect(chosen()).toEqual([false, false, false]);
  });
});
