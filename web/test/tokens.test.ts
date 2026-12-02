// A font is a token that the page may restyle through CSS custom properties, and a color is not
// (docs/spec/page-interface.md, rule page-custom-properties).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";
import { draw, paintCss } from "../src/svg.ts";

describe("a color", () => {
  it("is painted as its value", () => {
    const rt = load("tokens");
    expect(paintCss(rt, rt.id("plain"), "fill")).toBe("#ff0000ff");
  });
});

describe("an imported font", () => {
  it("is restyled through its file's name", () => {
    const rt = load("imported");
    const svg = draw(rt, rt.id("v"));
    const t = svg.querySelector(`[data-mtp-id="${rt.id("t")}"]`) as SVGElement;
    expect(t.style.getPropertyValue("font-family")).toBe("var(--mtp-house-label-family, Georgia, serif)");
  });
});
