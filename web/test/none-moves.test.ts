// A move to or from none (docs/spec/time.md, rule none-ends). A move with a duration does not
// start or end at none, so a target leaves none with a from and goes to none with a jump.
import { describe, expect, it } from "vitest";
import { Player } from "../src/player.ts";
import { along, noneEnds } from "../src/transitions.ts";
import { load } from "./helpers.ts";

function setup(animation: string) {
  const rt = load("none-moves");
  // An animation declaration is a template, so each is reached through a button that plays it.
  return { p: new Player(rt, rt.objects[rt.id(`run-${animation}`)]!.animation!), v: (name: string) => rt.value(rt.id(name), null) };
}

describe("a move to or from none", () => {
  it("moves and then jumps to none", () => {
    const { p, v } = setup("gone");
    p.seek(0.5);
    expect(v("m")).toBe(1);
    p.seek(1);
    expect(v("m")).toBeNull();
  });

  it("starts from its from when the target is none", () => {
    const { p, v } = setup("back");
    p.seek(0);
    expect(v("m")).toBe(0);
    p.seek(0.5);
    expect(v("m")).toBe(1.5);
  });

  it("takes a string to none with a jump", () => {
    const { p, v } = setup("hide");
    p.seek(0);
    expect(v("shown")).toBeNull();
  });
});

// The compiler rejects these moves, so only a file that breaks the rule reaches this code.
describe("a move that the compiler would reject", () => {
  it("jumps from none to its end at the start", () => {
    const [kind, u] = noneEnds(null, 3, "linear", 0.5, "number");
    expect(along(null, 3, u, kind)).toBe(3);
  });

  it("keeps an item of a list that is none at either end as none", () => {
    expect(along([null, 1], [2, 3], 0.5, "list")).toEqual([null, 2]);
  });
});
