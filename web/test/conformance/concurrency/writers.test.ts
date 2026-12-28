// Conformance tests of the rules writer-effects, stand-in-writers, writers-meet, owners, priorities,
// default-priorities and cancelled-writers (docs/spec/concurrency.md).
import { describe, expect, it, vi } from "vitest";
import { all, el, input, key, open, pass, pointer, typeInto } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const click = (name: string) => (el(`mtp-button[name="${name}"] button`) as HTMLButtonElement).click();
const LONG = "(button go (move k (to 100) (duration 100)))";

// The page has no layout, so one pixel is one unit of the scene.
const CANVAS = "(canvas v s";

describe("rule writer-effects", () => {
  it("a movement emits writes until it ends, and a write after that stays", () => {
    const { value, write } = open("(real k 0) (button go (move k (to 1) (duration 1)))", "mtp-button go");
    click("go");
    pass(0.5);
    expect(value("k")).toBeCloseTo(0.5, 1);
    pass(1);
    write("k", 7);
    pass(1);
    expect(value("k")).toBe(7);
  });

  it("a gesture emits a write at each motion of the pointer, and ends at the release", () => {
    const { value } = open(`(real k 0) (scene s (circle c (r 2))) ${CANVAS} (on-drag c (as p) (jump k p.x)))`, "mtp-canvas v");
    const c = el("mtp-canvas circle");
    pointer(c, "pointerdown", 1, 9);
    pointer(c, "pointermove", 4, 9);
    pass(0.05);
    const first = value("k");
    pointer(c, "pointermove", 6, 9);
    pass(0.05);
    const second = value("k") as number;
    expect(second).toBeGreaterThan(first as number);
    pointer(c, "pointerup", 6, 9);
    pointer(c, "pointermove", 9, 9);
    pass(0.05);
    expect(value("k")).toBe(second);
  });

  it("a click on a toggle is one write that takes no time", () => {
    const { value } = open("(bool b false) (button go (in-order (rounds 9) (move none (duration 1)) (jump b true) (move none (duration 1)) (jump b false))) (toggle t b)", "mtp-button go", "mtp-toggle t");
    click("go");
    pass(0.2);
    input("mtp-toggle", "box").click();
    pass(0.05);
    expect(value("b")).toBe(true);
    pass(2);
    expect(value("b")).toBe(false);
  });
});

describe("rule stand-in-writers", () => {
  it("the writes of an on-hide go to a stand-in, and the shape keeps its values", () => {
    const { value, model, write } = open(
      `(bool on true) (scene s (circle|none c (r 2)) (exists-when c on)) (canvas v s (on-hide c (at-once (move c.drawn (to 1) (duration 1)) (move c.opacity (to 0) (duration 1))))) (real|none r c.r)`,
      "mtp-canvas v",
    );
    expect(model).toBeDefined();
    write("on", false);
    pass(0.5);
    expect(Number(el("mtp-canvas circle").getAttribute("opacity") ?? el("mtp-canvas circle").style.opacity)).toBeCloseTo(0.5, 1);
    expect(value("r")).toBeNull();
    pass(1);
    expect(all("mtp-canvas circle")).toEqual([]);
    write("on", true);
    expect(value("r")).toBe(2);
  });
});

describe("rule writers-meet", () => {
  it("two writers that write to one container meet, and two that do not run side by side", () => {
    const { value } = open(`(real k 0) (real j 0) ${LONG} (button other (move j (to 5) (duration 1))) (button same (jump k -1))`, "mtp-button go", "mtp-button other", "mtp-button same");
    click("go");
    pass(1);
    click("other");
    pass(1);
    expect([value("j"), (value("k") as number) > 1.5]).toEqual([5, true]);
    click("same");
    pass(1);
    expect(value("k")).toBe(-1);
  });
});

describe("rule owners", () => {
  it("a drag whose press comes with no motion owns nothing", () => {
    const { value } = open(`(real k 0) (scene s (circle c (r 2))) ${CANVAS} (on-drag c (as p) (jump k p.x))) ${LONG}`, "mtp-canvas v", "mtp-button go");
    click("go");
    pass(1);
    pointer(el("mtp-canvas circle"), "pointerdown", 1, 9);
    pass(1);
    expect(value("k")).toBeCloseTo(2, 0);
    pointer(el("mtp-canvas circle"), "pointermove", 3, 9);
    pass(0.05);
    const held = value("k");
    pass(1);
    expect(value("k")).toBe(held);
    pointer(el("mtp-canvas circle"), "pointerup", 3, 9);
  });

  it("a write that changes nothing makes the writer the owner too", () => {
    const { value } = open(`(real k 0) ${LONG} (button hold (move k (to k) (duration 9)))`, "mtp-button go", "mtp-button hold");
    click("go");
    pass(1);
    click("hold");
    pass(0.1);
    const at = value("k");
    pass(2);
    expect(value("k")).toBe(at);
  });
});

describe("rules priorities and default-priorities", () => {
  const two = (first: string, second: string) =>
    open(
      `(real k 0) (button go (move k (to 100) (duration 100)) ${first}) (button low (jump k -1) ${second})`,
      "mtp-button go",
      "mtp-button low",
    );

  it("a write of a lower priority than the owner is rejected, and one of the same priority accepted", () => {
    const { value } = two("(priority 5)", "(priority 4)");
    click("go");
    pass(1);
    click("low");
    pass(1);
    expect(value("k")).toBeCloseTo(2, 0);
    const same = two("(priority 5)", "(priority 5)");
    click("go");
    pass(1);
    click("low");
    pass(1);
    expect(same.value("k")).toBe(-1);
  });

  it("a writer that the reader triggers goes before one that the page triggers", () => {
    const { value } = open(
      "(real k 0) (scene s (circle c)) (canvas v s (on-ready (move k (to 100) (duration 100)))) (slider sl k (from -9) (to 9) (step 1))",
      "mtp-canvas v",
      "mtp-slider sl",
    );
    pass(1);
    expect(value("k")).toBeGreaterThan(0.5);
    key(input("mtp-slider", "thumb"), "Home");
    pass(1);
    expect(value("k")).toBe(-9);
  });
});

describe("rule cancelled-writers", () => {
  it("a cancelled writer writes to no container any more, and its values stay", () => {
    const { value } = open("(real k 0) (real j 0) (button go (at-once (move k (to 100) (duration 100)) (move j (to 100) (duration 100)))) (button stop (jump k -1))", "mtp-button go", "mtp-button stop");
    click("go");
    pass(1);
    click("stop");
    pass(0.05);
    const j = value("j");
    pass(1);
    expect([value("k"), value("j")]).toEqual([-1, j]);
    expect(j).toBeCloseTo(1, 0);
  });

  it("a writer whose write is rejected goes on with its other containers, and not with that one", () => {
    const { value } = open(
      `(real k 0) (real j 0) (button strong (move k (to 0) (duration 2)) (priority 900))
(button go (at-once (move k (to 100) (duration 100)) (move j (to 100) (duration 100))))`,
      "mtp-button strong",
      "mtp-button go",
    );
    click("strong");
    pass(0.5);
    click("go");
    pass(3);
    expect(value("k")).toBe(0);
    expect(value("j")).toBeCloseTo(3, 0);
    // Pressed again, it writes to each of its containers again.
    click("go");
    pass(1);
    expect(value("k")).toBeGreaterThan(0.5);
  });
});

describe("rule typed-commits", () => {
  const box = (control: string) => input(control, "box") as HTMLInputElement;
  const outlined = (control: string) => el(control).querySelector(".mtp-refused") !== null;

  it("Enter and moving the focus out commit, and typing does not", () => {
    const { value } = open("(int n 3) (number-field f n)", "mtp-number-field f");
    typeInto(box("mtp-number-field"), "5");
    pass(0.05);
    expect(value("n")).toBe(3);
    key(box("mtp-number-field"), "Enter");
    expect(value("n")).toBe(5);
    typeInto(box("mtp-number-field"), "6");
    box("mtp-number-field").dispatchEvent(new FocusEvent("blur"));
    expect(value("n")).toBe(6);
  });

  it("shows the value of the target after a commit, with an outline for 1500 ms when it is another", () => {
    vi.useFakeTimers();
    const { value } = open("(int n 3 (>= 3) (<= 12)) (number-field f n)", "mtp-number-field f");
    typeInto(box("mtp-number-field"), "40");
    key(box("mtp-number-field"), "Enter");
    expect([value("n"), box("mtp-number-field").value, outlined("mtp-number-field")]).toEqual([12, "12", true]);
    vi.advanceTimersByTime(1499);
    expect(outlined("mtp-number-field")).toBe(true);
    vi.advanceTimersByTime(1);
    expect(outlined("mtp-number-field")).toBe(false);
    vi.useRealTimers();
    typeInto(box("mtp-number-field"), "x");
    key(box("mtp-number-field"), "Enter");
    expect([value("n"), box("mtp-number-field").value]).toEqual([12, "12"]);
  });

  it("Escape drops the text", () => {
    const { value } = open("(string t 'a') (text-field f t)", "mtp-text-field f");
    typeInto(box("mtp-text-field"), "zz");
    key(box("mtp-text-field"), "Escape");
    expect([value("t"), box("mtp-text-field").value]).toEqual(["a", "a"]);
  });

  it("the arrow keys change no number while the box holds text that is not committed", () => {
    const { value } = open("(int n 3) (number-field f n)", "mtp-number-field f");
    typeInto(box("mtp-number-field"), "45");
    key(box("mtp-number-field"), "ArrowUp");
    expect([value("n"), box("mtp-number-field").value]).toEqual([3, "45"]);
  });
});

describe("rule thumb-moves", () => {
  function track(name: string) {
    const t = input(name, "track");
    // The thumb is 16 pixels wide, so its middle goes from 8 to 108.
    place(t, 0, 0, 116, 24);
    return t;
  }

  it("a press on the track goes to the nearest value, and each motion moves the thumb again", () => {
    const { value } = open("(real a 0) (slider s a (from 0) (to 10) (step 2))", "mtp-slider s");
    const t = track("mtp-slider");
    pointer(t, "pointerdown", 41, 5);
    expect(value("a")).toBe(4);
    pointer(t, "pointermove", 86, 5);
    pass(0.05);
    expect(value("a")).toBe(8);
    pointer(t, "pointerup", 86, 5);
  });

  it("a key step is the step, 1 for an int, or a hundredth of the track for a real", () => {
    const step = (s: string) => {
      const { value } = open(s, "mtp-slider s");
      key(input("mtp-slider", "thumb"), "ArrowRight");
      return value("a");
    };
    expect(step("(real a 0) (slider s a (from 0) (to 10) (step 2.5))")).toBe(2.5);
    expect(step("(int a 0) (slider s a (from 0) (to 1000))")).toBe(1);
    expect(step("(real a 0) (slider s a (from 0) (to 50))")).toBe(0.5);
  });

  it("a move that leaves the thumb where it is writes nothing", () => {
    const { value } = open("(real a 10) (button go (in-order (move none (duration 0.5)) (move a (to 0) (duration 1)))) (slider s a (from 0) (to 10))", "mtp-button go", "mtp-slider s");
    click("go");
    pass(0.1);
    key(input("mtp-slider", "thumb"), "End");
    pass(2);
    // A write would have made the slider the owner for an instant only, and the movement goes on.
    expect(value("a")).toBe(0);
  });
});
