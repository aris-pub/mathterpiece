// Controls in a part of the page that CSS turns or scales (mtp-4hin.3).
import { beforeAll, describe, expect, it } from "vitest";
import { page } from "vitest/browser";
import { type MtpModel, define, runtimeOf } from "../../src/elements.ts";
import type { Runtime } from "../../src/runtime.ts";
import { doc } from "../helpers.ts";

define();

// The events here are made by the test, so the browser has no pointer to capture.
beforeAll(async () => {
  Element.prototype.setPointerCapture = () => {};
  // A press gives the thumb the focus, and the browser scrolls to a thumb that is not in view.
  await page.viewport(1400, 1400);
});

const frames = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

type Point = [number, number];

const center = (el: Element): Point => {
  const r = el.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2];
};

async function open(css: string, fixture: string, control: string): Promise<{ rt: Runtime; value: (name: string) => number; $: (selector: string) => HTMLElement }> {
  document.body.innerHTML = `<mtp-model id="m"></mtp-model><div style="position: absolute; left: 500px; top: 600px; width: 420px; ${css}">${control}</div>`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = doc(fixture);
  await frames();
  const rt = runtimeOf(model)!;
  return { rt, value: (name) => rt.value(rt.id(name), null) as number, $: (selector) => document.querySelector(selector) as HTMLElement };
}

const event = (el: EventTarget, type: string, [clientX, clientY]: Point) =>
  el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX, clientY, pointerId: 1, pointerType: "mouse", button: type === "pointermove" ? -1 : 0 }));

const PAGES = [
  ...[0, 30, 90, 180, 270].map((angle) => `transform: rotate(${angle}deg)`),
  "transform: scale(2)",
  "transform: scale(0.5)",
  "zoom: 2",
  "transform: scaleX(-1)",
  "transform: rotate(130deg) scale(1.5, 0.8)",
  "zoom: 1.5; transform: rotate(90deg)",
];

for (const css of PAGES) {
  describe(`with ${css}`, () => {
    // Where the thumb stands for a value, which is where a press must give that value.
    const thumbAt = (rt: Runtime, name: string, thumb: HTMLElement, v: number): Point => {
      const was = rt.value(rt.id(name), null);
      rt.write(rt.id(name), null, v);
      const at = center(thumb);
      rt.write(rt.id(name), null, was);
      return at;
    };

    it("a slider goes to the value under the pointer", async () => {
      const { rt, value, $ } = await open(css, "every-control", `<mtp-slider model="m" name="c-slider"></mtp-slider>`);
      const [first, second] = [7.7, 1.2].map((v) => thumbAt(rt, "a", $(".mtp-thumb"), v)) as [Point, Point];
      event($(".mtp-track"), "pointerdown", first);
      expect(value("a")).toBeCloseTo(7.7, 1);
      event(window, "pointermove", second);
      event(window, "pointerup", second);
      expect(value("a")).toBeCloseTo(1.2, 1);
    });

    it("a range slider moves the thumb that is nearer to the pointer", async () => {
      const { rt, value, $ } = await open(css, "every-control", `<mtp-range-slider model="m" name="c-range"></mtp-range-slider>`);
      const at = thumbAt(rt, "hi", $('[data-mtp-input="high"]'), 9.1);
      event($(".mtp-track"), "pointerdown", at);
      event(window, "pointerup", at);
      expect(value("lo")).toBe(2);
      expect(value("hi")).toBeCloseTo(9.1, 1);
    });

    it("a dial goes to the value under the pointer", async () => {
      const { rt, value, $ } = await open(css, "every-control", `<mtp-dial model="m" name="c-dial"></mtp-dial>`);
      const [first, second] = [100, 250].map((v) => thumbAt(rt, "t", $(".mtp-thumb"), v)) as [Point, Point];
      event($(".mtp-ring-hit"), "pointerdown", first);
      expect(Math.abs(value("t") - 100)).toBeLessThan(1);
      event(window, "pointermove", second);
      event(window, "pointerup", second);
      expect(Math.abs(value("t") - 250)).toBeLessThan(1);
    });

    // The first bar moves k from 0 to 2, and the second from 2 to 4.
    it("the bars of a play go to the time under the pointer", async () => {
      const { value, $ } = await open(css, "plays", `<mtp-play model="m" name="tour"></mtp-play>`);
      const along = (k: number, u: number): Point => {
        const mark = document.createElement("i");
        mark.style.cssText = `position: absolute; left: ${u * 100}%; top: 50%; width: 0; height: 0`;
        document.querySelectorAll(".mtp-bar")[k]!.append(mark);
        const at = center(mark);
        mark.remove();
        return at;
      };
      const track = $(".mtp-bars");
      event(track, "pointerdown", along(0, 0.1));
      event(track, "pointermove", along(0, 0.5));
      expect(value("k")).toBeCloseTo(1, 1);
      event(track, "pointermove", along(1, 0.5));
      expect(value("k")).toBeCloseTo(3, 1);
      event(track, "pointerup", along(1, 0.5));
      expect(value("k")).toBeCloseTo(3, 1);
    });

    it("a tap on a bar of a play plays its step", async () => {
      const { rt, $ } = await open(css, "plays", `<mtp-play model="m" name="tour"></mtp-play>`);
      const at = center(document.querySelectorAll(".mtp-bar")[1]!);
      event($(".mtp-bars"), "pointerdown", at);
      event($(".mtp-bars"), "pointerup", at);
      expect(rt.value(rt.id("tour"), "step")).toBe(2);
    });

    it("a drag along the label of a number field adds its step", async () => {
      const { value, $ } = await open(css, "every-control", `<mtp-number-field model="m" name="c-number"></mtp-number-field>`);
      const label = $('[data-mtp-input="scrub"]');
      // The direction in which the label is written, on the screen.
      const [from, to] = ["minus", "plus"].map((name) => center($(`[data-mtp-input="${name}"]`))) as [Point, Point];
      const length = Math.hypot(to[0] - from[0], to[1] - from[1]);
      const by = (n: number): Point => {
        const at = center(label);
        return [at[0] + ((to[0] - from[0]) * n) / length, at[1] + ((to[1] - from[1]) * n) / length];
      };
      event(label, "pointerdown", by(0));
      event(window, "pointermove", by(13));
      expect(value("n")).toBe(6);
      event(window, "pointermove", by(-9));
      event(window, "pointerup", by(-9));
      expect(value("n")).toBe(1);
    });
  });
}
