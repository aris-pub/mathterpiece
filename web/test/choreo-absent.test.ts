// A use of an animation with a shape declared T|none plays as the inline move does.
import { describe, expect, it } from "vitest";
import { Player } from "../src/player.ts";
import { load, played } from "./helpers.ts";

function run(show: boolean) {
  const rt = load("choreo-absent");
  rt.write(rt.id("show"), null, show);
  const inline = new Player(rt, played(rt, "inline"));
  const used = new Player(rt, played(rt, "used"));
  const opacity = (name: string) => rt.value(rt.id(name), "opacity");
  const seen: unknown[][] = [];
  for (const t of [0, 0.5, 1]) {
    inline.seek(t);
    used.seek(t);
    seen.push([opacity("a"), opacity("b")]);
  }
  rt.write(rt.id("show"), null, true);
  seen.push([opacity("a"), opacity("b")]);
  return seen;
}

describe("a use of a choreo given a shape that may not exist", () => {
  it("moves the shape as the inline move does while it exists", () => {
    expect(run(true)).toEqual([
      [1, 1],
      [0.5, 0.5],
      [0, 0],
      [0, 0],
    ]);
  });

  // docs/spec/time.md, rule absent-target.
  it("writes nothing to a shape that does not exist, as the inline move does", () => {
    expect(run(false)).toEqual([
      [null, null],
      [null, null],
      [null, null],
      [1, 1],
    ]);
  });
});
