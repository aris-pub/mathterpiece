// Conformance tests of the size of a font (docs/spec/scene.md, rule font-parts).
import { describe, expect, it } from "vitest";
import { Runtime } from "../../../src/runtime.ts";
import { draw } from "../../../src/svg.ts";
import { compile } from "../compile.ts";
import { page } from "../controls/shared.ts";

const FONTS = "(font one (size 1)) (font around (size none)) (font big (size 40) (weight 700)) ";

describe("rule font-parts: the size of a font", () => {
  it("draws a text whose size is none at the size of the text around the canvas", () => {
    const rt = new Runtime(compile(`${FONTS}(scene s (text a 'a' (face one)) (text b 'b' (face around))) (canvas v s)`));
    const svg = draw(rt, rt.id("v"));
    const [a, b] = [...svg.querySelectorAll("text")];
    expect(b!.getAttribute("font-size")).toBe(`${a!.getAttribute("font-size")}em`);
  });

  it("draws a readout at the size of its font, or of the text around it when the size is none", () => {
    const doc = compile(`${FONTS}(real x 1) (readout r 'x' (font big)) (readout q 'x' (font around)) (readout p 'x')`);
    page(`<mtp-readout model="m" name="r"></mtp-readout><mtp-readout model="m" name="q"></mtp-readout><mtp-readout model="m" name="p"></mtp-readout>`, doc);
    const [r, q, p] = [...document.querySelectorAll("mtp-readout")] as HTMLElement[];
    expect(r!.style.getPropertyValue("font-size")).toBe("40px");
    expect(r!.style.getPropertyValue("font-weight")).toBe("var(--mtp-big-weight, 700)");
    expect(q!.style.getPropertyValue("font-size")).toBe("");
    expect(p!.style.getPropertyValue("font-size")).toBe("");
  });
});
