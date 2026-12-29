// A drag of the bars of a play that goes back and forth, worked out by hand from docs/spec/time.md.
import { describe, expect, it } from "vitest";
import { all, el, input, open, pass, pointer } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const near = (v: unknown) => Math.round((v as number) * 1e6) / 1e6;
const TWO = "(in-order (move k (to 1) (duration 1)) (move k (to 3) (duration 1)))";

/** A play p over k and j whose bars are 100 pixels wide, one after another, and some buttons. */
function figure(form: string, more = "") {
  const buttons = [...more.matchAll(/\(button (\w+)/g)].map((m) => `mtp-button ${m[1]}`);
  const o = open(`(real k 0) (real j 0) ${more} ${form}`, "mtp-play p", ...buttons);
  all("mtp-play [data-mtp-input^=bar-]").forEach((b, i) => place(b, 100 * i, 0, 100, 10));
  const at = (type: string) => (x: number) => pointer(el("mtp-play [role=slider]"), type, x, 5, { pointerType: "mouse" });
  return {
    k: () => near(o.value("k")),
    j: () => near(o.value("j")),
    step: () => Number(el("mtp-play").getAttribute("data-mtp-step")),
    down: at("pointerdown"),
    move: at("pointermove"),
    up: at("pointerup"),
    button: () => input("mtp-play", "button").click(),
    press: (name: string) => (el(`mtp-button[name="${name}"] button`) as HTMLButtonElement).click(),
  };
}

describe("rule play-scrub", () => {
  it("the one bar stands for the first round alone, and the release pauses the play there", () => {
    const f = figure("(play p (in-order (rounds 2) (move k (to 1) (duration 1)) (move k (to 0) (duration 1))))");
    f.down(10);
    f.move(25);
    expect([f.k(), f.step()]).toEqual([0.5, 1]);
    f.move(75);
    expect([f.k(), f.step()]).toEqual([0.5, 2]);
    f.up(75);
    f.button();
    // From 1.5 seconds, 1 second leads to the middle of step 1 of the second round.
    pass(1);
    expect([f.k(), f.step()]).toEqual([0.5, 1]);
  });

  it("the one bar holds the rest between two steps", () => {
    const f = figure("(play p (in-order (move k (to 1) (duration 1)) (move j (to 1) (duration 1))) (rest 0.5))");
    f.down(10);
    f.move(50);
    f.up(50);
    // The bar stands for 2.5 seconds, so its middle is in the rest, from 1 to 1.5 seconds.
    expect([f.k(), f.j(), f.step()]).toEqual([1, 0, 1]);
    f.button();
    pass(0.75);
    expect([f.j(), f.step()]).toEqual([0.5, 2]);
  });

  it("a release at the end leaves the play at its last step, and a press plays it from the start", () => {
    const f = figure(`(play p ${TWO})`);
    f.down(10);
    f.move(100);
    f.up(100);
    expect([f.k(), f.step()]).toEqual([3, 2]);
    f.button();
    pass(0.5);
    expect([f.k(), f.step()]).toEqual([2, 1]);
  });

  it("the drag has the priority 700, and a writer of a higher priority ends it", () => {
    const f = figure(`(play p ${TWO})`, "(button low (jump k 9)) (button high (jump k 8) (priority 800))");
    f.down(10);
    f.move(25);
    f.press("low");
    expect(f.k()).toBe(0.5);
    f.press("high");
    f.move(75);
    f.up(75);
    expect([f.k(), f.step()]).toEqual([8, 0]);
  });

  it("the way back over a step gives the value for the time under the pointer", () => {
    const f = figure(`(play p ${TWO})`);
    f.down(10);
    f.move(20);
    f.move(75);
    f.move(20);
    expect(f.k()).toBe(0.4);
  });

  it("the value at a time does not depend on the times that the drag passed before it", () => {
    // The same as the test before, without the first motion. k held 0 when the play was triggered.
    const f = figure(`(play p ${TWO})`);
    f.down(10);
    f.move(75);
    expect(f.k()).toBe(2);
    f.move(20);
    expect(f.k()).toBe(0.4);
  });

  it.each<[string, string, string, (number | number[])[]]>([
    ["a point and one coordinate of it", "(point q [0 0])", "(move q.x (to 1) (duration 1)) (move q (to [3 4]) (duration 1))", [[2, 2], [0.4, 0]]],
    ["an item of a list and the list", "(list[real] q {0 0})", "(move q[0] (to 1) (duration 1)) (move q (to {3 4}) (duration 1))", [[2, 2], [0.4, 0]]],
  ])("%s", (_, declared, steps, [late, early]) => {
    const o = open(`${declared} (play p (in-order ${steps}))`, "mtp-play p");
    place(input("mtp-play", "bar-1"), 0, 0, 100, 10);
    const at = (type: string, x: number) => pointer(el("mtp-play [role=slider]"), type, x, 5, { pointerType: "mouse" });
    at("pointerdown", 10);
    at("pointermove", 75);
    expect(o.value("q")).toEqual(late);
    at("pointermove", 20);
    expect(o.value("q")).toEqual(early);
  });
});
