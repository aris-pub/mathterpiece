// Colormaps (docs/spec/evaluation.md, rule colormaps): a colormap reads its colors while drawing.
import { describe, expect, it } from "vitest";
import { paintCss } from "../src/svg.ts";
import { load } from "./helpers.ts";

describe("a colormap", () => {
  it("mixes its colors", () => {
    const rt = load("colormap");
    expect(paintCss(rt, rt.id("c"), "fill")).toBe("#4040a0ff");
  });

  it("follows the value it is given", () => {
    const rt = load("colormap");
    rt.write(rt.id("t"), null, 0.75);
    expect(rt.value(rt.id("navy"), null)).toBe("#000080ff");
    expect(paintCss(rt, rt.id("c"), "fill")).toBe("#bfbfdfff");
  });
});
