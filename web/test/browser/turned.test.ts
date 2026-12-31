// A canvas inside an element that the page turns or scales with CSS (mtp-fuy1). Safari 26 on iOS
// leaves the CSS transforms of the HTML elements around an SVG out of getScreenCTM (WebKit bug
// 308970), so each test also runs with a getScreenCTM that keeps only the translation.
import { afterEach, describe, expect, it, vi } from "vitest";
import { page } from "vitest/browser";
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
async function sized(outer: string, inner = "", svgCss = "", name = "turned", canvas = "v"): Promise<{ model: MtpModel; svg: SVGSVGElement }> {
  document.body.innerHTML = `<style>mtp-canvas, mtp-canvas svg { display: block } mtp-canvas svg { width: 300px; height: auto; ${svgCss} }</style>
    <mtp-model id="m"></mtp-model>
    <div id="outer" style="position: absolute; left: 300px; top: 300px; width: 300px; ${outer}"><div id="inner" style="${inner}"><mtp-canvas model="m" name="${canvas}"></mtp-canvas></div></div>`;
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

// How much of the screen is black, in square pixels.
async function ink(): Promise<number> {
  const img = new Image();
  img.src = `data:image/png;base64,${await page.screenshot({ save: false })}`;
  await img.decode();
  const g = Object.assign(document.createElement("canvas"), { width: img.width, height: img.height }).getContext("2d")!;
  g.drawImage(img, 0, 0);
  const { data } = g.getImageData(0, 0, img.width, img.height);
  let sum = 0;
  for (let i = 0; i < data.length; i += 4) sum += 1 - data[i]! / 255;
  return sum;
}

function press(el: Element, [x, y]: [number, number], svg: SVGSVGElement, [dx, dy]: [number, number]): void {
  const at = (target: Element, type: string, clientX: number, clientY: number) =>
    target.dispatchEvent(new PointerEvent(type, { bubbles: true, clientX, clientY, pointerId: 1, pointerType: "mouse" }));
  at(el, "pointerdown", x, y);
  if (dx || dy) at(svg, "pointermove", x + dx, y + dy);
  at(dx || dy ? svg : el, "pointerup", x + dx, y + dy);
}

const wheel = (svg: SVGSVGElement, by: number) => {
  const [clientX, clientY] = center(svg);
  svg.dispatchEvent(new WheelEvent("wheel", { bubbles: true, cancelable: true, clientX, clientY, deltaY: -Math.log(by) / 0.002 }));
};

// The page scales the canvas as a whole, as an enlarged photo (the author, 2026-12-31).
describe("a canvas that the page scales", () => {
  for (const way of ["transform", "zoom"]) {
    for (const by of [1, 2, 0.5]) {
      for (const angle of [0, 30]) {
        const css = way === "zoom" ? `zoom: ${by}; transform: rotate(${angle}deg)` : `transform: rotate(${angle}deg) scale(${by})`;
        const [cos, sin] = [Math.cos((angle * Math.PI) / 180), Math.sin((angle * Math.PI) / 180)];
        const scaled = (canvas = "v") => sized("", css, "", "scaled", canvas);

        describe(`with ${css}`, () => {
          it("draws texts, heads and groups with a fixed size at their size times the scale", async () => {
            const plain = (await sized("", "", "", "scaled")).svg.querySelector("text")!.getBoundingClientRect();
            const { svg } = await scaled();
            near(sizes(svg), AT_300);
            // The box on the screen around a turned box of w by h is w cos + h sin wide, and w sin + h cos high.
            const disk = svg.querySelector("[data-mtp-fixed-size] circle")!.getBoundingClientRect();
            expect(disk.width).toBeCloseTo(20 * by * (cos + sin), 1);
            const text = svg.querySelector("text")!.getBoundingClientRect();
            // The browser rounds the height of a line of text to whole pixels of the screen, at each scale.
            expect(Math.abs(text.width / by - (plain.width * cos + plain.height * sin))).toBeLessThan(1);
            expect(Math.abs(text.height / by - (plain.width * sin + plain.height * cos))).toBeLessThan(1);
          });

          // At scale 1: a line of 200 by 8 pixels, a dash of 50 by 8, and a disk of radius 10. A head of
          // 40 pixels covers 35 of the 100 squares of its box, of 4 by 4 pixels each, and 9.6 of them
          // are on the line.
          it.each([
            ["bars", 200 * 8],
            ["dashed", 50 * 8],
            ["heads", 200 * 8 + (35 - 9.6) * 16],
            ["tags", Math.PI * 100],
          ])("covers the screen in %s by what it covers at scale 1, times the scale squared", async (canvas, area) => {
            await page.viewport(1000, 1000);
            await scaled(canvas);
            const got = (await ink()) / (area * by * by);
            expect(got).toBeGreaterThan(0.97);
            expect(got).toBeLessThan(1.03);
          });

          it("drags a shape to stay under the pointer", async () => {
            const { svg } = await scaled();
            const from = center(dotOf(svg));
            press(dotOf(svg), from, svg, [37, -23]);
            await frames();
            near(center(dotOf(svg)), [from[0] + 37, from[1] - 23], 1);
          });

          it("puts a shape in a group with a fixed size under the pointer", async () => {
            const { svg } = await scaled();
            const disk = () => svg.querySelector("[data-mtp-fixed-size] circle")!;
            const [x, y] = center(disk());
            press(disk(), [x + 3, y + 2], svg, [0, 0]);
            await frames();
            near(center(disk()), [x + 3, y + 2], 1);
          });

          it("pans the drawing by the motion of the pointer on the screen", async () => {
            const { svg } = await scaled();
            near(await pan(svg, 10, 0), [10, 0], 1);
            near(await pan(svg, -4, 7), [-4, 7], 1);
          });

          it("pans the drawing by the motion of the pointer once the reader has zoomed", async () => {
            const { svg } = await scaled();
            wheel(svg, 2);
            near(await pan(svg, 10, 5), [10, 5], 1);
          });

          it("keeps the size of a text on the screen when the reader zooms", async () => {
            const { svg } = await scaled();
            const before = svg.querySelector("text")!.getBoundingClientRect();
            const dot = dotOf(svg).getBoundingClientRect().width;
            wheel(svg, 2);
            near(sizes(svg), AT_300.map((n) => n / 2));
            const after = svg.querySelector("text")!.getBoundingClientRect();
            expect(after.height / before.height).toBeCloseTo(1, 1);
            expect(after.width / before.width).toBeCloseTo(1, 1);
            expect(dotOf(svg).getBoundingClientRect().width / dot).toBeCloseTo(2, 3);
          });

          it("draws the same fitted box as at scale 1", async () => {
            const box = (svg: SVGSVGElement) => svg.getAttribute("viewBox")!.split(" ").map(Number);
            const plain = box((await sized("", "", "", "fit-text")).svg);
            near(box((await sized("", css, "", "fit-text")).svg), plain, 1);
          });

          it("gives the same point above a text as at scale 1", async () => {
            const above = (svg: SVGSVGElement) => ["cx", "cy"].map((k) => Number(svg.querySelectorAll(":scope > g > circle")[1]!.getAttribute(k)));
            const plain = above((await sized("", "", "", "scaled")).svg);
            expect(above((await scaled()).svg)).toEqual(plain);
          });
        });
      }
    }

    it(`draws the same when the page changes its scale with ${way}`, async () => {
      const { model, svg } = await sized("");
      const rt = runtimeOf(model)!;
      const inner = document.querySelector("#inner") as HTMLElement;
      for (const by of [2, 0.5, 3, 1]) {
        inner.style.cssText = way === "zoom" ? `zoom: ${by}` : `transform: scale(${by})`;
        near(sizes(svg), AT_300);
        rt.write(rt.id("k"), null, by);
        near(sizes(svg), AT_300);
        // A turn of the wheel by 0 draws the canvas at the width that it measures then.
        wheel(svg, 1);
        near(sizes(svg), AT_300);
        await frames();
        near(sizes(svg), AT_300);
      }
    });
  }

  it("grows as a whole with scales that differ along x and y", async () => {
    near(sizes((await sized("transform: scale(1.5, 0.8)")).svg), AT_300);
    const { svg } = await sized("transform: rotate(30deg) scale(1.5, 0.8)");
    near(await pan(svg, 10, 0), [10, 0], 1);
    near(await pan(svg, -4, 7), [-4, 7], 1);
  });

  it("grows as a whole when the page scales the SVG itself", async () => {
    near(sizes((await sized("", "", "transform: scale(2)")).svg), AT_300);
    near(sizes((await sized("", "", "zoom: 2")).svg), AT_300);
  });

  // An opening movement of a page often starts at scale 0, and no resize event comes after it.
  it("draws its sizes when it opens at scale 0", async () => {
    const { svg } = await sized("transform: scale(0)");
    near(sizes(svg), AT_300);
  });

  it("draws its sizes when the page hid it at first", async () => {
    const { svg } = await sized("display: none; zoom: 2", "transform: scale(2)");
    (document.querySelector("#outer") as HTMLElement).style.display = "block";
    await frames();
    near(sizes(svg), AT_300);
  });

  it("follows the width that the page lays it out at when a zoom changes that width", async () => {
    // The page keeps the box around the zoomed element at 300 pixels, so the canvas is laid out at 150.
    const { svg } = await sized("", "", "width: 100%");
    (document.querySelector("#inner") as HTMLElement).style.cssText = "zoom: 2";
    await frames();
    near(sizes(svg), AT_300.map((n) => n * 2));
  });
});

// No event comes to the canvas when the page moves it, so where it is must be measured again (mtp-kwy2.3).
describe("a canvas that the page moves while the pointer is on it", () => {
  const at = (svg: SVGSVGElement, type: string, [clientX, clientY]: [number, number], target: Element = svg) =>
    target.dispatchEvent(new PointerEvent(type, { bubbles: type !== "pointerenter", clientX, clientY, pointerId: 1, pointerType: "mouse" }));
  const spotOf = (svg: SVGSVGElement) => svg.querySelectorAll("circle")[1]!;
  const move = (css: string) => ((document.querySelector("#inner") as HTMLElement).style.cssText = css);

  for (const css of ["transform: scale(2)", "zoom: 2", "transform: rotate(40deg)", "margin-left: 50px"]) {
    describe(`with ${css}`, () => {
      const opened = async () => {
        const { svg } = await sized("", "", "", "followed");
        at(svg, "pointerenter", [400, 350]);
        at(svg, "pointermove", [400, 350]);
        return svg;
      };

      it("keeps the point under the pointer when the reader turns the wheel", async () => {
        const svg = await opened();
        move(css);
        const from = center(dotOf(svg));
        // Chromium gives a wheel event whole pixels only.
        const [clientX, clientY] = from.map(Math.round) as [number, number];
        svg.dispatchEvent(new WheelEvent("wheel", { bubbles: true, cancelable: true, clientX, clientY, deltaY: -Math.log(2) / 0.002 }));
        near(center(dotOf(svg)), [2 * from[0] - clientX, 2 * from[1] - clientY], 1);
      });

      it("gives an on-pointermove the point under the pointer", async () => {
        const svg = await opened();
        move(css);
        at(svg, "pointermove", [420, 380]);
        near(center(spotOf(svg)), [420, 380], 1);
      });

      it("keeps a dragged shape under the pointer", async () => {
        const svg = await opened();
        at(svg, "pointerdown", center(dotOf(svg)), dotOf(svg));
        move(css);
        at(svg, "pointermove", [420, 380]);
        near(center(dotOf(svg)), [420, 380], 1);
      });

      // A pan needs only the motion of the pointer, so a canvas that the page has only shifted is no test.
      it.skipIf(css.startsWith("margin"))("pans by the motion of the pointer", async () => {
        const svg = await opened();
        at(svg, "pointerdown", [400, 350]);
        move(css);
        const from = center(dotOf(svg));
        at(svg, "pointermove", [410, 355]);
        near(center(dotOf(svg)), [from[0] + 10, from[1] + 5], 1);
      });
    });
  }
});

describe("the width that sizes in screen pixels follow", () => {
  it.each([
    ["a width that is no whole number", "width: 300.4px", 300.4],
    ["a border and a padding outside the width", "border: 5px solid; padding: 10px", 300],
    ["a border and a padding inside the width", "border: 5px solid; padding: 10px; box-sizing: border-box", 270],
  ])("is that of the drawing, with %s", async (_, svgCss, width) => {
    const at = AT_300.map((n) => (n * 300) / width);
    for (const css of ["", "zoom: 2", "transform: rotate(30deg) scale(2)"]) near(sizes((await sized("", css, svgCss)).svg), at);
  });
});

// The browser draws the whole view box inside the SVG, so one side of the SVG can be too long for it
// (mtp-kwy2.2).
describe("sizes in screen pixels in an SVG that the page gives another shape", () => {
  // The canvas is 15 units high, so it has 5 pixels a unit when it is 75 pixels high.
  const AT_75 = AT_300.map((n) => n * 2);

  it.each([
    ["height: 75px", AT_75],
    ["max-height: 75px", AT_75],
    ["height: 75px; border: 5px solid; padding: 10px", AT_75],
    ["height: 75px; border: 5px solid; padding: 10px; box-sizing: border-box", AT_300.map((n) => (n * 150) / 45)],
    ["height: 75px; transform: rotate(30deg) scale(2)", AT_75],
    ["height: 75px; zoom: 2", AT_75],
  ])("are right with %s", async (svgCss, want) => {
    near(sizes((await sized("", "", svgCss)).svg), want);
  });

  it("draw a text at its size", async () => {
    const plain = (await sized("")).svg.querySelector("text")!.getBoundingClientRect();
    const text = (await sized("", "", "height: 75px")).svg.querySelector("text")!.getBoundingClientRect();
    expect(text.width).toBeCloseTo(plain.width, 0);
    expect(Math.abs(text.height - plain.height)).toBeLessThan(1);
  });

  it("follow the height when the page changes it", async () => {
    const { svg } = await sized("");
    svg.style.height = "75px";
    await frames();
    near(sizes(svg), AT_75);
    svg.style.height = "";
    await frames();
    near(sizes(svg), AT_300);
  });

  it("follow the zoom of the reader", async () => {
    const { svg } = await sized("", "", "height: 75px");
    wheel(svg, 2);
    near(sizes(svg), AT_300);
  });

  it("follow the view box when a write changes its shape", async () => {
    const { model, svg } = await sized("", "", "height: 150px", "turned", "tall");
    near(sizes(svg), AT_300);
    const rt = runtimeOf(model)!;
    rt.write(rt.id("h"), null, 30);
    near(sizes(svg), AT_75);
    rt.write(rt.id("h"), null, 5);
    near(sizes(svg), AT_300);
  });

  it("put a shape in a group with a fixed size under the pointer", async () => {
    const { svg } = await sized("", "", "height: 75px", "scaled");
    const disk = () => svg.querySelector("[data-mtp-fixed-size] circle")!;
    const [x, y] = center(disk());
    press(disk(), [x + 3, y + 2], svg, [0, 0]);
    await frames();
    near(center(disk()), [x + 3, y + 2], 1);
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
