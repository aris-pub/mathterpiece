// A play's bar with a real pointer and real layout (docs/reference.md, "Controls"; mtp-33xt,
// mtp-wjtd).
import { describe, expect, it } from "vitest";
import { cdp, userEvent } from "vitest/browser";
import { type MtpModel, define, runtimeOf } from "../../src/elements.ts";
import type { Runtime } from "../../src/runtime.ts";
import { doc } from "../helpers.ts";

define();

const session = cdp();

const frames = (n = 2) =>
  new Promise<void>((r) => {
    const step = (k: number) => (k <= 0 ? r() : requestAnimationFrame(() => step(k - 1)));
    step(n);
  });

async function open(body = `<mtp-play model="m" name="tour" style="width: 420px"></mtp-play>`): Promise<{ rt: Runtime; v: (n: string, a?: string) => unknown }> {
  document.body.innerHTML = `<mtp-model id="m"></mtp-model>${body}`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = doc("plays");
  const rt = runtimeOf(model)!;
  await frames();
  return { rt, v: (n, a) => rt.value(rt.id(n), a ?? null) };
}

const bars = () => [...document.querySelectorAll("mtp-play .mtp-bar")] as HTMLElement[];

// A point along bar k, u of the way across it, on the screen.
function along(k: number, u: number): [number, number] {
  const r = bars()[k]!.getBoundingClientRect();
  return [r.left + u * r.width, r.top + r.height / 2];
}

async function mouse(type: "mousePressed" | "mouseMoved" | "mouseReleased", [x, y]: [number, number]): Promise<void> {
  await session.send("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1 });
}

describe("a play's bar", () => {
  it("draws each step's bar as wide as its duration", async () => {
    await open();
    const [a, b] = bars().map((bar) => bar.getBoundingClientRect().width);
    expect(b! / a!).toBeCloseTo(3, 1);
  });

  // The label of the play "tour" is above the row, and the count with the label of the step stays after the bars.
  it("keeps the button, the bars and the count in one row under the label, where they are without one", async () => {
    await open();
    const play = document.querySelector("mtp-play")!.getBoundingClientRect();
    const at = (part: string) => document.querySelector(`mtp-play ${part}`)!.getBoundingClientRect();
    const row = () => [".mtp-play-button", ".mtp-bars", ".mtp-after"].map((p) => [at(p).left, at(p).width, at(p).top + at(p).height / 2 - at(".mtp-play-button").top]);
    const labelled = row();
    expect(labelled.map((r) => r[2])).toEqual([16, 16, 16]);
    expect([at(".mtp-label").top, at(".mtp-label").left]).toEqual([play.top, play.left]);
    expect(at(".mtp-play-button").top).toBe(at(".mtp-label").bottom + 4);
    expect(at(".mtp-after").right).toBeCloseTo(play.right, 1);
    (document.querySelector("mtp-play .mtp-label") as HTMLElement).hidden = true;
    expect(row()).toEqual(labelled);
  });

  it("sets the state before a step the mouse taps, and plays from there", async () => {
    const { v } = await open();
    await mouse("mousePressed", along(1, 0.6));
    await mouse("mouseReleased", along(1, 0.6));
    expect(v("k")).toBeGreaterThanOrEqual(2);
    expect(v("tour", "playing")).toBe(true);
    expect(document.querySelector("mtp-play .mtp-count")!.textContent).toBe("2 / 2 · Grow more");
  });

  it("scrubs as the mouse drags along the bars", async () => {
    const { v } = await open();
    await mouse("mousePressed", along(0, 0.1));
    await mouse("mouseMoved", along(0, 0.3));
    await mouse("mouseMoved", along(0, 0.5));
    expect(v("k")).toBeCloseTo(1, 1);
    await mouse("mouseMoved", along(1, 0.5));
    expect(v("k")).toBeCloseTo(3, 1);
    await mouse("mouseReleased", along(1, 0.5));
    expect(v("k")).toBeCloseTo(3, 1);
  });

  // The author, 2026-11-13: the labels sit after the bars, and the row never changes length.
  it("names the step after the bars, at one length in every state", async () => {
    const { rt } = await open();
    const play = document.querySelector("mtp-play")!;
    const bars = play.querySelector(".mtp-bars")!;
    const width = () => [bars.getBoundingClientRect().width, play.querySelector(".mtp-count")!.getBoundingClientRect().left];
    const explore = width();
    rt.write(rt.id("k"), null, 2);
    await frames();
    expect(play.querySelector(".mtp-count")!.textContent).toBe("1 / 2 · Grow");
    expect(width()).toEqual(explore);
    rt.write(rt.id("k"), null, 4);
    await frames();
    expect(width()).toEqual(explore);
  });

  it("takes a press a little above the thin bars", async () => {
    const { v } = await open();
    const [x, y] = along(1, 0.5);
    await mouse("mousePressed", [x, y - 12]);
    await mouse("mouseReleased", [x, y - 12]);
    expect(v("k")).toBeGreaterThanOrEqual(2);
    expect(v("tour", "playing")).toBe(true);
  });

  it("shows a focus ring on the button and the bars when reached by the keyboard", async () => {
    await open(`<button id="before">before</button><mtp-play model="m" name="tour" style="width: 420px"></mtp-play>`);
    (document.getElementById("before") as HTMLButtonElement).focus();
    const ring = (el: Element) => getComputedStyle(el).outlineStyle;
    await userEvent.tab();
    const button = document.querySelector("mtp-play .mtp-play-button")!;
    expect(document.activeElement).toBe(button);
    expect(ring(button)).toBe("solid");
    await userEvent.tab();
    const track = document.querySelector("mtp-play .mtp-bars")!;
    expect(document.activeElement).toBe(track);
    expect(ring(track)).toBe("solid");
  });

  it("plays and steps with real keys, on the bars and from anywhere on a page with one play", async () => {
    const { v } = await open();
    (document.querySelector("mtp-play .mtp-bars") as HTMLElement).focus();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(v("k")).toBeGreaterThanOrEqual(2);
    expect(v("tour", "step")).toBe(2);
    (document.activeElement as HTMLElement).blur();
    // A left arrow within 300 ms of step 2's start would go back to step 1.
    await new Promise((r) => setTimeout(r, 400));
    await userEvent.keyboard("{ArrowLeft}");
    expect(v("k")).toBeGreaterThanOrEqual(2);
    expect(v("tour", "step")).toBe(2);
    expect(v("tour", "playing")).toBe(true);
    await userEvent.keyboard(" ");
    expect(v("tour", "playing")).toBe(false);
    await userEvent.keyboard(" ");
    expect(v("tour", "playing")).toBe(true);
  });

  it("presses the play button once on Space when it has focus", async () => {
    const { v } = await open();
    (document.querySelector("mtp-play .mtp-play-button") as HTMLElement).focus();
    await userEvent.keyboard(" ");
    expect(v("tour", "playing")).toBe(true);
  });

  it("gives the play button and the bars touch targets at least 44 pixels tall", async () => {
    await open();
    const button = document.querySelector("mtp-play .mtp-play-button")!;
    const track = document.querySelector("mtp-play .mtp-bars")!;
    for (const el of [button, track]) {
      const r = el.getBoundingClientRect();
      const reach = getComputedStyle(el, "::after");
      const above = -parseFloat(reach.top);
      expect(r.height + 2 * above).toBeGreaterThanOrEqual(44);
    }
  });
});

describe("the controls' colors at rest and in use", () => {
  // mtp-kwy2.1: a page sets --mtp-control-rest and --mtp-control-active; with neither set, the
  // controls keep the blue of the default look.
  const all = `<mtp-button model="m" name="go"></mtp-button><mtp-slider model="m" name="sl"></mtp-slider>
    <mtp-play model="m" name="run" style="width: 420px"></mtp-play><mtp-toggle model="m" name="t"></mtp-toggle>`;
  const GRAY = "rgb(128, 128, 128)";
  const INK = "rgb(10, 10, 10)";
  const BLUE = "rgb(3, 97, 161)";

  async function controls(style: string): Promise<void> {
    document.documentElement.setAttribute("style", style);
    document.body.innerHTML = `<button id="before">before</button><mtp-model id="m"></mtp-model>${all}`;
    (document.querySelector("mtp-model") as MtpModel).doc = doc("active");
    await frames();
  }

  const color = (sel: string, prop: string, pseudo?: string) => getComputedStyle(document.querySelector(sel)!, pseudo).getPropertyValue(prop);
  const fill = () => color("mtp-play .mtp-bar", "background-image");

  it("keeps the default blue when the page sets neither", async () => {
    await controls("");
    expect(color("mtp-button button", "color")).toBe(BLUE);
    expect(color("mtp-play .mtp-play-button", "background-color")).toBe(BLUE);
    expect(fill()).toContain(BLUE);
    document.documentElement.removeAttribute("style");
  });

  it("draws the controls in the rest color, and in the active color while in use", async () => {
    await controls(`--mtp-control-rest: ${GRAY}; --mtp-control-active: ${INK}`);
    expect(color("mtp-button button", "color")).toBe(GRAY);
    expect(fill()).toContain(GRAY);
    // The play button is the active color at rest too: it is what the reader presses first.
    expect(color("mtp-play .mtp-play-button", "background-color")).toBe(INK);
    // Focused from the keyboard.
    (document.getElementById("before") as HTMLButtonElement).focus();
    await userEvent.tab();
    expect(color("mtp-button button", "color")).toBe(INK);
    // A play playing.
    (document.querySelector("mtp-play .mtp-play-button") as HTMLButtonElement).click();
    await frames();
    expect(fill()).toContain(INK);
    (document.querySelector("mtp-play .mtp-play-button") as HTMLButtonElement).click();
    (document.activeElement as HTMLElement).blur();
    await frames();
    expect(fill()).toContain(GRAY);
    document.documentElement.removeAttribute("style");
  });

  // mtp-wjtd: in explore mode the bars are dimmed and a pill filled with the active color reads
  // Exploring on their middle, in a row no taller than the button.
  it("draws explore mode as a pill on the dimmed bars, in one row as tall as the button", async () => {
    await controls(`--mtp-control-rest: ${GRAY}; --mtp-control-active: ${INK}`);
    const play = document.querySelector("mtp-play")!;
    const pill = play.querySelector(".mtp-exploring") as HTMLElement;
    const bars = play.querySelector(".mtp-bars")!.getBoundingClientRect();
    const r = pill.getBoundingClientRect();
    expect(r.left).toBeGreaterThan(bars.left);
    expect(r.right).toBeLessThan(bars.right);
    expect(Math.abs((r.left + r.right) / 2 - (bars.left + bars.right) / 2)).toBeLessThan(1);
    expect(color("mtp-play .mtp-exploring", "background-color")).toBe(INK);
    expect(getComputedStyle(play.querySelector(".mtp-bar")!).opacity).toBe("0.45");
    expect(play.getBoundingClientRect().height).toBe(32);
    (play.querySelector(".mtp-play-button") as HTMLButtonElement).click();
    await frames();
    expect(getComputedStyle(pill).display).toBe("none");
    expect(getComputedStyle(play.querySelector(".mtp-bar")!).opacity).toBe("1");
    document.documentElement.removeAttribute("style");
  });
});
