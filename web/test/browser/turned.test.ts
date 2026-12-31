// A canvas inside an element that the page turns or scales with CSS (mtp-fuy1). Safari 26 on iOS
// leaves the CSS transforms of the HTML elements around an SVG out of getScreenCTM (WebKit bug
// 308970), so each test also runs with a getScreenCTM that keeps only the translation.
import { afterEach, describe, expect, it, vi } from "vitest";
import { type MtpModel, define, runtimeOf } from "../../src/elements.ts";
import { doc } from "../helpers.ts";

define();

const frames = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

const real = SVGGraphicsElement.prototype.getScreenCTM;

function likeIos26(): void {
  SVGGraphicsElement.prototype.getScreenCTM = function (this: SVGGraphicsElement) {
    const m = real.call(this);
    return m && new DOMMatrix([1, 0, 0, 1, m.e, m.f]);
  };
}

afterEach(() => {
  SVGGraphicsElement.prototype.getScreenCTM = real;
});

const TURNS = [
  { name: "turned a quarter", transform: "translate(500px, 20px) rotate(90deg)" },
  { name: "turned 30 degrees and scaled", transform: "translate(200px, 30px) rotate(30deg) scale(1.5, 0.8)" },
];

async function open(name: string, transform: string): Promise<{ model: MtpModel; svg: SVGSVGElement }> {
  document.body.innerHTML = `<mtp-model id="m"></mtp-model><div style="transform-origin: 0 0; transform: ${transform}"><mtp-canvas model="m" name="v" style="display: block; width: 400px"></mtp-canvas></div>`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = doc(name);
  const svg = document.querySelector("mtp-canvas svg") as SVGSVGElement;
  svg.style.width = "400px";
  svg.style.height = "400px";
  await frames();
  return { model, svg };
}

const center = (el: Element): [number, number] => {
  const r = el.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2];
};

for (const ios of [false, true]) {
  describe(`a canvas that the page transforms with CSS${ios ? ", with getScreenCTM as on iOS 26" : ""}`, () => {
    for (const { name, transform } of TURNS) {
      it(`drags a shape to stay under the pointer when ${name}`, async () => {
        if (ios) likeIos26();
        const { model, svg } = await open("page", transform);
        const rt = runtimeOf(model)!;
        const dot = () => document.querySelector(`[data-mtp-id="${rt.id("dot")}"]`)!;
        const [x, y] = center(dot());
        dot().dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, clientX: x, clientY: y, pointerId: 1 }));
        const to: [number, number] = [x + 37, y - 23];
        svg.dispatchEvent(new PointerEvent("pointermove", { bubbles: true, clientX: to[0], clientY: to[1], pointerId: 1 }));
        svg.dispatchEvent(new PointerEvent("pointerup", { bubbles: true, clientX: to[0], clientY: to[1], pointerId: 1 }));
        await frames();
        const [cx, cy] = center(dot());
        expect(cx).toBeCloseTo(to[0], 0);
        expect(cy).toBeCloseTo(to[1], 0);
      });
    }

    it("fits a text in a canvas turned a half as in one that is not turned", async () => {
      if (ios) likeIos26();
      document.body.innerHTML = `<mtp-model id="m"></mtp-model><mtp-canvas model="m" name="v" style="display: block; width: 400px"></mtp-canvas><div style="transform: rotate(180deg)"><mtp-canvas model="m" name="v" style="display: block; width: 400px"></mtp-canvas></div>`;
      const model = document.querySelector("mtp-model") as MtpModel;
      model.doc = doc("fit-text");
      await frames();
      const [plain, turned] = [...document.querySelectorAll("mtp-canvas svg")].map((s) => s.getAttribute("viewBox")!.split(" ").map(Number));
      for (let i = 0; i < 4; i++) expect(turned![i]).toBeCloseTo(plain![i]!, 6);
    });
  });
}

// The canvas of the fixture is 30 by 15 units, drawn here at 300 by 150 pixels: 10 pixels a unit.
async function sized(outer: string, inner = "", svgCss = "", name = "turned"): Promise<{ model: MtpModel; svg: SVGSVGElement }> {
  document.body.innerHTML = `<style>mtp-canvas, mtp-canvas svg { display: block } mtp-canvas svg { width: 300px; height: auto; ${svgCss} }</style>
    <mtp-model id="m"></mtp-model>
    <div id="outer" style="position: absolute; left: 300px; top: 300px; width: 300px; ${outer}"><div style="${inner}"><mtp-canvas model="m" name="v"></mtp-canvas></div></div>`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = doc(name);
  await frames();
  return { model, svg: document.querySelector("mtp-canvas svg") as SVGSVGElement };
}

// What is sized in screen pixels, in units of the scene: the font size, the scale of the group with
// a fixed size, the length of the head, and --mtp-unit.
function sizes(svg: SVGSVGElement): number[] {
  const scale = /^matrix\(([^ ]+) /.exec(svg.querySelector("[data-mtp-fixed-size]")!.getAttribute("transform")!)![1];
  return [
    svg.querySelector("text")!.getAttribute("font-size"),
    scale,
    svg.querySelector("marker")!.getAttribute("markerWidth"),
    svg.style.getPropertyValue("--mtp-unit"),
  ].map(Number);
}

// At 10 pixels a unit, a text of 16 pixels is 1.6 units, and a pixel is 0.1. The head is 10 pixels long.
const AT_300 = [1.6, 0.1, 1, 0.1];

function near(got: number[], want: number[], digits = 3): void {
  expect(got).toHaveLength(want.length);
  got.forEach((n, i) => expect(n).toBeCloseTo(want[i]!, digits));
}

const dotOf = (svg: SVGSVGElement) => svg.querySelector("circle")!;

// Pans by a motion of the pointer on the screen, and gives how far the drawing moved on the screen.
async function pan(svg: SVGSVGElement, dx: number, dy: number): Promise<number[]> {
  const from = center(dotOf(svg));
  const at = (type: string, clientX: number, clientY: number) =>
    svg.dispatchEvent(new PointerEvent(type, { bubbles: true, clientX, clientY, pointerId: 1, pointerType: "mouse" }));
  at("pointerdown", 5, 5);
  at("pointermove", 5 + dx, 5 + dy);
  at("pointerup", 5 + dx, 5 + dy);
  await frames();
  const to = center(dotOf(svg));
  return [to[0] - from[0], to[1] - from[1]];
}

for (const ios of [false, true]) {
  describe(`sizes in screen pixels in a canvas that the page turns${ios ? ", with getScreenCTM as on iOS 26" : ""}`, () => {
    for (const angle of [0, 30, 45, 90, 180, 270]) {
      const [cos, sin] = [Math.cos((angle * Math.PI) / 180), Math.sin((angle * Math.PI) / 180)];

      it(`are the same at ${angle} degrees as in one that is not turned`, async () => {
        if (ios) likeIos26();
        const plain = (await sized("")).svg.querySelector("text")!.getBoundingClientRect();
        const { svg } = await sized(`transform: rotate(${angle}deg)`);
        near(sizes(svg), AT_300);
        // On the screen, the box around a turned box of w by h is |w cos| + |h sin| wide. The disk
        // has a radius of 10 pixels, so its box is 20 by 20.
        const disk = svg.querySelector("[data-mtp-fixed-size] circle")!.getBoundingClientRect();
        expect(disk.width).toBeCloseTo(20 * (Math.abs(cos) + Math.abs(sin)), 1);
        const text = svg.querySelector("text")!.getBoundingClientRect();
        expect(text.width).toBeCloseTo(plain.width * Math.abs(cos) + plain.height * Math.abs(sin), 1);
        expect(text.height).toBeCloseTo(plain.width * Math.abs(sin) + plain.height * Math.abs(cos), 1);
      });

      it(`pans the drawing by the motion of the pointer at ${angle} degrees`, async () => {
        if (ios) likeIos26();
        const { svg } = await sized(`transform: rotate(${angle}deg)`);
        // 10 pixels along the x axis of the canvas as turned, then 10 along its y axis.
        near(await pan(svg, 10 * cos, 10 * sin), [10 * cos, 10 * sin], 1);
        near(await pan(svg, -10 * sin, 10 * cos), [-10 * sin, 10 * cos], 1);
      });

      it(`give the same fitted box at ${angle} degrees as in one that is not turned`, async () => {
        if (ios) likeIos26();
        const box = (svg: SVGSVGElement) => svg.getAttribute("viewBox")!.split(" ").map(Number);
        const plain = box((await sized("", "", "", "fit-text")).svg);
        near(box((await sized(`transform: rotate(${angle}deg)`, "", "", "fit-text")).svg), plain, 2);
      });
    }

    it("are the same in two turned elements, one in the other", async () => {
      if (ios) likeIos26();
      const { svg } = await sized("transform: rotate(60deg)", "transform: rotate(30deg)");
      near(sizes(svg), AT_300);
      near(await pan(svg, 0, 10), [0, 10], 1);
    });

    it("are the same when the SVG itself is turned", async () => {
      if (ios) likeIos26();
      near(sizes((await sized("", "", "transform: rotate(90deg)")).svg), AT_300);
    });

    it("follow the width of a turned canvas that is resized", async () => {
      if (ios) likeIos26();
      const { svg } = await sized("transform: rotate(90deg)");
      svg.style.width = "600px";
      await frames();
      near(sizes(svg), AT_300.map((n) => n / 2));
    });

    it("follow the zoom of the reader in a turned canvas", async () => {
      if (ios) likeIos26();
      const { svg } = await sized("transform: rotate(90deg)");
      const [clientX, clientY] = center(svg);
      svg.dispatchEvent(new WheelEvent("wheel", { bubbles: true, cancelable: true, clientX, clientY, deltaY: -Math.log(2) / 0.002 }));
      near(sizes(svg), AT_300.map((n) => n / 2));
    });

    it("stay the same while the page turns the canvas", async () => {
      if (ios) likeIos26();
      const { model, svg } = await sized("");
      const rt = runtimeOf(model)!;
      const outer = document.querySelector("#outer") as HTMLElement;
      for (const angle of [10, 50, 90, 130]) {
        outer.style.transform = `rotate(${angle}deg)`;
        rt.write(rt.id("k"), null, angle / 100);
        near(sizes(svg), AT_300);
        // A turn of the wheel by 0 draws the canvas at the width that it measures then.
        svg.dispatchEvent(new WheelEvent("wheel", { bubbles: true, cancelable: true, clientX: 300, clientY: 300, deltaY: 0 }));
        near(sizes(svg), AT_300);
      }
    });

    it("are the same in a turned canvas that the page hid at first", async () => {
      if (ios) likeIos26();
      const { svg } = await sized("transform: rotate(90deg); display: none");
      (document.querySelector("#outer") as HTMLElement).style.display = "block";
      await frames();
      near(sizes(svg), AT_300);
    });

    // The view box does not fill an SVG of 300 by 100 pixels from side to side.
    it("are the same when the SVG is wider than its view box", async () => {
      if (ios) likeIos26();
      const plain = sizes((await sized("", "", "height: 100px")).svg);
      near(sizes((await sized("transform: rotate(30deg)", "", "height: 100px")).svg), plain);
    });
  });
}

describe("sizes in screen pixels in a canvas that the page scales", () => {
  // What is sized in screen pixels keeps its size on the screen, as it did before mtp-ut4k.
  it.each([
    ["transform: scale(2)", 2],
    ["transform: scale(1.5, 0.8)", 1.5],
    ["zoom: 2", 2],
    ["transform: rotate(30deg) scale(2)", 2],
    ["zoom: 2; transform: rotate(90deg)", 2],
  ])("keep their size on the screen with %s", async (css, by) => {
    near(sizes((await sized(css)).svg), AT_300.map((n) => n / by));
  });
});

describe("a write on a turned canvas", () => {
  it("draws without measuring the page", async () => {
    const { model, svg } = await sized("transform: rotate(30deg)");
    const rt = runtimeOf(model)!;
    const measured = vi.spyOn(Element.prototype, "getBoundingClientRect");
    rt.write(rt.id("k"), null, 3);
    expect(measured).not.toHaveBeenCalled();
    measured.mockRestore();
    expect(dotOf(svg).getAttribute("cx")).toBe("3");
  });
});
