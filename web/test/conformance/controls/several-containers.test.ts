// Conformance tests of the rules slider-ticks, select-choice and jumpers-on-several-containers
// (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { all, el, input, inputs, key, open, typeInto } from "../accessibility/shared.ts";

describe("rule slider-ticks", () => {
  it.each<[string, number]>([
    ["(slider c k (from 0) (to 10) (ticks 2.5))", 5],
    ["(slider c k (from 0) (to 10) (step 2))", 6],
    ["(slider c k (from 0) (to 10))", 0],
    ["(slider c k (from 10) (to 0) (ticks 4))", 3],
    ["(slider c k (from 0) (to 10) (ticks 0.001))", 1000],
  ])("%s has %s ticks", (slider, n) => {
    open(`(real k 0) ${slider}`, "mtp-slider c");
    expect(all("mtp-slider .mtp-ticks > *").length).toBe(n);
  });
});

describe("rule select-choice", () => {
  it.each(["radio", "menu"])("a %s writes the value of the option at once, and shows the option of the value", (kind) => {
    const { value, write } = open(`(int k 1) (select c k (kind '${kind}') (opt 1 'one') (opt 2 'two'))`, "mtp-select c");
    const chosen = () =>
      ["option-1", "option-2"].filter((n) => {
        const o = inputs("mtp-select").get(n) ?? el(`mtp-select [data-mtp-input=${n}]`);
        return (o as HTMLInputElement).checked === true || o.getAttribute("aria-selected") === "true" || o.getAttribute("aria-checked") === "true";
      });
    expect(chosen()).toEqual(["option-1"]);
    if (kind === "menu") input("mtp-select", "menu").click();
    input("mtp-select", "option-2").click();
    expect([value("k"), chosen()]).toEqual([2, ["option-2"]]);
    write("k", 3);
    expect(chosen()).toEqual([]);
  });
});

describe("rule jumpers-on-several-containers", () => {
  /** A group g of two circles, a and b, with one control over an attribute of both. */
  function figure(tag: string, control: string, attrs: [string, string]) {
    const o = open(`(scene s (group g (circle a ${attrs[0]}) (circle b ${attrs[1]}))) ${control}`, `${tag} c`);
    const rt = runtimeOf(o.model)!;
    return {
      get: (attr: string) => [rt.value(rt.id("a"), attr), rt.value(rt.id("b"), attr)],
      put: (name: string, attr: string, v: unknown) => rt.write(rt.id(name), attr, v),
    };
  }

  it("a slider has a thumb only while the values are equal, and an arrow key starts at the start", () => {
    const f = figure("mtp-slider", "(slider c g.r (from 2) (to 9) (step 1))", ["(r 4)", "(r 5)"]);
    const thumb = () => el("mtp-slider [role=slider]");
    const drawn = () => !thumb().hasAttribute("data-mtp-mixed");
    const css = [...document.querySelectorAll("style")].map((s) => s.textContent).join("");
    expect(css).toMatch(/\.mtp-thumb\[data-mtp-mixed\][^{]*\{[^}]*(opacity: 0|visibility: hidden|display: none)/);
    const mixed = drawn();
    f.put("b", "r", 4);
    expect([mixed, drawn(), thumb().getAttribute("aria-valuenow")]).toEqual([false, true, "4"]);
    f.put("b", "r", 5);
    key(thumb(), "ArrowRight");
    expect(f.get("r")).toEqual([3, 3]);
  });

  it("a number field is empty, and writes what is typed to both", () => {
    const f = figure("mtp-number-field", "(number-field c g.r)", ["(r 4)", "(r 5)"]);
    const field = input("mtp-number-field", "box") as HTMLInputElement;
    expect(field.value).toBe("");
    typeInto(field, "7");
    key(field, "Enter");
    expect(f.get("r")).toEqual([7, 7]);
    expect(Number(field.value)).toBe(7);
  });

  it("a toggle is neither checked nor empty", () => {
    const o = open("(motif m ((bool on true)) (circle_ (r (if on 2 1)))) (scene s (group g (m a) (m b (on false)))) (toggle c g.on)", "mtp-toggle c");
    const rt = runtimeOf(o.model)!;
    const box = input("mtp-toggle", "box") as HTMLInputElement;
    expect([box.indeterminate, box.checked]).toEqual([true, false]);
    box.click();
    const [a, b] = [rt.value(rt.id("a"), "on"), rt.value(rt.id("b"), "on")];
    expect([a === b, box.indeterminate, box.checked]).toEqual([true, false, a]);
  });

  it("a select shows no option as chosen, and writes the option to both", () => {
    const f = figure("mtp-select", "(select c g.r (kind 'radio') (opt 4) (opt 5))", ["(r 4)", "(r 5)"]);
    const chosen = () => all("mtp-select input").map((o) => (o as HTMLInputElement).checked);
    expect(chosen()).toEqual([false, false]);
    input("mtp-select", "option-2").click();
    expect([f.get("r"), chosen()]).toEqual([
      [5, 5],
      [false, true],
    ]);
  });
});
