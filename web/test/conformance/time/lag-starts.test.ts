// Conformance tests of the rules lag-starts, movement-defaults, group-rounds and start-order
// (docs/spec/time.md).
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { live } from "../compile.ts";

const VARS = "(real a 0) (real b 0) (real c 0) ";

/** The values of a, b and c at some times of a movement, from its start. */
function played(movement: string, ...times: number[]): unknown[][] {
  const [rt, v] = live(`${VARS}(button go ${movement})`);
  const player = new Player(rt, rt.objects[rt.id("go")]!.effect!);
  return times.map((t) => {
    player.seek(t);
    return ["a", "b", "c"].map((n) => Math.round((v(n) as number) * 1e9) / 1e9);
  });
}

function duration(movement: string): number {
  const [rt] = live(`${VARS}(button go ${movement})`);
  return new Player(rt, rt.objects[rt.id("go")]!.effect!).duration;
}

const TO = (n: string, more = "(duration 1)") => `(move ${n} (to 1) ${more})`;

describe("rule lag-starts", () => {
  it("each member of an in-order starts at the end of the one before it", () => {
    expect(played(`(in-order ${TO("a")} ${TO("b")})`, 0.5, 1, 1.5, 2)).toEqual([
      [0.5, 0, 0],
      [1, 0, 0],
      [1, 0.5, 0],
      [1, 1, 0],
    ]);
  });

  it("the members of an at-once start together", () => {
    expect(played(`(at-once ${TO("a")} ${TO("b", "(duration 2)")})`, 1)).toEqual([[1, 0.5, 0]]);
  });

  it("each member starts after a part of the duration of the member before it", () => {
    const group = `(with-lag (defaults (lag 0.25) (duration 1)) ${TO("a", "")} ${TO("b", "")} ${TO("c", "")})`;
    expect(played(group, 0.5, 0.75)).toEqual([
      [0.5, 0.25, 0],
      [0.75, 0.5, 0.25],
    ]);
    expect(duration(group)).toBe(1.5);
  });

  it("uses the lag written on a member", () => {
    expect(played(`(with-lag ${TO("a", "(duration 2)")} ${TO("b", "(duration 1) (lag 0.25)")})`, 1)).toEqual([[0.5, 0.5, 0]]);
    expect(played(`(in-order ${TO("a")} ${TO("b", "(duration 1) (lag 0)")})`, 0.5)).toEqual([[0.5, 0.5, 0]]);
  });

  it("a member whose lag is above 1 starts later than the end of the one before it", () => {
    expect(played(`(in-order ${TO("a")} ${TO("b", "(duration 1) (lag 1.5)")})`, 1.4, 2)).toEqual([
      [1, 0, 0],
      [1, 0.5, 0],
    ]);
  });

  it("the lag of the first member, and of a movement that is not a member, has no effect", () => {
    expect(played(`(in-order ${TO("a", "(duration 1) (lag 3)")} ${TO("b")})`, 0.5, 1.5)).toEqual([
      [0.5, 0, 0],
      [1, 0.5, 0],
    ]);
    expect(played(TO("a", "(duration 1) (lag 3)"), 0.5)).toEqual([[0.5, 0, 0]]);
  });

  const ENDLESS = "(in-order (rounds none) (move a (from 0) (to 1) (duration 1)))";

  it("a member after one that never ends starts with it when its lag is 0", () => {
    expect(played(`(with-lag ${ENDLESS} ${TO("b", "(duration 1) (lag 0)")})`, 0.5)).toEqual([[0.5, 0.5, 0]]);
  });

  it("a member after one that never ends never starts otherwise, and neither does the next", () => {
    expect(played(`(with-lag ${ENDLESS} ${TO("b", "(duration 1) (lag 0.5)")} ${TO("c", "(duration 1) (lag 0)")})`, 5.5)).toEqual([[0.5, 0, 0]]);
  });
});

describe("rule movement-defaults", () => {
  it("a movement with no duration writes its end at once", () => {
    expect(played("(move a (to 1))", 0)).toEqual([[1, 0, 0]]);
  });

  it("a member takes the duration and the ease of its group, unless it has its own", () => {
    const group = `(at-once (defaults (duration 2) (ease (fn t (* t t)))) ${TO("a", "")} ${TO("b", "(duration 1)")} ${TO("c", "(ease (fn t t))")})`;
    expect(played(group, 1)).toEqual([[0.25, 1, 0.5]]);
  });

  it("the defaults of a group do not apply inside a group that is its member", () => {
    expect(played(`(in-order (defaults (duration 2)) (at-once ${TO("a", "")}) ${TO("b", "")})`, 1)).toEqual([[1, 0.5, 0]]);
  });
});

describe("rule group-rounds", () => {
  it("plays the members again in each round", () => {
    const group = "(in-order (rounds 2) (move a (from 0) (to 1) (duration 1)) (move b (to (+ b 1))))";
    expect(played(group, 0.5, 1.5, 2)).toEqual([
      [0.5, 0, 0],
      [0.5, 1, 0],
      [1, 2, 0],
    ]);
  });
});

describe("rule start-order", () => {
  it("a movement that starts at the same time as an earlier member of an in-order reads what it wrote", () => {
    expect(played("(in-order (move a (to 5)) (move b (to a)))", 0)).toEqual([[5, 5, 0]]);
  });

  it("the members of an at-once read their ends before any of them writes", () => {
    expect(played("(in-order (move a (to 1)) (move b (to 2)) (at-once (move a (to b)) (move b (to a))))", 0)).toEqual([[2, 1, 0]]);
  });
});
