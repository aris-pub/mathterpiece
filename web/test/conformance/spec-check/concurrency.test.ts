// Writers that the reader holds, and one writer with two copies on the page, worked out by hand from
// docs/spec/concurrency.md.
import { describe, expect, it } from "vitest";
import { all, el, input, key, open, pass, pointer } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const near = (v: unknown) => Math.round((v as number) * 1e6) / 1e6;
const press = (name: string) => (el(`mtp-button[name="${name}"] button`) as HTMLButtonElement).click();

/** A slider s on k from 0 to 10, 10 pixels a unit, and buttons of the priorities 699 and 701. */
function slider(more = "") {
  const buttons = "(button low (jump k -6) (priority 699)) (button high (jump k -5) (priority 701))";
  const o = open(`(real k 0) (slider s k (from 0) (to 10) (step 1) ${more}) ${buttons}`, "mtp-slider s", "mtp-button low", "mtp-button high");
  const track = input("mtp-slider", "track");
  place(track, 0, 0, 116, 24);
  const at = (type: string) => (v: number) => pointer(track, type, 8 + 10 * v, 5);
  return { k: () => near(o.value("k")), down: at("pointerdown"), move: at("pointermove"), up: at("pointerup") };
}

describe("rule default-priorities: a slider that the reader holds", () => {
  it("rejects a write of the priority 699, and is ended by one of the priority 701", () => {
    const s = slider();
    s.down(5);
    press("low");
    expect(s.k()).toBe(5);
    s.move(6);
    press("high");
    s.move(8);
    expect(s.k()).toBe(-5);
  });

  it("keeps the priority that its source writes", () => {
    const s = slider("(priority 500)");
    s.down(5);
    press("low");
    s.move(8);
    expect(s.k()).toBe(-6);
  });

  it("owns nothing after an arrow key, which is no gesture", () => {
    const s = slider();
    key(input("mtp-slider", "thumb"), "ArrowRight");
    expect(s.k()).toBe(1);
    press("low");
    expect(s.k()).toBe(-6);
  });
});

describe("rule cancelled-writers: a writer with two copies that is triggered again", () => {
  const LATER = "(in-order (wait 1) (move k (to 1) (duration 1)))";

  it("an on-click starts a new effect, and the old one writes no more", () => {
    const o = open(`(real k 0) (scene s (circle c)) (canvas v s (on-click c ${LATER}))`, "mtp-canvas v", "mtp-canvas v");
    const click = (c: Element) => {
      pointer(c, "pointerdown", 0, 0);
      pointer(c, "pointerup", 0, 0);
    };
    const [first, second] = all("mtp-canvas circle");
    click(first!);
    pass(1.5);
    click(second!);
    pass(0.5);
    expect(near(o.value("k"))).toBe(0.5);
  });

  it("a button starts a new effect, and the old one writes no more", () => {
    const o = open(`(real k 0) (button b ${LATER})`, "mtp-button b", "mtp-button b");
    const [first, second] = all("mtp-button button") as HTMLButtonElement[];
    first!.click();
    pass(1.5);
    second!.click();
    pass(0.5);
    // The new effect moves k only after 1 second.
    expect(near(o.value("k"))).toBe(0.5);
  });

  it("a play and a stepper start a new effect, and the first copy no longer plays", () => {
    for (const head of ["play", "stepper"]) {
      const o = open(`(real k 0) (${head} p (in-order ${LATER} (wait 1)))`, `mtp-${head} p`, `mtp-${head} p`);
      const name = head === "play" ? "button" : "dot-1";
      const [first, second] = all(`mtp-${head} [data-mtp-input="${name}"]`);
      const playing = () => all(`mtp-${head}`).map((e) => e.hasAttribute("data-mtp-playing"));
      first!.click();
      pass(1.5);
      expect(playing()).toEqual([true, false]);
      second!.click();
      pass(0.5);
      expect([near(o.value("k")), playing()]).toEqual([0.5, [false, true]]);
    }
  });
});
