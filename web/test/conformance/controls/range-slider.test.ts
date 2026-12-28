// Conformance tests of the rule range-slider (docs/spec/controls.md).
import { runtimeOf } from "../../../src/elements.ts";
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { REAL_0_1, control, input, key, maybe, mtpc, none, num, page, place, pointer, str, valueOf, variable } from "./shared.ts";

function range(step: number | null = null) {
  const obj = control("range-slider", "r", {
    low: [0, null],
    high: [1, null],
    attrs: { label: str("band"), from: num(0), to: num(1), step: step === null ? none() : maybe(step), ticks: none() },
  });
  const model = page(`<mtp-range-slider model="m" name="r"></mtp-range-slider>`, mtpc(variable("lo", REAL_0_1, 0.2), variable("hi", REAL_0_1, 0.6), obj));
  // The thumbs' centers run from 8px to 108px: u = (x - 8) / 100.
  place(document.querySelector("mtp-range-slider .mtp-track")!, 0, 0, 116, 24);
  return { model, low: input("mtp-range-slider", "low"), high: input("mtp-range-slider", "high") };
}

const win = window as unknown as Element;

describe("rule range-slider: two thumbs on one track write LOW and HIGH, LOW never above HIGH", () => {
  it("each thumb shows and writes its own target", () => {
    const { model, low, high } = range();
    expect(low.getAttribute("aria-valuenow")).toBe("0.2");
    expect(high.getAttribute("aria-valuenow")).toBe("0.6");
    expect([low.getAttribute("role"), high.getAttribute("role")]).toEqual(["slider", "slider"]);
    pointer(low, "pointerdown", 28);
    pointer(win, "pointermove", 38);
    pointer(win, "pointerup", 38);
    expect(valueOf(model, "lo")).toBeCloseTo(0.3);
    pointer(high, "pointerdown", 68);
    pointer(win, "pointermove", 98);
    pointer(win, "pointerup", 98);
    expect(valueOf(model, "hi")).toBeCloseTo(0.9);
    expect(valueOf(model, "lo")).toBeCloseTo(0.3);
  });

  it("a thumb dragged into the other stops there", () => {
    const { model, low, high } = range();
    pointer(low, "pointerdown", 28);
    pointer(win, "pointermove", 98);
    expect(valueOf(model, "lo")).toBe(0.6);
    pointer(win, "pointerup", 98);
    pointer(high, "pointerdown", 68);
    pointer(win, "pointermove", 0);
    pointer(win, "pointerup", 0);
    expect(valueOf(model, "hi")).toBe(0.6);
  });

  it("an arrow key moves a thumb one step, and not past the other", () => {
    const { model, low, high } = range(0.2);
    key(low, "ArrowRight");
    expect(valueOf(model, "lo")).toBeCloseTo(0.4);
    key(low, "ArrowRight");
    expect(valueOf(model, "lo")).toBeCloseTo(0.6);
    key(low, "ArrowRight");
    expect(valueOf(model, "lo")).toBeCloseTo(0.6);
    key(high, "ArrowLeft");
    expect(valueOf(model, "hi")).toBeCloseTo(0.6);
  });
});

describe("rule range-slider: a source that the compiler compiles", () => {
  function compiled(source: string) {
    const model = page(`<mtp-range-slider model="m" name="r"></mtp-range-slider>`, compile(source));
    place(document.querySelector("mtp-range-slider .mtp-track")!, 0, 0, 116, 24);
    return { model, low: input("mtp-range-slider", "low"), high: input("mtp-range-slider", "high") };
  }

  it("writes LOW and HIGH, LOW never above HIGH", () => {
    const { model, low, high } = compiled("(real lo 0.2) (real hi 0.8) (range-slider r lo hi (from 0) (to 1))");
    pointer(low, "pointerdown", 28);
    pointer(win, "pointermove", 48);
    pointer(win, "pointerup", 48);
    expect(valueOf(model, "lo")).toBeCloseTo(0.4);
    pointer(high, "pointerdown", 88);
    pointer(win, "pointermove", 8);
    pointer(win, "pointerup", 8);
    expect(valueOf(model, "hi")).toBeCloseTo(0.4);
    expect(valueOf(model, "lo")).toBeCloseTo(0.4);
  });

  it("steps by its step, and keeps each guard", () => {
    const { model, low, high } = compiled(
      "(real lo 0) (real hi 1) (range-slider r lo hi (from 0) (to 1) (step 0.25) (ticks 0.5) (<= lo 0.3) (>= hi 0.5))",
    );
    key(low, "ArrowRight");
    expect(valueOf(model, "lo")).toBe(0.25);
    key(low, "ArrowRight");
    expect(valueOf(model, "lo")).toBe(0.3);
    for (let i = 0; i < 3; i++) key(high, "ArrowLeft");
    expect(valueOf(model, "hi")).toBe(0.5);
  });

  it("shows a label that is a TeX string as its text, as any string", () => {
    compiled("(real lo 0) (real hi 1) (range-slider r lo hi (from 0) (to 1) (label $'\\frac{a}{b}'))");
    expect(document.querySelector("mtp-range-slider")!.textContent).toContain("\\frac{a}{b}");
    expect(document.querySelector('mtp-range-slider [role="img"]')).toBeNull();
  });
});

describe("rule range-slider: LOW or HIGH that stands for several containers", () => {
  function spread(low: [number, number], high: [number, number]) {
    const source =
      `(scene sc (group g (circle a (r ${low[0]})) (circle b (r ${low[1]}))) (group h (circle c (r ${high[0]})) (circle d (r ${high[1]})))) ` +
      "(range-slider r g.r h.r (from 0) (to 4))";
    const model = page(`<mtp-range-slider model="m" name="r"></mtp-range-slider>`, compile(source));
    const rt = runtimeOf(model)!;
    // The thumbs' centers run from 8px to 108px: u = (x - 8) / 100.
    place(document.querySelector("mtp-range-slider .mtp-track")!, 0, 0, 116, 24);
    const radii = (names: string[]) => names.map((n) => rt.value(rt.id(n), "r"));
    return { rt, low: input("mtp-range-slider", "low"), high: input("mtp-range-slider", "high"), radii };
  }

  it("shows no thumb for a target while its containers hold different values (rule jumper-roles)", () => {
    const { low, high } = spread([1, 2], [3, 3]);
    expect(document.querySelector("mtp-range-slider .mtp-error")).toBeNull();
    expect(low.hasAttribute("data-mtp-mixed")).toBe(true);
    expect(low.hasAttribute("aria-valuenow")).toBe(false);
    expect(high.hasAttribute("data-mtp-mixed")).toBe(false);
    expect(high.getAttribute("aria-valuenow")).toBe("3");
  });

  it("writes the value that the reader sets to each container of the target, and then shows it", () => {
    const { low, radii } = spread([1, 2], [3, 3]);
    key(low, "Home");
    expect(radii(["a", "b"])).toEqual([0, 0]);
    expect(low.hasAttribute("data-mtp-mixed")).toBe(false);
    expect(low.getAttribute("aria-valuenow")).toBe("0");
  });

  it("keeps LOW from going above any value of HIGH", () => {
    const { low, high, radii } = spread([1, 1], [2, 3]);
    expect(high.hasAttribute("data-mtp-mixed")).toBe(true);
    key(low, "End");
    expect(radii(["a", "b"])).toEqual([2, 2]);
  });
});
