// Conformance tests of the rules play-rest, step-states, play-pause, play-button, play-bars,
// play-scrub, stepper-inputs, step-count and play-labels (docs/spec/time.md).
import { describe, expect, it } from "vitest";
import { all, el, input, open, pass, pointer } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const THREE = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)) (move k (to 3) (duration 1)))";
const near = (v: unknown) => Math.round((v as number) * 100) / 100;

/** A play or a stepper p over k and j, whose bars are 100 pixels wide, one after another. */
function figure(form: string, more = "") {
  const tag = form.startsWith("(stepper") ? "mtp-stepper" : "mtp-play";
  const o = open(`(real k 0) (real j 0) ${more} ${form}`, `${tag} p`);
  const bars = all(`${tag} [data-mtp-input^=bar-]`);
  bars.forEach((b, i) => place(b, 100 * i, 0, 100, 10));
  const step = () => Number(el(tag).getAttribute("data-mtp-step"));
  const track = () => el("mtp-play [role=slider]");
  return {
    ...o,
    step,
    k: () => near(o.value("k")),
    playing: () => el(tag).hasAttribute("data-mtp-playing"),
    click: (name: string) => input(tag, name).click(),
    /** A press at one place of the bars, a motion through others, and the release at the last. */
    drag: (xs: number[], type = "mouse", up = true) => {
      pointer(track(), "pointerdown", xs[0]!, 5, { pointerType: type });
      for (const x of xs.slice(1)) pointer(track(), "pointermove", x, 5, { pointerType: type });
      if (up) pointer(track(), "pointerup", xs.at(-1)!, 5, { pointerType: type });
    },
    cancel: () => pointer(track(), "pointercancel", 0, 5),
  };
}

describe("rule step-states", () => {
  it("state k holds the to of the last movement to start in the steps 1 to k, on each container", () => {
    const f = figure("(stepper p (in-order (at-once (move k (to 1) (duration 1)) (move j (to 5) (duration 1))) (move k (to 2) (duration 1)) (move j (to 6) (duration 1))))");
    f.write("k", 9);
    f.write("j", 9);
    f.click("dot-3");
    expect([f.value("k"), f.value("j")]).toEqual([2, 5]);
  });

  it("state 0 holds the to of a jump that comes at the same instant as another movement of step 1", () => {
    const f = figure("(play p (in-order (move k (from 4) (to 1) (duration 1)) (move k (to 2) (duration 1))))");
    f.write("k", 9);
    f.click("button");
    expect(f.k()).toBe(4);
  });

  it("state 0 holds nothing for a container with no such jump", () => {
    const f = figure(`(play p ${THREE})`);
    f.write("k", 9);
    f.click("button");
    expect(f.k()).toBe(9);
  });

  it("state 0 holds nothing for a jump that is followed by another movement at a later instant", () => {
    const f = figure(
      "(stepper p (in-order (with-lag (move k (to 4) (duration 0)) (move j (to 1) (duration 1)) (move k (to 2) (duration 1) (lag 1))) (move k (to 3) (duration 1))))",
    );
    f.click("dot-1");
    pass(2.5);
    expect(f.k()).toBe(2);
    f.write("k", 9);
    f.click("back");
    expect([f.step(), f.k()]).toEqual([0, 9]);
  });

  it("a to is evaluated when the state is set", () => {
    const f = figure("(stepper p (in-order (move k (to j) (duration 1)) (move k (to 2) (duration 1))))");
    f.write("j", 7);
    f.click("dot-2");
    expect(f.k()).toBe(7);
  });
});

describe("rule play-rest", () => {
  it("a time between the steps, which is part of the step before it", () => {
    const f = figure(`(play p ${THREE} (rest 2))`);
    f.click("button");
    pass(2);
    expect([f.k(), f.step(), f.playing()]).toEqual([1, 1, true]);
    pass(1.5);
    expect([f.k(), f.step()]).toEqual([1.5, 2]);
    // The last step has no rest after it: 1 + 2 + 1 + 2 + 1 seconds.
    pass(3.6);
    expect([f.k(), f.playing()]).toEqual([3, false]);
  });
});

describe("rules play-pause and play-button", () => {
  it("pauses a play that plays, which then writes nothing, and resumes it from that time", () => {
    const f = figure(`(play p ${THREE})`);
    f.click("button");
    pass(1.5);
    f.click("button");
    expect([f.k(), f.playing()]).toEqual([1.5, false]);
    pass(3);
    expect([f.k(), f.step()]).toEqual([1.5, 2]);
    f.click("button");
    pass(0.25);
    expect([f.k(), f.playing()]).toEqual([1.75, true]);
  });

  it("a write of another writer to what the play moves ends the pause, and the play with it", () => {
    const f = figure(`(play p ${THREE})`, "(button b (jump k 9)) (button c (jump j 9))");
    const press = (name: string) => {
      const b = document.createElement("mtp-button");
      b.setAttribute("model", "m");
      b.setAttribute("name", name);
      document.body.append(b);
      (b.querySelector("[data-mtp-input=button]") as HTMLElement).click();
      pass(0.05);
    };
    f.click("button");
    pass(1.5);
    f.click("button");
    press("c");
    expect(f.step()).toBe(2);
    press("b");
    expect([f.k(), f.step()]).toEqual([9, 0]);
    f.click("button");
    pass(0.5);
    // The play has started again, from step 1.
    expect(f.step()).toBe(1);
  });

  it("at step k below N, sets state k and goes on from step k + 1", () => {
    const f = figure(`(play p ${THREE})`);
    f.write("k", 1);
    expect(f.step()).toBe(1);
    f.click("button");
    pass(0.5);
    expect([f.k(), f.step()]).toEqual([1.5, 2]);
  });

  it("at step N, sets state 0 and starts again", () => {
    const f = figure("(play p (in-order (move k (from 0) (to 1) (duration 1)) (move k (to 2) (duration 1))))");
    f.write("k", 2);
    f.click("button");
    expect(f.k()).toBe(0);
    pass(0.5);
    expect([f.k(), f.step()]).toEqual([0.5, 1]);
  });
});

describe("rule play-bars", () => {
  it("a tap on bar i sets state i - 1 and plays from step i", () => {
    const f = figure(`(play p ${THREE} (buttons true))`);
    f.drag([250]);
    expect(f.k()).toBe(2);
    pass(0.5);
    expect([f.k(), f.step(), f.playing()]).toEqual([2.5, 3, true]);
  });

  it("a tap on the one bar starts from the start", () => {
    const f = figure(`(play p ${THREE})`);
    f.write("k", 2);
    f.drag([90]);
    pass(0.5);
    expect(f.step()).toBe(1);
  });

  it.each<[string, number, boolean]>([
    ["mouse", 3, true],
    ["mouse", 4, false],
    ["touch", 7, true],
    ["touch", 8, false],
    ["pen", 7, true],
    ["pen", 8, false],
  ])("for a %s, a motion of %s pixels: a tap is %s", (type, d, tap) => {
    const f = figure(`(play p ${THREE} (buttons true))`);
    f.drag([150, 150 + d], type);
    expect(f.playing()).toBe(tap);
  });

  it("a press pauses a play that plays, which resumes when the browser cancels the press", () => {
    const f = figure(`(play p ${THREE})`);
    f.click("button");
    pass(0.5);
    f.drag([50], "mouse", false);
    pass(1);
    expect([f.k(), f.playing()]).toEqual([0.5, false]);
    f.cancel();
    pass(0.25);
    expect([f.k(), f.playing()]).toEqual([0.75, true]);
  });
});

describe("rule play-scrub", () => {
  it("bar i stands for the time of step i, without its rest", () => {
    const f = figure(`(play p ${THREE} (buttons true) (rest 5))`);
    f.drag([20, 150], "mouse", false);
    expect([f.k(), f.step()]).toEqual([1.5, 2]);
    pass(2);
    // Only the motions of the pointer change the time.
    expect(f.k()).toBe(1.5);
    f.drag([150, 275]);
    expect([f.k(), f.step(), f.playing()]).toEqual([2.75, 3, false]);
    f.click("button");
    pass(0.1);
    expect(f.k()).toBe(2.85);
  });

  it("the one bar stands for the whole time", () => {
    const f = figure(`(play p ${THREE})`);
    f.drag([0, 50]);
    expect([f.k(), f.step()]).toEqual([1.5, 2]);
  });

  it("the bar nearest to the pointer, when the pointer is over none", () => {
    const f = figure(`(play p ${THREE} (buttons true))`);
    f.drag([150, 900]);
    expect(f.k()).toBe(3);
  });
});

describe("rule stepper-inputs", () => {
  it("dot-i sets state i - 1 and plays step i alone", () => {
    const f = figure(`(stepper p ${THREE})`);
    f.click("dot-2");
    expect(f.k()).toBe(1);
    pass(3);
    expect([f.k(), f.step(), f.playing()]).toEqual([2, 2, false]);
  });

  it("no movement of a later step starts, not even a jump at that same time", () => {
    const f = figure("(stepper p (in-order (move k (to 1) (duration 1)) (jump j 5) (move k (to 2) (duration 1))))");
    f.click("dot-1");
    pass(2);
    expect([f.k(), f.value("j")]).toEqual([1, 0]);
  });

  it("next, and nothing at the last step", () => {
    const f = figure(`(stepper p ${THREE})`);
    f.click("next");
    pass(1.1);
    f.click("next");
    pass(1.1);
    expect([f.k(), f.step()]).toEqual([2, 2]);
    f.write("k", 3);
    f.click("next");
    pass(1.1);
    expect([f.k(), f.step()]).toEqual([3, 3]);
  });

  it("back plays step k again, and step k - 1 within 300 ms of its start", () => {
    const f = figure(`(stepper p ${THREE})`);
    f.write("k", 3);
    f.click("back");
    expect(f.k()).toBe(2);
    pass(0.2);
    f.click("back");
    expect(f.k()).toBe(1);
    pass(1.1);
    expect([f.k(), f.step()]).toEqual([2, 2]);
  });

  it("back does nothing at step 0", () => {
    const f = figure(`(stepper p ${THREE})`);
    f.click("back");
    pass(1.1);
    expect([f.k(), f.step()]).toEqual([0, 0]);
  });
});

describe("rules step-count and play-labels", () => {
  // The text that is shown, without the hidden texts that keep room for the others.
  const count = (tag: string) => {
    const copy = el(tag).cloneNode(true) as HTMLElement;
    for (const e of copy.querySelectorAll(".mtp-count-room")) e.remove();
    return copy.textContent!.match(/[0-9–] \/ [0-9].*/)?.[0].trim() ?? null;
  };

  it.each<[string, string, string | null, string | null]>([
    ["mtp-stepper", `(stepper p ${THREE})`, "– / 3", "2 / 3"],
    ["mtp-play", `(play p ${THREE} (buttons true))`, "– / 3", "2 / 3"],
    ["mtp-play", `(play p ${THREE})`, null, null],
    ["mtp-play", `(play p ${THREE} (buttons true) (labels 'one' 'two' 'three' 'four'))`, "– / 3", "2 / 3 · two"],
    ["mtp-play", `(play p ${THREE} (buttons true) (labels 'one'))`, "– / 3", "2 / 3"],
  ])("%s: %s", (tag, form, before, after) => {
    const f = figure(form);
    expect(count(tag)).toBe(before);
    f.write("k", 2);
    expect(count(tag)).toBe(after);
  });
});
