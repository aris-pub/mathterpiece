// An on-click without a source (docs/spec/reactivity.md, rules listener-triggers and
// event-propagation), with a real mouse, whose release goes to the element under it unless the canvas
// holds the pointer. test/browser/touch.test.ts has the taps of a finger.
import { beforeEach, describe, expect, it } from "vitest";
import { cdp } from "vitest/browser";
import { type MtpModel, define, runtimeOf } from "../../src/elements.ts";
import type { Runtime } from "../../src/runtime.ts";
import { doc } from "../helpers.ts";

define();

const session = cdp();
const frames = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

let rt: Runtime;
const v = (name: string) => rt.value(rt.id(name), null);
const box = (selector: string) => document.querySelector(selector)!.getBoundingClientRect();

type Point = [number, number];

/** Where a point of the scene is on the page: each canvas is 200 pixels across, 10 pixels a unit. */
const at = (canvas: string, x: number, y: number): Point => {
  const r = box(`mtp-canvas[name=${canvas}] svg`);
  return [r.left + (x + 10) * 10, r.top + (10 - y) * 10];
};
const middle = (selector: string): Point => {
  const r = box(selector);
  return [r.left + r.width / 2, r.top + r.height / 2];
};

/** Presses the mouse at the first point, moves it along the others, and releases it at the last. The
 * test runs in a frame, and the mouse is placed on the page around it. */
async function mouse(...points: Point[]): Promise<void> {
  const frame = window.frameElement?.getBoundingClientRect();
  const scale = frame ? frame.width / window.innerWidth : 1;
  const send = (type: string, [x, y]: Point, buttons: number) =>
    session.send("Input.dispatchMouseEvent", {
      type: type as "mouseMoved",
      x: (frame?.left ?? 0) + x * scale,
      y: (frame?.top ?? 0) + y * scale,
      button: type === "mouseMoved" ? "none" : "left",
      buttons,
      clickCount: type === "mouseMoved" ? 0 : 1,
    });
  await send("mouseMoved", points[0]!, 0);
  await send("mousePressed", points[0]!, 1);
  for (const p of points.slice(1)) await send("mouseMoved", p, 1);
  await send("mouseReleased", points.at(-1)!, 0);
  await frames();
}

beforeEach(async () => {
  window.scrollTo(0, 0);
  const style = "display: block; width: 200px; height: 200px";
  document.body.innerHTML =
    `<mtp-model id="m"></mtp-model><mtp-canvas model="m" name="v" style="${style}"></mtp-canvas>` +
    `<mtp-canvas model="m" name="w" style="${style}"></mtp-canvas><mtp-button model="m" name="b"></mtp-button><p id="beside">Beside</p>`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = doc("tap");
  rt = runtimeOf(model)!;
  for (const svg of document.querySelectorAll<SVGSVGElement>("mtp-canvas svg")) Object.assign(svg.style, { display: "block", width: "200px", height: "200px" });
  await frames();
});

describe("an on-click without a source, with a mouse", () => {
  it("is triggered on a shape and beside all shapes, at the point of the release", async () => {
    await mouse(at("v", 0, 6));
    expect(v("taps")).toBe(1);
    expect((v("p") as Point)[1]).toBeCloseTo(6, 1);
    await mouse(at("v", -5, 0));
    expect([v("taps"), v("on-dot")]).toEqual([2, 1]);
    await mouse(at("v", -5, 0), at("v", 5, 0));
    expect([v("taps"), v("on-dot")]).toEqual([3, 1]);
    expect((v("p") as Point)[0]).toBeCloseTo(5, 1);
  });

  it("is not triggered by a click on a control, on the page, or on another canvas", async () => {
    await mouse(middle("mtp-button button"));
    expect(v("p")).toEqual([9, 9]);
    await mouse(middle("#beside"));
    await mouse(at("w", 0, 6));
    expect([v("taps"), v("pans")]).toEqual([0, 1]);
  });

  it("needs the press and the release on the canvas", async () => {
    await mouse(at("v", 0, 6), middle("#beside"));
    await mouse(middle("#beside"), at("v", 0, 6));
    await mouse(at("w", 0, 6), at("v", 0, 6));
    expect([v("taps"), v("pans")]).toEqual([0, 0]);
    await mouse(at("v", 0, 6));
    expect(v("taps")).toBe(1);
  });

  it("is triggered by a pan that ends on the canvas, and not by one that ends off it", async () => {
    const before = document.querySelector("mtp-canvas[name=w] svg")!.getAttribute("viewBox");
    await mouse(at("w", 0, 6), at("w", 2, 6), at("w", 4, 6));
    expect(document.querySelector("mtp-canvas[name=w] svg")!.getAttribute("viewBox")).not.toBe(before);
    expect(v("pans")).toBe(1);
    await mouse(at("w", 0, 6), at("w", 2, 6), middle("#beside"));
    expect(v("pans")).toBe(1);
  });

  it("the cursor over the canvas is the one over a shape with an on-click", () => {
    const cursor = (e: Element) => getComputedStyle(e).cursor;
    const svg = document.querySelector("mtp-canvas[name=v] svg")!;
    expect([cursor(svg), ...[...svg.querySelectorAll("[data-mtp-id]")].map(cursor)]).toEqual(["pointer", "pointer", "pointer"]);
    expect(cursor(document.querySelector("#beside")!)).not.toBe("pointer");
  });
});
