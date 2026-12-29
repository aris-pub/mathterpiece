// Conformance tests of the rule play-button (docs/spec/time.md), for a play and a stepper with several
// copies on one page: they are one play and one stepper.
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { all, open, pass } from "../accessibility/shared.ts";
import { place, pointer } from "../controls/shared.ts";

const STEPS = "(real k 0) (play p (in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1))) (buttons true)) (slider s k (from 0) (to 9))";
const two = (source = STEPS, tag = "mtp-play") => {
  const o = open(source, `${tag} p`, `${tag} p`);
  const copies = all(tag);
  const inputOf = (copy: number, name: string) => copies[copy]!.querySelector(`[data-mtp-input="${name}"]`) as HTMLElement;
  return {
    ...o,
    inputOf,
    press: (copy: number, name = "button") => inputOf(copy, name).click(),
    /** What each copy shows: its step, and whether it plays. */
    shown: () => copies.map((c) => [c.getAttribute("data-mtp-step"), c.hasAttribute("data-mtp-playing")]),
    bars: () => copies.map((c) => [...c.querySelectorAll<HTMLElement>(".mtp-bar")].map((b) => Number(b.style.getPropertyValue("--u")))),
    k: () => o.value("k") as number,
  };
};

describe("rule play-button: the copies of a play are one play", () => {
  it("a press on the second copy pauses what the first one plays, and both show it", () => {
    const f = two();
    f.press(0);
    pass(0.5);
    expect(f.shown()).toEqual([["1", true], ["1", true]]);
    f.press(1);
    const at = f.k();
    expect(f.shown()).toEqual([["1", false], ["1", false]]);
    pass(1);
    expect(f.k()).toBe(at);
    const [first, second] = f.bars();
    expect(second).toEqual(first);
    expect(first![0]).toBeGreaterThan(0.3);
  });

  it("a press on either copy then plays on from there", () => {
    const f = two();
    f.press(0);
    pass(0.5);
    f.press(1);
    f.press(0);
    expect(f.shown()).toEqual([["1", true], ["1", true]]);
    pass(0.3);
    expect(f.k()).toBeCloseTo(0.8, 1);
    pass(1.5);
    expect([f.k(), f.shown()]).toEqual([2, [["2", false], ["2", false]]]);
  });

  it("a tap on a bar of the second copy moves the play of the first", () => {
    const f = two();
    f.press(0);
    pass(0.5);
    const bar = f.inputOf(1, "bar-2");
    place(bar, 100, 0, 100, 10);
    place(f.inputOf(1, "bar-1"), 0, 0, 100, 10);
    pointer(bar, "pointerdown", 150, 5);
    pointer(bar, "pointerup", 150, 5);
    expect(f.shown()).toEqual([["2", true], ["2", true]]);
    pass(1.1);
    expect(f.k()).toBe(2);
  });

  it("a drag on one copy moves the bars of the other", () => {
    const f = two();
    place(f.inputOf(1, "bar-1"), 0, 0, 100, 10);
    place(f.inputOf(1, "bar-2"), 100, 0, 100, 10);
    const bar = f.inputOf(1, "bar-1");
    pointer(bar, "pointerdown", 10, 5);
    pointer(bar, "pointermove", 50, 5);
    expect([f.k(), f.bars()[0], f.bars()[1]]).toEqual([0.5, [0.5, 0], [0.5, 0]]);
    pointer(bar, "pointerup", 50, 5);
    expect(f.shown()).toEqual([["1", false], ["1", false]]);
    f.press(0);
    pass(0.3);
    expect(f.k()).toBeCloseTo(0.8, 1);
  });

  it("the play goes on when the copy that started it leaves the page", () => {
    const f = two();
    f.press(0);
    pass(0.5);
    all("mtp-play")[0]!.remove();
    pass(0.3);
    f.press(1);
    expect(f.k()).toBeCloseTo(0.8, 1);
    // A write of a slider ends the pause for the copy that is left.
    const rt = runtimeOf(f.model)!;
    expect(rt.value(rt.id("p"), "playing")).toBe(false);
    pass(0.5);
    expect(f.k()).toBeCloseTo(0.8, 1);
  });

  it("a copy placed later shows the play as it is", () => {
    const f = two();
    f.press(0);
    pass(0.5);
    const late = document.createElement("mtp-play");
    late.setAttribute("model", "m");
    late.setAttribute("name", "p");
    document.body.append(late);
    pass(0.05);
    expect([late.getAttribute("data-mtp-step"), late.hasAttribute("data-mtp-playing")]).toEqual(["1", true]);
    (late.querySelector('[data-mtp-input="button"]') as HTMLElement).click();
    expect(f.shown()).toEqual([["1", false], ["1", false]]);
  });

  it("the copies of a stepper show the same step while it plays, and share its dots", () => {
    const source = STEPS.replace("(play p", "(stepper p").replace(" (buttons true)", "");
    const f = two(source, "mtp-stepper");
    f.press(0, "dot-1");
    pass(0.5);
    expect(f.shown()).toEqual([["1", true], ["1", true]]);
    f.press(1, "next");
    expect(f.shown()).toEqual([["2", true], ["2", true]]);
    pass(1.1);
    expect([f.k(), f.shown()]).toEqual([2, [["2", false], ["2", false]]]);
  });
});
