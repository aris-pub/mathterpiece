// Rules of docs/spec/controls.md, checked from the text of the spec alone.
import { afterEach, describe, expect, it, vi } from "vitest";
import { all, el, input, key, open, pass, pointer, press, typeInto } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const shown = (e: Element): string => e.textContent!.replace(/\s+/g, " ").trim();
const box = (control: string) => input(control, "box") as HTMLInputElement;
const near = (v: unknown, w: number) => expect(v as number).toBeCloseTo(w, 9);
const ticksOf = (control: string) => all(`${control} [data-value]`).map((e) => Number(e.dataset.value));

/** Gives the track of a slider 100 pixels between the two places where the thumb stands at its ends,
 * which are 8 pixels from the ends of the track. */
function track(control: string): (u: number) => number {
  place(input(control, "track"), 0, 0, 116, 16);
  return (u) => 8 + 100 * u;
}

/** A press on the ring of a dial at a fraction of a full turn from the start of its interval. */
function ring(control: string): (turn: number) => [number, number] {
  for (const e of all(`${control} *`)) place(e, 0, 0, 100, 100);
  return (turn) => [50 + 40 * Math.sin(2 * Math.PI * turn), 50 - 40 * Math.cos(2 * Math.PI * turn)];
}

afterEach(() => vi.useRealTimers());

describe("Rule slider-and-dial and Rule thumb-moves: sliders", () => {
  it("a track that runs down from from to to", () => {
    const p = open("(real k 5) (slider s k (from 10) (to 0) (step 3))", "mtp-slider s");
    const x = track("mtp-slider");
    const t = input("mtp-slider", "thumb");
    press(input("mtp-slider", "track"), x(0));
    near(p.value("k"), 10);
    press(input("mtp-slider", "track"), x(1));
    near(p.value("k"), 1);
    key(t, "Home");
    near(p.value("k"), 10);
    key(t, "End");
    near(p.value("k"), 1);
    expect(ticksOf("mtp-slider")).toEqual([10, 7, 4, 1]);
  });

  it("the right and up arrows add a key step and the left and down arrows subtract one, also with from above to", () => {
    const p = open("(real k 5) (slider s k (from 10) (to 0) (step 1))", "mtp-slider s");
    for (const [k, v] of [["ArrowRight", 6], ["ArrowUp", 7], ["ArrowLeft", 6], ["ArrowDown", 5]] as const) {
      key(input("mtp-slider", "thumb"), k);
      near(p.value("k"), v);
    }
  });

  it("the thumb stops at the last step before to", () => {
    const p = open("(real k 0) (slider s k (from 0) (to 1) (step 0.3))", "mtp-slider s");
    const x = track("mtp-slider");
    press(input("mtp-slider", "track"), x(1));
    near(p.value("k"), 0.9);
    key(input("mtp-slider", "thumb"), "ArrowRight");
    near(p.value("k"), 0.9);
    press(input("mtp-slider", "track"), x(0.16));
    near(p.value("k"), 0.3);
    press(input("mtp-slider", "track"), x(0.14));
    near(p.value("k"), 0);
  });

  it("an int with ends that are no whole numbers", () => {
    const p = open("(int k 2) (slider s k (from 0.5) (to 3.5))", "mtp-slider s");
    const x = track("mtp-slider");
    for (const [u, v] of [[1, 3], [0, 1], [0.4, 2]] as const) {
      press(input("mtp-slider", "track"), x(u));
      expect(p.value("k")).toBe(v);
    }
    key(input("mtp-slider", "thumb"), "End");
    expect(p.value("k")).toBe(3);
    key(input("mtp-slider", "thumb"), "ArrowRight");
    expect(p.value("k")).toBe(3);
    expect(ticksOf("mtp-slider")).toEqual([]);
  });

  it.each(["press", "ArrowRight", "End"])("with the target outside the track, a %s that leaves the thumb at its end writes nothing", (act) => {
    const p = open("(real k 5) (slider s k (from 0) (to 1))", "mtp-slider s");
    const x = track("mtp-slider");
    if (act === "press") press(input("mtp-slider", "track"), x(1));
    else key(input("mtp-slider", "thumb"), act);
    expect(p.value("k")).toBe(5);
    key(input("mtp-slider", "thumb"), "ArrowLeft");
    near(p.value("k"), 0.99);
  });

  it("the ends of the track and the step may be read from the model", () => {
    const p = open("(real a 0) (real k 0) (real st 0.5 (>= 0.1)) (slider s k (from a) (to (+ a 2)) (step st))", "mtp-slider s");
    const x = track("mtp-slider");
    p.write("a", 1);
    p.write("st", 0.25);
    press(input("mtp-slider", "track"), x(0.5));
    near(p.value("k"), 2);
    key(input("mtp-slider", "thumb"), "ArrowLeft");
    near(p.value("k"), 1.75);
    expect(ticksOf("mtp-slider")).toEqual([1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3]);
  });

  it("the target meets its conditions and the guard, and the thumb shows the result", () => {
    const p = open("(real k 0.5 (<= 0.75)) (real j 0) (slider s k (from 0) (to 1) (step 0.25) (>= k 0.25)) (slider t j (from 0) (to 1))", "mtp-slider s");
    const x = track("mtp-slider");
    press(input("mtp-slider", "track"), x(1));
    expect(p.value("k")).toBe(0.75);
    pass(0.1);
    expect(input("mtp-slider", "thumb").getAttribute("aria-valuenow")).toBe("0.75");
    press(input("mtp-slider", "track"), x(0));
    expect(p.value("k")).toBe(0.25);
  });

  it("the motions between the press and the release move the thumb, and none after it", () => {
    const p = open("(real k 0) (slider s k (from 0) (to 1))", "mtp-slider s");
    const x = track("mtp-slider");
    pointer(input("mtp-slider", "track"), "pointerdown", x(0.2));
    near(p.value("k"), 0.2);
    for (const u of [0.4, 0.3, 7, -7, 0.6]) {
      pointer(window as unknown as Element, "pointermove", x(u));
      near(p.value("k"), Math.min(1, Math.max(0, u)));
    }
    pointer(window as unknown as Element, "pointerup", x(0.6));
    pointer(window as unknown as Element, "pointermove", x(0.9));
    near(p.value("k"), 0.6);
  });

  it("a move that leaves the thumb where it stands writes nothing", () => {
    const p = open("(real k 0) (slider s k (from 0) (to 1) (step 0.5)) (button b (move k (to 0.1) (duration 10)) (priority 1))", "mtp-slider s", "mtp-button b");
    const x = track("mtp-slider");
    let changes = 0;
    p.model.addEventListener("mtp-change", () => changes++);
    press(input("mtp-slider", "track"), x(0.1));
    key(input("mtp-slider", "thumb"), "Home");
    key(input("mtp-slider", "thumb"), "ArrowLeft");
    pass(0.1);
    expect(changes).toBe(0);
  });
});

describe("Rule slider-and-dial and Rule thumb-moves: dials", () => {
  it("a real with no step moves by a hundredth of the interval and wraps", () => {
    const p = open("(angle a 1) (dial d a)", "mtp-dial d");
    const t = input("mtp-dial", "thumb");
    key(t, "ArrowLeft");
    near(p.value("a"), 357.4);
    key(t, "ArrowUp");
    near(p.value("a"), 1);
    expect(ticksOf("mtp-dial")).toEqual([]);
  });

  it("an interval that does not start at 0", () => {
    const p = open("((modular real -180 180) a 0) (dial d a (step 100) (ticks 90))", "mtp-dial d");
    const at = ring("mtp-dial");
    press(input("mtp-dial", "ring"), ...at(0));
    near(p.value("a"), -180);
    press(input("mtp-dial", "ring"), ...at(0.25));
    near(p.value("a"), -80);
    press(input("mtp-dial", "ring"), ...at(0.5));
    near(p.value("a"), 20);
    expect(ticksOf("mtp-dial")).toEqual([-180, -90, 0, 90]);
  });

  it("with a step that does not divide the turn, a press goes to the nearest stop", () => {
    const p = open("(angle a 200) (dial d a (step 100))", "mtp-dial d");
    const at = ring("mtp-dial");
    for (const [angle, v] of [[355, 0], [335, 0], [325, 300], [260, 300], [240, 200], [2, 0]] as const) {
      press(input("mtp-dial", "ring"), ...at(angle / 360));
      near(p.value("a"), v);
    }
    key(input("mtp-dial", "thumb"), "ArrowLeft");
    near(p.value("a"), 300);
    key(input("mtp-dial", "thumb"), "ArrowRight");
    near(p.value("a"), 0);
  });

  it("a press where the thumb stands writes nothing, so it cancels no movement", () => {
    const p = open(
      "(angle a 90) (dial d a) (button b (in-order (move a (from 90) (to 90) (duration 1)) (move a (to 180) (duration 1))))",
      "mtp-dial d", "mtp-button b",
    );
    input("mtp-button", "button").click();
    pass(0.5);
    press(input("mtp-dial", "ring"), ...ring("mtp-dial")(0.25));
    pass(2);
    near(p.value("a"), 180);
  });
});

describe("Rule slider-ticks", () => {
  it("ticks are counted from the start", () => {
    open("(real k 0) (slider s k (from 1) (to 10) (ticks 4) (step 0.5)) (slider t k (from 0) (to 1) (step 0.0001))", "mtp-slider s");
    expect(ticksOf("mtp-slider")).toEqual([1, 5, 9]);
    open("(real k 0) (slider t k (from 5) (to 0) (step 0.001))", "mtp-slider t");
    const t = ticksOf("mtp-slider");
    expect(t.length).toBe(1000);
    near(t[0], 5);
    near(t[999], 5 - 0.999);
  });
});

describe("Rule range-slider", () => {
  const SRC = "(real a 0.2) (real b 0.6) (range-slider q a b (from 0) (to 1))";
  it("each thumb stops at the other", () => {
    const p = open(SRC, "mtp-range-slider q");
    const x = track("mtp-range-slider");
    pointer(input("mtp-range-slider", "track"), "pointerdown", x(0.3));
    near(p.value("a"), 0.3);
    pointer(window as unknown as Element, "pointermove", x(0.9));
    near(p.value("a"), 0.6);
    near(p.value("b"), 0.6);
    pointer(window as unknown as Element, "pointermove", x(0.1));
    near(p.value("a"), 0.1);
    pointer(window as unknown as Element, "pointerup", x(0.1));
    const [low, high] = [input("mtp-range-slider", "low"), input("mtp-range-slider", "high")];
    key(low, "End");
    near(p.value("a"), 0.6);
    key(low, "Home");
    near(p.value("a"), 0);
    key(high, "Home");
    near(p.value("b"), 0);
    key(high, "End");
    near(p.value("b"), 1);
  });

  it("a press midway between the thumbs moves the low one", () => {
    const p = open("(real a 0.25) (real b 0.75) (range-slider q a b (from 0) (to 1))", "mtp-range-slider q");
    const x = track("mtp-range-slider");
    press(input("mtp-range-slider", "track"), x(0.5));
    near(p.value("a"), 0.5);
    near(p.value("b"), 0.75);
  });

  it("a track that runs down", () => {
    const p = open("(real a 2) (real b 6) (range-slider q a b (from 10) (to 0) (step 1))", "mtp-range-slider q");
    const x = track("mtp-range-slider");
    press(input("mtp-range-slider", "track"), x(0.9));
    near(p.value("a"), 1);
    press(input("mtp-range-slider", "track"), x(0.2));
    near(p.value("b"), 8);
    const [low, high] = [input("mtp-range-slider", "low"), input("mtp-range-slider", "high")];
    key(low, "Home");
    near(p.value("a"), 8);
    key(high, "End");
    near(p.value("b"), 8);
    key(low, "End");
    near(p.value("a"), 0);
  });

  it("no action makes the low target larger than the high one, also from targets that are crossed", () => {
    const p = open("(real a 0.8) (real b 0.3) (range-slider q a b (from 0) (to 1))", "mtp-range-slider q");
    const [low, high] = [input("mtp-range-slider", "low"), input("mtp-range-slider", "high")];
    expect([low, high].map((t) => t.getAttribute("aria-valuenow"))).toEqual(["0.8", "0.3"]);
    key(low, "ArrowLeft");
    expect(p.value("a") as number).toBeLessThanOrEqual(p.value("b") as number);
    p.write("a", 0.8);
    p.write("b", 0.3);
    key(high, "ArrowRight");
    expect(p.value("a") as number).toBeLessThanOrEqual(p.value("b") as number);
  });
});

describe("Rule typed-commits and Rule number-field", () => {
  /** Commits a text and gives the text of the box after it, and whether its look differs from rest. */
  function commit(control: string, text: string, by: "Enter" | "blur" = "Enter"): [string, boolean] {
    vi.useFakeTimers();
    const b = box(control);
    const outlined = () => el(`${control} .mtp-box`).classList.contains("mtp-refused");
    typeInto(b, text);
    if (by === "Enter") key(b, "Enter");
    else b.blur();
    const red = outlined();
    vi.advanceTimersByTime(1490);
    expect(outlined(), "the outline lasts 1500 milliseconds").toBe(red);
    vi.advanceTimersByTime(20);
    expect(outlined()).toBe(false);
    vi.useRealTimers();
    return [b.value, red];
  }

  it.each([
    ["(real t 1)", "2.5", 2.5, false],
    ["(real t 1)", "-3", -3, false],
    ["(real t 1)", "1e3", 1000, false],
    ["(real t 1)", " 4 ", 4, false],
    ["(real t 1)", "", 1, true],
    ["(real t 1)", "   ", 1, true],
    ["(real t 1)", "abc", 1, true],
    ["(real t 1)", "1 2", 1, true],
    ["(real t 1)", "NaN", 1, true],
    ["(int t 3 (>= 3) (<= 12))", "40", 12, true],
    ["(int t 3 (>= 3) (<= 12))", "-1", 3, true],
    ["(int t 3 (>= 3) (<= 12))", "12", 12, false],
    ["(int t 3)", "2.5", 3, true],
    ["(int t 3)", "-2.5", -3, true],
    ["(real t 1 (> 0))", "0", 1, true],
    ["(real t 1 (< 2))", "2", 1, true],
    ["(int t 1 (one-of 1 2 5))", "3", 1, true],
    ["(int t 1 (one-of 1 2 5))", "5", 5, false],
  ] as const)("%s after the text '%s'", (decl, text, value, red) => {
    const p = open(`${decl} (number-field f t)`, "mtp-number-field f");
    const got = commit("mtp-number-field", text);
    expect(p.value("t")).toBe(value);
    expect([Number(got[0]), got[1]]).toEqual([value, red]);
  });

  it("a guard changes the number, and the box is red", () => {
    const p = open("(real t 1) (number-field f t (<= t 5))", "mtp-number-field f");
    expect(commit("mtp-number-field", "8", "blur")).toEqual([box("mtp-number-field").value, true]);
    expect(p.value("t")).toBe(5);
    expect(Number(box("mtp-number-field").value)).toBe(5);
  });

  it("typing alone writes nothing, Escape drops the text, and arrows do not act on it", () => {
    const p = open("(real t 1) (number-field f t)", "mtp-number-field f");
    const b = box("mtp-number-field");
    const at = b.value;
    typeInto(b, "7");
    key(b, "ArrowUp");
    key(b, "ArrowDown", { shiftKey: true });
    expect(p.value("t")).toBe(1);
    key(b, "Escape");
    expect(b.value).toBe(at);
    b.blur();
    expect(p.value("t")).toBe(1);
    b.focus();
    key(b, "ArrowUp");
    expect(p.value("t")).toBe(2);
    key(b, "ArrowDown", { shiftKey: true });
    expect(p.value("t")).toBe(-8);
  });

  it.each([
    ["(string t 'ab')", "x y ", "x y ", false],
    ["(string t 'ab')", "", "", false],
    ["(string t 'ab' (one-of 'ab' 'c'))", "c", "c", false],
    ["(string t 'ab' (one-of 'ab' 'c'))", "d", "ab", true],
    ["(string t 'ab' (length 2))", "xyz", "ab", true],
    ["(string t 'ab' (length 2))", "xy", "xy", false],
  ] as const)("a text field on %s after the text '%s'", (decl, text, value, red) => {
    const p = open(`${decl} (text-field f t)`, "mtp-text-field f");
    expect(commit("mtp-text-field", text)).toEqual([value, red]);
    expect(p.value("t")).toBe(value);
  });

  it("minus and plus, with Shift, and at the end of the range", () => {
    const p = open("(real t 1 (<= 9)) (number-field f t (step 0.5))", "mtp-number-field f");
    const click = (part: string, shiftKey = false) =>
      input("mtp-number-field", part).dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey }));
    click("plus");
    expect(p.value("t")).toBe(1.5);
    click("minus", true);
    expect(p.value("t")).toBe(-3.5);
    click("plus", true);
    click("plus", true);
    click("plus", true);
    expect(p.value("t")).toBe(9);
  });

  it("a drag on the scrub counts from its press", () => {
    const p = open("(int t 3 (>= 0) (<= 5)) (number-field f t (label 'n') (buttons false) (typing false))", "mtp-number-field f");
    const s = input("mtp-number-field", "scrub");
    const move = (x: number, init = {}) => pointer(window as unknown as Element, "pointermove", x, 0, init);
    pointer(s, "pointerdown", 100);
    for (const [x, v] of [[103, 3], [104, 4], [107, 4], [96, 2], [97, 3], [140, 5], [108, 5], [104, 4], [100, 3]] as const) {
      move(x);
      expect(p.value("t"), `at ${x}`).toBe(v);
    }
    move(104, { shiftKey: true });
    expect(p.value("t")).toBe(5);
    pointer(window as unknown as Element, "pointerup", 104);
    move(96);
    expect(p.value("t")).toBe(5);
    input("mtp-number-field", "value").dispatchEvent(new WheelEvent("wheel", { deltaY: 100, bubbles: true }));
    expect(p.value("t")).toBe(5);
    key(input("mtp-number-field", "value"), "ArrowDown");
    expect(p.value("t")).toBe(4);
  });
});

describe("Rule toggle", () => {
  it("a target that stands for several containers", () => {
    open(
      "(motif lamp ((bool lit false)) (circle c)) (scene s (group g (lamp a (lit true)) (lamp b))) (toggle t g.lit) (canvas v s)",
      "mtp-toggle t",
    );
    const b = box("mtp-toggle");
    const state = () => [b.checked, b.indeterminate];
    expect(state()).toEqual([false, true]);
    b.click();
    pass(0.05);
    expect(state()).toEqual([true, false]);
    b.click();
    pass(0.05);
    expect(state()).toEqual([false, false]);
  });
});

describe("Rule select-options and Rule select-choice", () => {
  it.each(["menu", "buttons", "radio"])("kind %s", (kind) => {
    const p = open(
      `(int m 1 (<= 5)) (int far 9) (string w 'one') (select pick m (kind '${kind}') (opt 1 w) (opt far) (opt 3))`,
      "mtp-select pick",
    );
    const chosen = () =>
      [1, 2, 3].filter((i) => {
        const o = input("mtp-select", `option-${i}`);
        return o.getAttribute("aria-selected") === "true" || o.getAttribute("aria-checked") === "true" || (o as HTMLInputElement).checked === true;
      });
    if (kind === "menu") input("mtp-select", "menu").click();
    expect(chosen()).toEqual([1]);
    input("mtp-select", "option-2").click();
    pass(0.05);
    expect(p.value("m")).toBe(5);
    if (kind === "menu") input("mtp-select", "menu").click();
    expect(chosen()).toEqual([]);
    p.write("far", 5);
    expect(chosen()).toEqual([2]);
    p.write("w", "uno");
    expect(shown(el("mtp-select"))).toContain("uno");
    input("mtp-select", "option-3").click();
    expect(p.value("m")).toBe(3);
  });
});

describe("Rule multi-select", () => {
  it.each(["menu", "buttons", "checkbox"])("the order of the new list, kind %s", (kind) => {
    const p = open(
      `(list[string] xs {'x' 'd' 'a' 'y'}) (multi-select m xs (kind '${kind}') (opt 'a') (opt 'b') (opt 'd'))`,
      "mtp-multi-select m",
    );
    if (kind === "menu") input("mtp-multi-select", "menu").click();
    input("mtp-multi-select", "option-2").click();
    expect(p.value("xs")).toEqual(["a", "b", "d", "x", "y"]);
    input("mtp-multi-select", "option-1").click();
    expect(p.value("xs")).toEqual(["b", "d", "x", "y"]);
    p.write("xs", []);
    input("mtp-multi-select", "option-3").click();
    expect(p.value("xs")).toEqual(["d"]);
    input("mtp-multi-select", "option-3").click();
    expect(p.value("xs")).toEqual([]);
  });

  it("a list with a length that the new list does not have is not written", () => {
    const p = open("(list[int] xs {1 2} (length 2)) (multi-select m xs (kind 'buttons') (opt 1) (opt 3))", "mtp-multi-select m");
    input("mtp-multi-select", "option-2").click();
    expect(p.value("xs")).toEqual([1, 2]);
  });
});

describe("Rule jumpers-on-several-containers", () => {
  const SCENE = "(scene s (group g (circle a (r 1)) (circle b (r 2)))) (canvas v s)";
  const rs = (p: ReturnType<typeof open>) => {
    pass(0.05);
    void p;
    return all("mtp-canvas circle").map((c) => Number(c.getAttribute("r")));
  };

  it("a slider has no thumb until the values are equal, and an arrow key moves it from the start", () => {
    const p = open(`${SCENE} (slider z g.r (from 1) (to 4) (step 0.5))`, "mtp-slider z", "mtp-canvas v");
    const t = input("mtp-slider", "thumb");
    expect(t.hasAttribute("data-mtp-mixed")).toBe(true);
    expect(t.hasAttribute("aria-valuenow")).toBe(false);
    key(t, "ArrowRight");
    expect(rs(p)).toEqual([1.5, 1.5]);
    expect(t.hasAttribute("data-mtp-mixed")).toBe(false);
    expect(t.getAttribute("aria-valuenow")).toBe("1.5");
  });

  it("the first press on the track at the start writes the start", () => {
    const p = open(`${SCENE} (slider z g.r (from 0) (to 4))`, "mtp-slider z", "mtp-canvas v");
    const x = track("mtp-slider");
    press(input("mtp-slider", "track"), x(0));
    expect(rs(p)).toEqual([0, 0]);
  });

  it("Home and End with no thumb", () => {
    const p = open(`${SCENE} (slider z g.r (from 0) (to 4))`, "mtp-slider z", "mtp-canvas v");
    key(input("mtp-slider", "thumb"), "Home");
    expect(rs(p)).toEqual([0, 0]);
  });
});

describe("Rule jumpers-and-movers: targets that are a part of a value", () => {
  it.each([
    ["(point q [1 2])", "q.y", 2],
    ["(list[real] q {1 2 3})", "q[2]", 3],
    ["(list[point] q {[1 2] [3 4]})", "q[1].x", 3],
  ] as const)("%s, target %s", (decl, target, v) => {
    const p = open(
      `${decl} (real r (or? ${target} -1)) (slider s ${target} (from 0) (to 5)) (number-field f ${target}) (range-slider u ${target} ${target} (from 0) (to 5)) (select o ${target} (kind 'buttons') (opt 0.0) (opt ${v}.0))`,
      "mtp-slider s", "mtp-number-field f", "mtp-select o",
    );
    const read = () => [
      Number(input("mtp-slider", "thumb").getAttribute("aria-valuenow")),
      Number(box("mtp-number-field").value),
      input("mtp-select", "option-2").getAttribute("aria-checked"),
    ];
    expect(read()).toEqual([v, v, "true"]);
    key(input("mtp-slider", "thumb"), "Home");
    expect(p.value("r")).toBe(0);
    pass(0.05);
    expect(read()).toEqual([0, 0, "false"]);
    key(box("mtp-number-field"), "ArrowUp");
    expect(p.value("r")).toBe(1);
    input("mtp-select", "option-2").click();
    expect(p.value("r")).toBe(v);
  });
});

describe("Rule number-field and Rule thumb-moves: exact numbers", () => {
  it("a number field on an int above 2^53 shows it, and adds to it", () => {
    const p = open("(int n 9007199254740993) (string t (fmt n)) (number-field f n) (slider s n (from 0) (to 1e17))", "mtp-number-field f", "mtp-slider s");
    expect(box("mtp-number-field").value).toBe("9007199254740993");
    expect(input("mtp-slider", "thumb").getAttribute("aria-valuetext")).toBe("9007199254740993");
    input("mtp-number-field", "plus").click();
    expect(p.value("t")).toBe("9007199254740994");
    key(input("mtp-slider", "thumb"), "ArrowRight");
    expect(p.value("t")).toBe("9007199254740995");
    p.write("n", 9007199254740991);
    key(box("mtp-number-field"), "ArrowUp", { shiftKey: true });
    expect(p.value("t")).toBe("9007199254741001");
  });

  it("an int above 2^53 that the reader types is written exactly", () => {
    const p = open("(int n 1) (string t (fmt n)) (number-field f n)", "mtp-number-field f");
    typeInto(box("mtp-number-field"), "9007199254740993");
    key(box("mtp-number-field"), "Enter");
    expect(p.value("t")).toBe("9007199254740993");
  });

  it.each(["number-field", "slider"])("a %s on a ratio of 1/3 shows 1/3", (kind) => {
    open("(ratio n (/ 1 3)) (number-field f n) (slider s n (from 0) (to 1))", "mtp-number-field f", "mtp-slider s");
    const text = kind === "slider" ? input("mtp-slider", "thumb").getAttribute("aria-valuetext") : box("mtp-number-field").value;
    expect(text).toBe("1/3");
  });

  it.each([
    ["ratio", "2/3", "2/3"],
    ["ratio", " −4/6 ", "-2/3"],
    ["ratio", "0.25", "1/4"],
    ["real", "1/4", "0.25"],
    ["ratio", "1/0", "1/3"],
    ["ratio", "1/", "1/3"],
    ["ratio", "a/2", "1/3"],
  ])("a %s, with %s typed, becomes %s", (type, typed, text) => {
    const p = open(`(${type} n 1/3) (string t (fmt n)) (number-field f n)`, "mtp-number-field f");
    typeInto(box("mtp-number-field"), typed);
    key(box("mtp-number-field"), "Enter");
    expect(p.value("t")).toBe(text);
  });

  it("plus adds a whole step to a ratio exactly", () => {
    const p = open("(ratio n (/ 1 3)) (string t (fmt n)) (number-field f n)", "mtp-number-field f");
    input("mtp-number-field", "plus").click();
    expect(p.value("t")).toBe("4/3");
  });

  it.each([
    ["the plus of a number field", "(number-field f n (step 1e-15))", "number-field", 2e-15],
    ["an arrow key of a slider with a step", "(slider f n (from 0) (to 1e-14) (step 1e-15))", "slider", 2e-15],
    ["an arrow key of a slider with no step", "(slider f n (from 0) (to 1e-14))", "slider", 1.1e-15],
  ] as const)("%s adds a step far below 1e-12", (_, control, kind, value) => {
    const p = open(`(real n 1e-15) ${control}`, `mtp-${kind} f`);
    if (kind === "slider") key(input("mtp-slider", "thumb"), "ArrowRight");
    else input("mtp-number-field", "plus").click();
    expect((p.value("n") as number) * 1e15).toBeCloseTo(value * 1e15, 6);
  });

  it("a slider with a step of 1/3 stops at the thirds", () => {
    const p = open("(real n 0) (bool b (= n (/ 1.0 3))) (slider s n (from 0) (to 1) (step (/ 1.0 3)))", "mtp-slider s");
    key(input("mtp-slider", "thumb"), "ArrowRight");
    expect(p.value("b")).toBe(true);
  });
});

describe("Rule select-choice: options with one value", () => {
  it.each(["menu", "buttons"])("both of two options with the value of the target are shown as chosen, kind %s", (kind) => {
    open(`(int m 1) (int a 1) (select pick m (kind '${kind}') (opt 1 'one') (opt a 'a'))`, "mtp-select pick");
    const at = kind === "menu" ? "aria-selected" : "aria-checked";
    expect([1, 2].map((i) => input("mtp-select", `option-${i}`).getAttribute(at))).toEqual(["true", "true"]);
  });

  it("radio buttons", () => {
    const p = open("(int m 1) (int a 1) (select pick m (kind 'radio') (opt 1 'one') (opt a 'a') (opt 3))", "mtp-select pick");
    const checked = () => [1, 2, 3].map((i) => (input("mtp-select", `option-${i}`) as HTMLInputElement).checked);
    expect(checked()).toEqual([true, true, false]);
    input("mtp-select", "option-3").click();
    expect([p.value("m"), checked()]).toEqual([3, [false, false, true]]);
  });
});

describe("Rule movement-steps", () => {
  const EFFECTS: [string, number][] = [
    ["(move k (to 1) (duration 1))", 1],
    ["(in-order (move k (to 1) (duration 1)))", 1],
    ["(at-once (move k (to 1) (duration 1)))", 1],
    ["(in-order (move k (to 1) (duration 1)) (wait 1) (jump k 0))", 3],
    ["(at-once (jump k 1) (jump j 1))", 1],
    ["(with-lag (jump k 1) (jump j 1))", 1],
    ["(with-lag (lag 1) (jump k 1) (jump j 1))", 1],
    ["(with-lag (jump k 1) (move j (to 1) (lag 1)) (move j (to 2) (lag 1)))", 3],
    ["(with-lag (jump k 1) (move j (to 1) (lag 1)) (move l (to 2) (lag 0.5)))", 1],
    ["(with-lag (defaults (lag 1)) (move k (to 1) (lag 0.2)) (jump j 1))", 2],
    ["(in-order (jump k 1) (move j (to 1) (lag 2)))", 1],
    ["(at-once (move k (to 1) (lag 0)) (move j (to 1) (lag 1)))", 2],
    ["(in-order (rounds 3) (move k (to 1) (duration 1)) (move k (to 0) (duration 1)))", 2],
    ["(in-order (at-once (jump k 1) (jump j 1)) (in-order (jump k 2) (jump j 2)))", 2],
    ["(in-order (foreach i 4 (jump k i)))", 4],
    ["(in-order (jump k 1) (when t (jump j 1)))", 2],
    ["(pulse)", 3],
    ["(in-order (pulse) (jump k 0))", 2],
    ["grow", 1],
  ];
  it("the number of dots of a stepper is the number of steps", () => {
    open(
      "(real k 0) (real j 0) (real l 0) (bool t true) (movement grow k (to 2) (duration 1)) (animation pulse () (jump k 1) (jump k 2) (jump k 3)) " +
        EFFECTS.map(([e], i) => `(stepper s${i} ${e}) (play p${i} ${e} (buttons true))`).join("\n"),
      ...EFFECTS.flatMap((_, i) => [`mtp-stepper s${i}`, `mtp-play p${i}`]),
    );
    const count = (c: string, part: string) => all(`${c} [data-mtp-input^="${part}"]`).length;
    expect(EFFECTS.map(([e], i) => [e, count(`[name=s${i}]`, "dot-"), count(`[name=p${i}]`, "bar-")])).toEqual(EFFECTS.map(([e, n]) => [e, n, n]));
  });
});

describe("Rule select-kinds and Rule control-arguments", () => {
  it("the menu shows the chosen options, or the label of the control", () => {
    const p = open(
      "(int m 1) (string l 'pick') (list[int] xs {}) (select a m (label l) (opt 1 'one') (opt 2 'two')) (multi-select b xs (label l) (opt 1 'one') (opt 2 'two') (opt 3))",
      "mtp-select a", "mtp-multi-select b",
    );
    const menu = (c: string) => shown(input(c, "menu"));
    expect([menu("mtp-select"), menu("mtp-multi-select")]).toEqual(["one", "pick"]);
    p.write("m", 7);
    p.write("l", "choose");
    p.write("xs", [3, 1]);
    expect(menu("mtp-select")).toBe("choose");
    expect(menu("mtp-multi-select")).toMatch(/^one\W+3$/);
  });

  it("options made by a foreach whose copies come and go", () => {
    const p = open(
      "(int m 1) (int n 2 (>= 0) (<= 4)) (list[int] xs {3 0}) (select a m (kind 'buttons') (foreach i n (opt i f'o{i}'))) (multi-select b xs (kind 'buttons') (foreach i n (opt i f'o{i}')))",
      "mtp-select a", "mtp-multi-select b",
    );
    const visible = (c: string) => all(`${c} [data-mtp-input^=option]`).filter((o) => o.closest("[hidden]") === null).map(shown);
    expect(visible("mtp-select")).toEqual(["o0", "o1"]);
    input("mtp-multi-select", "option-2").click();
    expect(p.value("xs")).toEqual([0, 1, 3]);
    p.write("n", 4);
    expect(visible("mtp-select")).toEqual(["o0", "o1", "o2", "o3"]);
    input("mtp-multi-select", "option-1").click();
    expect(p.value("xs")).toEqual([1, 3]);
  });
});

describe("Rule button-press", () => {
  it("a second press starts the movement again from the value at that moment", () => {
    const p = open("(real k 0) (button b (in-order (move k (to 1) (duration 2)) (jump k 9)))", "mtp-button b");
    input("mtp-button", "button").click();
    pass(1);
    near(p.value("k"), 0.5);
    input("mtp-button", "button").click();
    pass(1);
    near(p.value("k"), 0.75);
    pass(0.9);
    near(p.value("k"), 0.975);
    pass(0.2);
    near(p.value("k"), 9);
  });
});
