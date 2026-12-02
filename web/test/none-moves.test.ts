// A move to or from none (docs/spec/time.md, rule none-ends): anything but a color then writes its
// end from the start of the move.
import { describe, expect, it } from "vitest";
import { Player } from "../src/player.ts";
import { load } from "./helpers.ts";

function setup(animation: string) {
  const rt = load("none-moves");
  // An animation declaration is a template, so each is reached through a button that plays it.
  return { p: new Player(rt, rt.objects[rt.id(`run-${animation}`)]!.animation!), v: (name: string) => rt.value(rt.id(name), null) };
}

describe("a move to or from none", () => {
  it("jumps at the start of the move", () => {
    const { p, v } = setup("gone");
    p.seek(0);
    expect(v("m")).toBeNull();
    p.seek(0.5);
    expect(v("m")).toBeNull();
  });

  it("jumps from none to its end at the start", () => {
    const { p, v } = setup("back");
    p.seek(0);
    expect(v("m")).toBe(3);
  });

  it("takes a string to none as any string change", () => {
    const { p, v } = setup("hide");
    p.seek(0);
    expect(v("shown")).toBeNull();
  });
});
