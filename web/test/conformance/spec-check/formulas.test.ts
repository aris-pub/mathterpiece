import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { compile } from "../compile.ts";
import { page } from "../controls/shared.ts";

describe("rule term-box", () => {
  it("has the padding, the radius and the outline of the term, in one unit of length", () => {
    const model = page(
      '<mtp-display model="m" name="d"></mtp-display>',
      compile(
        "(formula f $'\\term{a}{x}' (term a (padding 4) (rounding 2) (outline #'blue') (outline-width 3))) (display d f)",
      ),
    );
    const rt = runtimeOf(model)!;
    const box = document.querySelector(".mtp-term-a > rect.mtp-term-box")!;
    const of = (name: string) => Number(box.getAttribute(name));
    // happy-dom lays no text out, so the box is the padding alone, on both sides.
    const pixel = of("stroke-width") / 3;
    expect([of("width") / pixel, of("height") / pixel, of("rx") / pixel, of("x") / pixel]).toEqual([8, 8, 2, -4]);
    rt.write(rt.id("f.a"), "outline", null);
    expect(box.getAttribute("stroke")).toBe("none");
  });
});
