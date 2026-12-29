// Colormaps (docs/spec/evaluation.md, rule colormaps): a colormap reads its colors while drawing.
import { describe, expect, it } from "vitest";
import { paintCss } from "../src/svg.ts";
import { load } from "./helpers.ts";

describe("a colormap", () => {
  it("mixes its colors", () => {
    const rt = load("colormap");
    expect(paintCss(rt, rt.id("c"), "fill")).toBe("color(srgb 0.25 0.25 0.6264705882352941 / 1)");
  });

  it("follows the value it is given", () => {
    const rt = load("colormap");
    rt.write(rt.id("t"), null, 0.75);
    expect(rt.value(rt.id("navy"), null)).toBe("#000080ff");
    expect(paintCss(rt, rt.id("c"), "fill")).toBe("color(srgb 0.75 0.75 0.8754901960784314 / 1)");
  });
});
