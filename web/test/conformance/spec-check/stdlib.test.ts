import { describe, expect, it } from "vitest";
import { type MtpModel, runtimeOf } from "../../../src/elements.ts";
import { open } from "../accessibility/shared.ts";

/** How far the arc of a mark turns counterclockwise, in degrees. */
function turned(from: number, to: number): number {
  const shape = `(angle-mark_ (from ${from}) (to ${to}) (r 20))`;
  const { model } = open(
    `(import marks angle-mark) (scene s ${shape}) (canvas v (x -10) (y -10) (width 20) (height 20) s)`,
    "mtp-canvas v",
  );
  const rt = runtimeOf(model as MtpModel)!;
  const arc = rt.objects.findIndex((o) => o.kind === "arc");
  expect(rt.exists(arc)).toBe(true);
  return (rt.value(arc, "to") as number) - (rt.value(arc, "from") as number);
}

describe("rule marks-shapes: the arc of an angle-mark is counterclockwise from from to to", () => {
  it("up to a larger angle", () => {
    expect(turned(10, 70)).toBe(60);
  });

  it.fails("FAULT values-40: past 0 degrees, the arc goes clockwise the long way round", () => {
    expect(turned(350, 10)).toBe(20);
  });

  it.fails("FAULT values-40: down to a smaller angle, the arc goes clockwise", () => {
    expect(turned(90, 0)).toBe(270);
  });
});
