// Conformance tests of the rules canvas-fit, canvas-fit-shapes, canvas-fit-texts and
// canvas-fit-empty (docs/spec/page-interface.md). test/browser/fit.test.ts measures texts.
import { describe, expect, it } from "vitest";
import { all, open } from "../accessibility/shared.ts";

/** The box that a canvas with the items given draws: its left, its bottom, its width, its height. */
function box(scene: string, items = "s"): number[] {
  open(`${scene} (canvas v ${items})`, "mtp-canvas v");
  const [x, y, w, h] = all("mtp-canvas svg")[0]!.getAttribute("viewBox")!.split(" ").map(Number);
  return [x!, -y! - h!, w!, h!].map((n) => Math.round(n * 1e6) / 1e6 + 0);
}

const DISK = "(circle c (pos [3 1]) (r 5) (stroke none))";
describe("rule canvas-fit", () => {
  it("the box around the shapes, with a margin of 5% of its larger side", () => {
    expect(box(`(scene s ${DISK} (rect r (pos [18 1]) (width 20) (height 2) (stroke none)))`)).toEqual([-3.5, -5.5, 33, 13]);
  });

  it("is kept when the shapes change, in a copy that has a size", () => {
    Object.defineProperty(SVGElement.prototype, "clientWidth", { configurable: true, value: 200 });
    document.head.innerHTML = "<style>mtp-canvas svg { width: 200px }</style>";
    const { write } = open(`(real k 1) (scene s (circle c (x k) (r 1) (stroke none))) (canvas v s)`, "mtp-canvas v");
    const before = all("mtp-canvas svg")[0]!.getAttribute("viewBox");
    write("k", 50);
    expect(all("mtp-canvas svg")[0]!.getAttribute("viewBox")).toBe(before);
    Reflect.deleteProperty(SVGElement.prototype, "clientWidth");
    document.head.innerHTML = "";
  });
});

describe("rule canvas-fit-shapes", () => {
  const ALONE = [-2.5, -4.5, 11, 11];

  it("the shapes that are in the canvas, whatever their fill and their opacity", () => {
    expect(box(`(scene s ${DISK})`)).toEqual(ALONE);
    expect(box("(scene s (circle c (pos [3 1]) (r 5) (stroke none) (fill none) (opacity 0)))")).toEqual(ALONE);
    expect(box(`(bool on false) (scene s ${DISK} (circle|none far (x 90)) (exists-when far on))`)).toEqual(ALONE);
    expect(box(`(scene s ${DISK} (circle far (x 90)))`, "c")).toEqual(ALONE);
  });

  it("after the frame of every group, and before that of the scene", () => {
    expect(box("(scene s (group g (shift-x 3) (scale-x 5) (scale-y 5) (circle c (pos [0 0.2]) (r 1) (stroke none))))")).toEqual(ALONE);
    // The box is that of the scene before its frame, and the view box of the SVG is that box moved by
    // the frame. A box worked out after a rotation of 45 degrees would have sides of 11.
    expect(box(`(scene s (shift-x 90) ${DISK})`)).toEqual([87.5, -4.5, 11, 11]);
    const side = 11 * Math.SQRT2;
    expect(box(`(scene s (rotate 45) ${DISK})`)[2]).toBeCloseTo(side, 4);
  });

  it("a group with a clip counts by the part inside the box of the clip", () => {
    expect(box("(scene s (group g (clip (circle_ (pos [3 1]) (r 5))) (circle c (pos [3 1]) (r 50) (stroke none))))")).toEqual(ALONE);
  });

  it("a group of fixed size counts as one point", () => {
    expect(box(`(scene s ${DISK} (group g (fixed-size true) (shift [3 1]) (circle_ (r 500))))`)).toEqual(ALONE);
  });
});

describe("rule canvas-fit-texts", () => {
  it("a text counts as its position in a copy that has no size on screen", () => {
    expect(box("(scene s (text_ 'a long text' (pos [0 0])) (text_ 'b' (pos [10 0])))")).toEqual([-0.5, -0.5, 11, 1]);
  });
});

describe("rule canvas-fit-empty", () => {
  it("the square of side 20 around a point", () => {
    expect(box("(scene s (circle c (pos [3 1]) (r 0) (stroke none)))")).toEqual([-7, -9, 20, 20]);
  });

  it("the square from -10 to 10 when no shape counts", () => {
    expect(box("(scene s (circle c))", "(when false c)")).toEqual([-10, -10, 20, 20]);
  });
});
