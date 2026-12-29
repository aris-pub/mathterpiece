// Conformance tests of the size of a font (docs/spec/scene.md, rule font-parts).
import { FileRuntime } from "../../file-runtime.ts";
import { describe, expect, it } from "vitest";
import { corruptProblem } from "../../../src/corrupt.ts";
import { Runtime } from "../../../src/runtime.ts";
import { draw } from "../../../src/svg.ts";
import { compile, live } from "../compile.ts";
import { page } from "../controls/shared.ts";

const FONTS = "(font one (size 1)) (font around (size none)) (font big (size 40) (weight 700)) ";

describe("rule font-parts: the size of a font", () => {
  it("draws a text whose size is none at the size of the text around the canvas", () => {
    const rt = new FileRuntime(compile(`${FONTS}(scene s (text a 'a' (face one)) (text b 'b' (face around))) (canvas v s)`));
    const svg = draw(rt, rt.id("v"));
    const [a, b] = [...svg.querySelectorAll("text")];
    expect(b!.getAttribute("font-size")).toBe(`${a!.getAttribute("font-size")}em`);
  });

  it("follows a size that reads a free variable", () => {
    const source = `(real s 12) (font f (size s)) (scene sc (text a 'a' (face f)) (text b 'b' (face (font_ (size s))))) (canvas v sc)`;
    expect(corruptProblem(compile(source))).toBe(null);
    const rt = new FileRuntime(compile(source));
    const sizes = () => [...draw(rt, rt.id("v")).querySelectorAll("text")].map((x) => x.getAttribute("font-size"));
    const before = sizes();
    expect(before[0]).toBe(before[1]);
    rt.write(rt.id("s"), null, 24);
    const after = sizes();
    expect(after[0]).toBe(after[1]);
    expect(Number(after[0])).toBeCloseTo(2 * Number(before[0]));
  });

  it("keeps a const size and follows a family that reads a free variable", () => {
    const source = `(real s 12) (string fam 'serif') (font f (size const@s) (family fam))`;
    expect(corruptProblem(compile(source))).toBe(null);
    const [rt, v] = live(source);
    const font = () => ["family", "style", "weight", "size"].map((part) => v("f", part));
    expect(font()).toEqual(["serif", "normal", 400, 12]);
    rt.write(rt.id("s"), null, 30);
    rt.write(rt.id("fam"), null, "mono");
    expect(font()).toEqual(["mono", "normal", 400, 12]);
  });

  it("is none where a size that reads a free variable is below 0", () => {
    const [rt, v] = live(`(real s 12) (font f (size s))`);
    rt.write(rt.id("s"), null, -3);
    expect(v("f", "size")).toBe(null);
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
