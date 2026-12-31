// The default look of the controls (Rule control-stylesheet) on a page that has no stylesheet.
import { afterEach, describe, expect, it } from "vitest";
import { LOOK } from "../../src/controls-style.ts";
import { type MtpModel, define } from "../../src/elements.ts";
import { record } from "../../src/record.ts";
import { doc } from "../helpers.ts";

define();

const CONTROLS = {
  "mtp-slider": "c-slider",
  "mtp-range-slider": "c-range",
  "mtp-dial": "c-dial",
  "mtp-number-field": "c-number",
  "mtp-text-field": "c-text",
  "mtp-toggle": "c-toggle",
  "mtp-button": "c-button",
  "mtp-play": "c-play",
  "mtp-stepper": "c-stepper",
  "mtp-multi-select": "c-multi",
};
const SELECTS = ["c-menu", "c-buttons", "c-radio"];

type Name = keyof typeof LOOK;
/** A part that every reader must see: its selector, the property that draws it, and its name in the look. */
const PARTS: [string, string, Name, string?][] = [
  ["mtp-slider .mtp-track", "background-color", "line", "::before"],
  ["mtp-slider .mtp-fill", "background-color", "rest"],
  ["mtp-slider .mtp-thumb", "background-color", "rest", "::after"],
  ["mtp-slider .mtp-label", "color", "ink"],
  ["mtp-slider .mtp-ticks", "color", "soft"],
  ["mtp-range-slider .mtp-track", "background-color", "line", "::before"],
  ["mtp-range-slider .mtp-fill", "background-color", "rest"],
  ["mtp-dial .mtp-ring", "stroke", "line"],
  ["mtp-dial .mtp-arc", "stroke", "rest"],
  ["mtp-number-field .mtp-box", "border-top-color", "line"],
  ["mtp-text-field .mtp-box", "border-top-color", "line"],
  ["mtp-select .mtp-menu-button", "border-top-color", "line"],
  ["mtp-select .mtp-segment[aria-checked=false]", "border-top-color", "line"],
  ["mtp-select .mtp-segment[aria-checked=true]", "background-color", "highlight"],
  ["mtp-select .mtp-mark:last-child", "border-top-color", "line", "::before"],
  ["mtp-multi-select .mtp-mark:last-child", "border-top-color", "line", "::before"],
  ["mtp-multi-select .mtp-mark:first-child", "border-top-color", "active", "::after"],
  ["mtp-toggle label", "background-color", "highlight", "::before"],
  ["mtp-button button", "border-top-color", "line"],
  ["mtp-button button", "color", "rest"],
  ["mtp-play .mtp-label", "color", "ink"],
  ["mtp-play .mtp-play-button", "background-color", "active"],
  ["mtp-stepper .mtp-label", "color", "ink"],
  ["mtp-stepper .mtp-step-button", "background-color", "active"],
];

async function open(scheme: string, style = ""): Promise<void> {
  document.documentElement.setAttribute("style", `color-scheme: ${scheme}; ${style}`);
  const placed = [...Object.entries(CONTROLS), ...SELECTS.map((n) => ["mtp-select", n])];
  document.body.innerHTML = `<mtp-model id="m"></mtp-model>${placed.map(([tag, n]) => `<div><${tag} model="m" name="${n}"></${tag}></div>`).join("")}`;
  (document.querySelector("mtp-model") as MtpModel).doc = doc("every-control");
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
}

/** A color of the look as the browser computes it on this page. */
function computed(value: string): string {
  const probe = document.body.appendChild(document.createElement("i"));
  probe.style.color = value;
  const color = getComputedStyle(probe).color;
  probe.remove();
  return color;
}

const drawn = ([selector, property, , pseudo]: (typeof PARTS)[number]) =>
  getComputedStyle(document.querySelector(selector)!, pseudo).getPropertyValue(property);

afterEach(() => document.documentElement.removeAttribute("style"));

describe("the default look of the controls", () => {
  it.each(["light", "dark"])("draws every part of every control on an empty %s page", async (scheme) => {
    await open(scheme);
    expect(document.styleSheets.length).toBeGreaterThan(0);
    for (const part of PARTS) expect([part[0], part[1], drawn(part)]).toEqual([part[0], part[1], computed(LOOK[part[2]])]);
  });

  it("takes each value that the page sets", async () => {
    const names = [...new Set(PARTS.map((p) => p[2]))];
    const value = (n: Name) => `rgb(${names.indexOf(n) + 1}, 2, 3)`;
    await open("light", names.map((n) => `--mtp-control-${n}: ${value(n)}`).join("; "));
    for (const part of PARTS) expect([part[0], part[1], drawn(part)]).toEqual([part[0], part[1], value(part[2])]);
  });

  it.each([".mtp-option", ".mtp-segment", "mtp-select .mtp-mark", "mtp-multi-select .mtp-mark"])("draws no %s of an option that is not shown", async (selector) => {
    await open("light");
    const option = document.querySelector(selector) as HTMLElement;
    option.hidden = true;
    expect(getComputedStyle(option).display).toBe("none");
  });

  describe("the label of a play and of a stepper", () => {
    const box = (selector: string) => document.querySelector(selector)!.getBoundingClientRect();
    const frames = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    const MOVERS = ["mtp-play", "mtp-stepper"];
    const FIRST = { "mtp-play": ".mtp-play-button", "mtp-stepper": ".mtp-back" } as Record<string, string>;
    let sheet: HTMLStyleElement | null = null;
    const css = (text: string) => {
      sheet = document.head.appendChild(document.createElement("style"));
      sheet.textContent = text;
    };
    afterEach(() => sheet?.remove());

    it.each(MOVERS)("looks as that of a slider, above a %s", async (tag) => {
      await open("light");
      const style = (t: string) => {
        const s = getComputedStyle(document.querySelector(`${t} .mtp-label`)!);
        return [s.color, s.fontFamily, s.fontSize, s.fontWeight, s.lineHeight, s.fontVariantNumeric, s.textAlign, s.display];
      };
      expect(style(tag)).toEqual(style("mtp-slider"));
      const place = (t: string, below: string) => {
        const [label, control, next] = [box(`${t} .mtp-label`), box(t), box(`${t} ${below}`)];
        return [label.left - control.left, label.top - control.top, label.height, next.top - label.bottom];
      };
      expect(place(tag, FIRST[tag]!)).toEqual(place("mtp-slider", ".mtp-track"));
      expect(box(tag).height).toBe(box(`${tag} .mtp-label`).height + 4 + 32);
    });

    it.each(MOVERS)("goes with the CSS that hides the labels of the others, above a %s", async (tag) => {
      await open("light");
      css(".mtp-label { display: none; }");
      expect(box(tag).height).toBe(32);
    });

    it.each(MOVERS)("leaves each part of a %s where it is without one", async (tag) => {
      await open("light");
      const parts = () => {
        const at = box(`${tag} ${FIRST[tag]}`);
        return [box(tag).width, ...[...document.querySelectorAll(`${tag} *:not(.mtp-label)`)].map((e) => e.getBoundingClientRect()).map((r) => [r.left - at.left, r.top - at.top, r.width, r.height])];
      };
      const labelled = parts();
      (document.querySelector(`${tag} .mtp-label`) as HTMLElement).hidden = true;
      await frames();
      expect(box(tag).height).toBe(32);
      expect(parts()).toEqual(labelled);
    });

    it("is not on the page of a recording, which has only the bars and the count", async () => {
      await open("light");
      const stage = record("m", doc("every-control"), { canvas: "fig", play: "c-play" });
      await frames();
      expect(getComputedStyle(stage.querySelector("mtp-play .mtp-label")!).display).toBe("none");
      const [play, bars] = [stage.querySelector("mtp-play")!, stage.querySelector("mtp-play .mtp-bars")!].map((e) => e.getBoundingClientRect());
      expect([bars!.left, bars!.top, bars!.height]).toEqual([play!.left, play!.top, play!.height]);
      stage.remove();
      document.documentElement.classList.remove("mtp-recording");
    });
  });

  it("draws the controls in the font that the runtime holds", async () => {
    await open("light");
    const label = document.querySelector("mtp-slider .mtp-label") as HTMLElement;
    const faces = await document.fonts.load('600 14px "mtp controls"', "slider");
    expect(faces.map((f) => [f.family.replaceAll('"', ""), f.status])).toEqual([["mtp controls", "loaded"]]);
    const text = document.createRange();
    text.selectNodeContents(label);
    const width = () => text.getBoundingClientRect().width;
    const drawn = width();
    label.style.fontFamily = '"mtp controls"';
    expect(width()).toBe(drawn);
    label.style.fontFamily = "system-ui, sans-serif";
    expect(width()).not.toBe(drawn);
  });

  it("takes the font, the size, the corners and the width of the lines that the page sets", async () => {
    await open("light", "--mtp-control-font: Georgia; --mtp-control-size: 20px; --mtp-control-corner: 3px; --mtp-control-line-width: 4px");
    const button = getComputedStyle(document.querySelector("mtp-button button")!);
    expect([button.fontFamily, button.fontSize, button.borderTopLeftRadius, button.borderTopWidth]).toEqual(["Georgia", "20px", "3px", "4px"]);
    const label = getComputedStyle(document.querySelector("mtp-slider .mtp-label")!);
    expect([label.fontFamily, label.fontSize]).toEqual(["Georgia", "20px"]);
  });
});
