// Conformance tests of the rule range-slider (docs/spec/controls.md).
import { runtimeOf } from "../../../src/elements.ts";
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { REAL_0_1, control, input, key, maybe, mtpc, none, num, page, pass, place, pointer, str, valueOf, variable } from "./shared.ts";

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

describe("rule thumb-moves: a thumb of a range slider that stays where it stands writes nothing", () => {
  const opened = (lo: number, hi: number, from: number, to: number) => {
    const model = page(`<mtp-range-slider model="m" name="r"></mtp-range-slider>`, compile(`(real lo ${lo}) (real hi ${hi}) (range-slider r lo hi (from ${from}) (to ${to}))`));
    place(document.querySelector("mtp-range-slider .mtp-track")!, 0, 0, 116, 24);
    return { both: () => [valueOf(model, "lo"), valueOf(model, "hi")], low: input("mtp-range-slider", "low"), high: input("mtp-range-slider", "high") };
  };

  // Both targets are past one end of the track, and the keys move the thumb of the outer one.
  it.each([
    ["past the to", 12, 15, 0, 10, "high", ["End", "ArrowLeft", "Home", "ArrowRight"]],
    ["below the from", -5, -2, 0, 10, "low", ["Home", "ArrowRight", "End", "ArrowLeft"]],
    ["past the from of a track from 10 to 0", 12, 15, 10, 0, "high", ["Home", "End", "ArrowRight"]],
  ] as const)("with both targets %s", (_, lo, hi, from, to, thumb, keys) => {
    const f = opened(lo, hi, from, to);
    for (const k of keys) {
      key(f[thumb], k);
      expect([k, ...f.both()]).toEqual([k, lo, hi]);
    }
  });

  it("a thumb that can move still writes the value of the other target when it stops there", () => {
    const f = opened(4, 15, 0, 10);
    key(f.high, "Home");
    expect(f.both()).toEqual([4, 4]);
    // The low thumb stands at the to, and the high target is past it.
    const g = opened(12, 15, 0, 10);
    key(g.low, "End");
    expect(g.both()).toEqual([12, 15]);
    key(g.low, "Home");
    expect(g.both()).toEqual([0, 15]);
  });
});

describe("rule range-slider: a press on both thumbs while they are at one value", () => {
  function together(source: string) {
    const model = page(`<mtp-range-slider model="m" name="r"></mtp-range-slider>`, compile(source));
    // The thumbs' centers run from 8px to 108px: u = (x - 8) / 100.
    place(document.querySelector("mtp-range-slider .mtp-track")!, 0, 0, 116, 24);
    const [low, high] = [input("mtp-range-slider", "low"), input("mtp-range-slider", "high")];
    const both = () => [valueOf(model, "lo"), valueOf(model, "hi")].map((v) => Number((v as number).toFixed(6)));
    // The high thumb is drawn over the low one, so a press on both reaches the high one.
    const down = (u: number) => pointer(high, "pointerdown", 8 + 100 * u);
    const to = (u: number) => pointer(win, "pointermove", 8 + 100 * u);
    const up = () => pointer(win, "pointerup", 0);
    return { model, low, high, both, down, to, up };
  }
  const at = (v: number, rest = "") => `(real lo ${v}) (real hi ${v}) (range-slider r lo hi (from 0) (to 1) ${rest})`;

  it.each([
    [0, [0, 0], [0, 0.3]],
    [0.5, [0.2, 0.5], [0.5, 0.8]],
    [1, [0.7, 1], [1, 1]],
  ])("at %d, a drag towards the from moves the low thumb, and one towards the to the high thumb", (v, left, right) => {
    const a = together(at(v));
    a.down(v);
    a.to(v - 0.3);
    a.up();
    expect(a.both()).toEqual(left);
    const b = together(at(v));
    b.down(v);
    b.to(v + 0.3);
    b.up();
    expect(b.both()).toEqual(right);
  });

  it("with the from above the to, the two directions change places", () => {
    const source = "(real lo 5) (real hi 5) (range-slider r lo hi (from 10) (to 0))";
    const a = together(source);
    a.down(0.5);
    a.to(0.2);
    a.up();
    expect(a.both()).toEqual([5, 8]);
    const b = together(source);
    b.down(0.5);
    b.to(0.8);
    b.up();
    expect(b.both()).toEqual([2, 5]);
  });

  it.each([0, 0.06, -0.06])("a press %d of the track off the middle of the thumbs, with no drag, changes nothing", (off) => {
    const { model, both, down, up } = together(at(0.5));
    let changes = 0;
    model.addEventListener("mtp-change", () => changes++);
    down(0.5 + off);
    expect(document.querySelector("mtp-range-slider")!.hasAttribute("data-mtp-held")).toBe(true);
    up();
    expect(document.querySelector("mtp-range-slider")!.hasAttribute("data-mtp-held")).toBe(false);
    pass(0.1);
    expect(both()).toEqual([0.5, 0.5]);
    expect(changes).toBe(0);
  });

  it("a press off the middle of the thumbs moves the thumb of the direction of the drag, not of the side of the press", () => {
    const a = together(at(0.5));
    a.down(0.56);
    a.to(0.54);
    expect(a.both()).toEqual([0.5, 0.5]);
    a.to(0.3);
    a.up();
    expect(a.both()).toEqual([0.3, 0.5]);
    const b = together(at(0.5));
    b.down(0.44);
    b.to(0.46);
    b.to(0.7);
    b.up();
    expect(b.both()).toEqual([0.5, 0.7]);
  });

  it("a drag that turns back before a thumb has moved moves the thumb of its new direction", () => {
    const a = together(at(0.5, "(step 0.5)"));
    a.down(0.5);
    a.to(0.4);
    expect(a.both()).toEqual([0.5, 0.5]);
    a.to(0.8);
    a.up();
    expect(a.both()).toEqual([0.5, 1]);
    const b = together(at(1));
    b.down(1);
    b.to(1.1);
    b.to(0.6);
    b.up();
    expect(b.both()).toEqual([0.6, 1]);
  });

  it("the same thumb moves until the release, also after the drag has turned back", () => {
    const { both, down, to, up } = together(at(0.5));
    down(0.5);
    to(0.3);
    to(0.9);
    expect(both()).toEqual([0.5, 0.5]);
    to(0.4);
    up();
    expect(both()).toEqual([0.4, 0.5]);
    down(0.5);
    to(0.7);
    up();
    expect(both()).toEqual([0.4, 0.7]);
  });

  it("a thumb that its condition holds back is still the one that the drag moves", () => {
    const { both, down, to, up } = together(at(0.5, "(>= lo 0.5)"));
    down(0.5);
    to(0.3);
    to(0.7);
    up();
    expect(both()).toEqual([0.5, 0.5]);
    down(0.5);
    to(0.7);
    up();
    expect(both()).toEqual([0.5, 0.7]);
  });

  it("nothing moves while the control is not active", () => {
    const { both, down, to, up } = together(at(0.5, "(active false)"));
    down(0.5);
    to(0.3);
    up();
    expect(both()).toEqual([0.5, 0.5]);
  });

  it("the thumb that moves has the focus and the arrow keys, and the pressed one has them before the drag", () => {
    const { low, high, both, down, to, up } = together(at(1, "(step 0.25)"));
    down(1);
    expect(document.activeElement).toBe(high);
    to(0.5);
    expect(document.activeElement).toBe(low);
    up();
    key(document.activeElement!, "ArrowLeft");
    expect(both()).toEqual([0.25, 1]);
  });

  it("two values past one end of the track, where both thumbs stand at that end", () => {
    const { both, down, to, up } = together("(real lo 12) (real hi 15) (range-slider r lo hi (from 0) (to 10))");
    down(1);
    up();
    expect(both()).toEqual([12, 15]);
    down(1);
    to(0.5);
    up();
    expect(both()).toEqual([5, 15]);
  });

  it("targets that stand for several containers", () => {
    const source =
      "(scene sc (group g (circle a (r 2)) (circle b (r 2))) (group h (circle c (r 2)) (circle d (r 2)))) (range-slider r g.r h.r (from 0) (to 4))";
    const model = page(`<mtp-range-slider model="m" name="r"></mtp-range-slider>`, compile(source));
    const rt = runtimeOf(model)!;
    place(document.querySelector("mtp-range-slider .mtp-track")!, 0, 0, 116, 24);
    pointer(input("mtp-range-slider", "high"), "pointerdown", 58);
    pointer(win, "pointermove", 33);
    pointer(win, "pointerup", 33);
    expect(["a", "b", "c", "d"].map((n) => rt.value(rt.id(n), "r"))).toEqual([1, 1, 2, 2]);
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
