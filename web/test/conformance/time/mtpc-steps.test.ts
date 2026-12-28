// Conformance tests of the rule mtpc-movements (docs/spec/compiled-format.md), for the if step: a
// movement whose test is known only while drawing.
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { live } from "../compile.ts";

const GO = "(real k 0) (real j 0) (bool t true) ";

/** The runtime of a source with a button z, and a player of the effect of z. */
function button(effect: string) {
  const [rt, v] = live(`${GO}(button z ${effect})`);
  const play = () => new Player(rt, rt.objects[rt.id("z")]!.animation!);
  return { rt, v, play };
}

describe("rule mtpc-movements: an if", () => {
  it("runs the first step when its test is true, and the second when it is false", () => {
    const { rt, v, play } = button("(if t (move k (to 1) (duration 1)) (move j (to 2) (duration 1)))");
    play().seek(1);
    expect([v("k"), v("j")]).toEqual([1, 0]);
    rt.write(rt.id("t"), null, false);
    play().seek(1);
    expect([v("k"), v("j")]).toEqual([1, 2]);
  });

  it("writes nothing of the step that is not taken, even halfway through", () => {
    const { v, play } = button("(if t (move k (to 1) (duration 2)) (move j (to 2) (duration 2)))");
    play().seek(1);
    expect([v("k"), v("j")]).toEqual([0.5, 0]);
  });

  it("evaluates its test when it starts, after what the steps before it wrote", () => {
    const { v, play } = button("(in-order (jump t false) (if t (move k (to 1)) (move k (to 5))))");
    play().seek(0);
    expect(v("k")).toBe(5);
  });

  it("evaluates its test again in each round", () => {
    const { v, play } = button(
      "(at-once (rounds 2) (if t (move k (to 1) (duration 1)) (move k (to 10) (duration 1))) (jump t false))",
    );
    const p = play();
    p.seek(0);
    p.seek(0.5);
    expect(v("k")).toBe(0.5);
    p.seek(1);
    expect(v("k")).toBe(1);
    p.seek(1.5);
    expect(v("k")).toBe(5.5);
    p.seek(2);
    expect(v("k")).toBe(10);
  });

  it("chooses again when the player goes back past its start", () => {
    const { rt, v, play } = button("(in-order (wait 1) (if t (move k (to 1) (duration 1)) (move j (to 1) (duration 1))))");
    const p = play();
    p.seek(2);
    expect([v("k"), v("j")]).toEqual([1, 0]);
    p.seek(0.5);
    expect([v("k"), v("j")]).toEqual([0, 0]);
    rt.write(rt.id("t"), null, false);
    p.seek(2);
    expect([v("k"), v("j")]).toEqual([0, 1]);
  });

  it("lasts as long as its steps", () => {
    const { play } = button("(in-order (if t (move k (to 1) (duration 1)) (move j (to 1) (duration 1))) (wait 2))");
    expect(play().duration).toBe(3);
  });
});
