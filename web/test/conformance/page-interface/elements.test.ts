// Conformance tests of the rules model-element, component-elements, element-errors, inputs,
// input-names, page-state, page-state-attributes, control-folding, model-events, step-before-state,
// control-stylesheet and page-custom-properties (docs/spec/page-interface.md).
import { afterEach, describe, expect, it, vi } from "vitest";
import { type MtpModel, runtimeOf } from "../../../src/elements.ts";
import { all, el, input, inputs, markSeen, open, pass, pointer } from "../accessibility/shared.ts";
import { compile } from "../compile.ts";
import { page } from "../controls/shared.ts";

const TURN = "(real k 2) (slider s k (from 0) (to 9)) (readout r f'{k:.0f}')";
const text = (selector: string) => el(selector).textContent;
/** Waits for the work that a page does after its script has run. */
const settle = async () => {
  for (let i = 0; i < 20; i++) await new Promise((done) => setTimeout(done, 0));
};

afterEach(() => vi.unstubAllGlobals());

describe("rule model-element", () => {
  it.each(["before", "after"])("reads the .mtpc of a script element that stands %s it", async (where) => {
    const data = `<script type="application/json" id="data">${JSON.stringify(compile(TURN)).replaceAll("</", "<\\/")}</script>`;
    const model = '<mtp-model id="m" src="#data"></mtp-model>';
    document.body.innerHTML = `${where === "before" ? data + model : model + data}<mtp-readout model="m" name="r"></mtp-readout>`;
    await settle();
    expect(text("mtp-readout")).toBe("2");
  });

  it("reads the .mtpc of a script element when an element before it has the same id", async () => {
    const data = `<script type="application/json" id="data">${JSON.stringify(compile(TURN)).replaceAll("</", "<\\/")}</script>`;
    document.body.innerHTML = `<div id="data"></div>${data}<mtp-model id="m" src="#data"></mtp-model><mtp-readout model="m" name="r"></mtp-readout>`;
    await settle();
    expect(text("mtp-readout")).toBe("2");
  });

  it("fetches the .mtpc from its address, once", async () => {
    const fetched = vi.fn(async (_: string) => new Response(JSON.stringify(compile(TURN))));
    vi.stubGlobal("fetch", fetched);
    document.body.innerHTML = '<mtp-model id="m" src="turn.mtpc"></mtp-model><mtp-readout model="m" name="r"></mtp-readout>';
    await settle();
    expect([text("mtp-readout"), fetched.mock.calls.length, String(fetched.mock.calls[0]![0]).endsWith("turn.mtpc")]).toEqual(["2", 1, true]);
  });

  it("each element has a live model of its own", () => {
    document.body.innerHTML = '<mtp-model id="a"></mtp-model><mtp-model id="b"></mtp-model><mtp-readout model="a" name="r"></mtp-readout><mtp-readout model="b" name="r"></mtp-readout>';
    const doc = compile(TURN);
    const [a, b] = all("mtp-model") as MtpModel[];
    a!.doc = doc;
    b!.doc = doc;
    const rt = runtimeOf(a!)!;
    rt.write(rt.id("k"), null, 5);
    pass(0.1);
    expect(all("mtp-readout").map((e) => e.textContent)).toEqual(["5", "2"]);
  });
});

describe("rule component-elements", () => {
  it("copies of one component show the same live model, wherever and whenever they are placed", () => {
    const { write } = open(TURN, "mtp-slider s", "mtp-readout r");
    const p = document.createElement("p");
    p.innerHTML = 'so k is <mtp-readout model="m" name="r"></mtp-readout>';
    document.body.append(p);
    write("k", 7);
    expect(all("mtp-readout").map((e) => e.textContent)).toEqual(["7", "7"]);
  });

  // A page made by another tool may give the id of a model to an element of its own, such as a heading.
  it("a copy finds its model when an element before it has the same id", () => {
    document.body.innerHTML = '<section id="m: 1"><mtp-model id="m: 1"></mtp-model><mtp-readout model="m: 1" name="r"></mtp-readout></section>';
    const model = el("mtp-model") as MtpModel;
    model.doc = compile(TURN);
    const rt = runtimeOf(model)!;
    expect(text("mtp-readout")).toBe("2");
    rt.write(rt.id("k"), null, 5);
    pass(0.1);
    expect(text("mtp-readout")).toBe("5");
  });
});

describe("rule element-errors", () => {
  it.each([
    ['<mtp-slider model="m" name="nosuch"></mtp-slider>', "a name that the model does not have"],
    ['<mtp-slider model="m" name="r"></mtp-slider>', "a component of another kind"],
  ])("%s shows an error: %s", (element) => {
    page(element, compile(TURN));
    const error = el("mtp-slider > pre.mtp-error");
    expect([error.textContent!.length > 0, el("mtp-slider").children.length]).toEqual([true, 1]);
  });

  it("each copy shows the error of a .mtpc that was refused", () => {
    document.body.innerHTML = '<mtp-model id="m"></mtp-model><mtp-slider model="m" name="s"></mtp-slider><mtp-readout model="m" name="r"></mtp-readout>';
    const doc = compile(TURN) as unknown as Record<string, unknown>;
    (el("mtp-model") as MtpModel).doc = { ...doc, mtpc: 99 } as never;
    expect(all("pre.mtp-error").map((e) => e.parentElement!.tagName)).toEqual(["MTP-SLIDER", "MTP-READOUT"]);
  });

  it("a copy whose model is not on the page is empty until it is", () => {
    document.body.innerHTML = '<mtp-readout model="later" name="r"></mtp-readout>';
    pass(0.1);
    expect(el("mtp-readout").childNodes.length).toBe(0);
    const model = document.createElement("mtp-model") as MtpModel;
    model.id = "later";
    document.body.append(model);
    model.doc = compile(TURN);
    pass(0.1);
    expect(text("mtp-readout")).toBe("2");
  });
});

const STEPS = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))";
describe("rules inputs and input-names", () => {
  it.each<[string, string, string[]]>([
    ["(scene s (circle c)) (canvas x s)", "mtp-canvas", []],
    ["(real k 0) (scene s (circle c)) (canvas x s (on-live (jump k 1)))", "mtp-canvas", ["switch"]],
    ["(readout x 'a')", "mtp-readout", []],
    ["(formula f $'x') (display x f)", "mtp-display", []],
    ["(real k 0) (button x (jump k 1))", "mtp-button", ["button"]],
    ["(bool k true) (toggle x k)", "mtp-toggle", ["box"]],
    ["(real k 0) (slider x k (from 0) (to 1))", "mtp-slider", ["thumb", "track"]],
    ["(real k 0) (real j 1) (range-slider x k j (from 0) (to 1))", "mtp-range-slider", ["high", "low", "track"]],
    ["(angle k 0) (dial x k)", "mtp-dial", ["ring", "thumb"]],
    ["(int k 0) (number-field x k (buttons true))", "mtp-number-field", ["box", "minus", "plus", "scrub"]],
    ["(int k 0) (number-field x k (buttons false))", "mtp-number-field", ["box", "scrub"]],
    ["(int k 0) (number-field x k (buttons false) (typing false))", "mtp-number-field", ["scrub", "value"]],
    ["(string k 'a') (text-field x k)", "mtp-text-field", ["box"]],
    ["(string k 'a') (select x k (opt 'a') (opt 'b'))", "mtp-select", ["menu", "option-1", "option-2"]],
    ["(string k 'a') (select x k (kind 'radio') (opt 'a') (opt 'b'))", "mtp-select", ["option-1", "option-2"]],
    ["(list[string] k {}) (multi-select x k (kind 'checkbox') (opt 'a') (opt 'b'))", "mtp-multi-select", ["option-1", "option-2"]],
    [`(real k 0) (play x ${STEPS})`, "mtp-play", ["bar-1", "button"]],
    [`(real k 0) (play x ${STEPS} (buttons true))`, "mtp-play", ["bar-1", "bar-2", "button"]],
    [`(real k 0) (stepper x ${STEPS})`, "mtp-stepper", ["back", "dot-1", "dot-2", "next"]],
  ])("%s", (source, tag, names) => {
    open(source, `${tag} x`);
    expect([...inputs(tag).keys()].sort()).toEqual(names);
    expect(all(`${tag} [data-mtp-input]`).length).toBe(names.length);
  });

  it("no element has a method that changes it", () => {
    open(`(real k 0) (play x ${STEPS})`, "mtp-play x");
    const own = new Set<string>();
    for (let p = Object.getPrototypeOf(el("mtp-play")); p && p !== HTMLElement.prototype; p = Object.getPrototypeOf(p)) for (const n of Object.getOwnPropertyNames(p)) own.add(n);
    for (const name of ["play", "pause", "press", "go", "seek", "reset", "write"]) expect(own.has(name)).toBe(false);
  });
});

/** The names of the attributes of the page state of an element, with their values. */
const state = (e: Element) =>
  Object.fromEntries([...e.attributes].filter((a) => a.name.startsWith("data-mtp-") && !/folded|folding/.test(a.name)).map((a) => [a.name.slice(9), a.value]));

describe("rules page-state and page-state-attributes", () => {
  it("of a view", () => {
    open("(real k 0) (scene s (circle c (x k))) (canvas v s (on-view (move k (to 1) (duration 1))) (on-live (jump k 3)))", "mtp-canvas v");
    expect(state(el("mtp-canvas"))).toEqual({ mode: "quiet" });
    markSeen(el("mtp-canvas"));
    expect(state(el("mtp-canvas"))).toEqual({ mode: "quiet", seen: "" });
    pass(1.5);
    expect(state(el("mtp-canvas"))).toEqual({ mode: "quiet", seen: "", ready: "" });
    expect(state(el("mtp-model"))).toEqual({ ready: "" });
    input("mtp-canvas", "switch").click();
    expect(state(el("mtp-canvas"))).toEqual({ mode: "live", seen: "", ready: "" });
  });

  it("of a control that is not active, and of one that is held", () => {
    const { write } = open("(bool on true) (real k 0) (slider s k (from 0) (to 9) (active on))", "mtp-slider s");
    expect(state(el("mtp-slider"))).toEqual({});
    pointer(input("mtp-slider", "thumb"), "pointerdown", 0);
    expect(state(el("mtp-slider"))).toEqual({ held: "" });
    pointer(input("mtp-slider", "thumb"), "pointerup", 0);
    expect(state(el("mtp-slider"))).toEqual({});
    write("on", false);
    expect(state(el("mtp-slider"))).toEqual({ inactive: "" });
  });

  it("of a play", () => {
    const { write } = open(`(real k 0) (play p ${STEPS})`, "mtp-play p");
    expect(state(el("mtp-play"))).toEqual({ step: "0", exploring: "" });
    input("mtp-play", "button").click();
    pass(1.5);
    expect(state(el("mtp-play"))).toEqual({ step: "2", playing: "" });
    pass(1);
    expect(state(el("mtp-play"))).toEqual({ step: "2" });
    write("k", 7);
    expect(state(el("mtp-play"))).toEqual({ step: "0", exploring: "" });
  });

  it("an mtp-state event at each change, which bubbles", () => {
    open(`(real k 0) (play p ${STEPS})`, "mtp-play p");
    const seen: string[] = [];
    const listen = (e: Event) => seen.push(JSON.stringify(state(e.target as Element)));
    document.body.addEventListener("mtp-state", listen);
    input("mtp-play", "button").click();
    pass(2.5);
    document.body.removeEventListener("mtp-state", listen);
    expect(seen.length).toBeGreaterThanOrEqual(3);
    // No event comes with no change.
    expect(seen.every((s, i) => i === 0 || s !== seen[i - 1])).toBe(true);
  });
});

describe("rule control-folding", () => {
  const SOURCE = "(real k 0) (scene s (circle c)) (canvas v s (on-live (jump k 1))) (canvas w s) (slider a k (from 0) (to 9) (in v)) (slider b k (from 0) (to 9) (in v w)) (slider e k (from 0) (to 9))";

  it("a control is folded while every view that it belongs to is quiet", () => {
    open(SOURCE, "mtp-canvas v", "mtp-slider a", "mtp-slider b", "mtp-slider e");
    const folded = () => all("mtp-slider").map((e) => e.hasAttribute("data-mtp-folded"));
    const states = vi.fn();
    el("mtp-slider").addEventListener("mtp-state", states);
    expect(folded()).toEqual([true, false, false]);
    expect(getComputedStyle(el("mtp-slider")).display === "none" || el("mtp-slider").hidden || el("mtp-slider").inert || document.head.textContent!.includes("[data-mtp-folded]")).toBe(true);
    input("mtp-canvas", "switch").click();
    pass(0.5);
    expect(folded()).toEqual([false, false, false]);
    expect(states).not.toHaveBeenCalled();
  });

  it("changes its height and its opacity over 300 ms", () => {
    open(SOURCE, "mtp-canvas v", "mtp-slider a");
    let ended: () => void = () => {};
    const animate = vi.fn((..._: unknown[]) => ({ finished: new Promise<void>((done) => (ended = done)), cancel() {} }));
    (el("mtp-slider") as unknown as { animate: unknown }).animate = animate;
    input("mtp-canvas", "switch").click();
    const [frames, how] = animate.mock.calls[0] as [Record<string, unknown>[], { duration: number }];
    expect(how.duration).toBe(300);
    expect(Object.keys(frames[0]!)).toEqual(expect.arrayContaining(["height", "opacity"]));
    expect(el("mtp-slider").hasAttribute("data-mtp-folding")).toBe(true);
    ended();
  });
});

describe("rules model-events and step-before-state", () => {
  it("mtp-loaded once, and mtp-change after each change of a value", () => {
    const seen: string[] = [];
    const listen = (e: Event) => seen.push(`${e.type} ${(e.target as Element).tagName}`);
    for (const t of ["mtp-loaded", "mtp-change"]) document.addEventListener(t, listen);
    const { write } = open(TURN, "mtp-slider s");
    expect(seen).toEqual(["mtp-loaded MTP-MODEL"]);
    write("k", 3);
    write("k", 3);
    write("k", 4);
    expect(seen.slice(1)).toEqual(["mtp-change MTP-MODEL", "mtp-change MTP-MODEL"]);
    for (const t of ["mtp-loaded", "mtp-change"]) document.removeEventListener(t, listen);
  });

  it("mtp-loaded too when the .mtpc is refused", () => {
    document.body.innerHTML = '<mtp-model id="m"></mtp-model>';
    const loaded = vi.fn();
    el("mtp-model").addEventListener("mtp-loaded", loaded);
    (el("mtp-model") as MtpModel).doc = { mtpc: 99 } as never;
    expect(loaded).toHaveBeenCalledTimes(1);
  });

  it("the step in the live model is that of the attribute when mtp-state comes, before mtp-change", () => {
    const { model } = open(`(real k 0) (play p ${STEPS}) (readout r f'{p.step} {p.playing}')`, "mtp-play p");
    const rt = runtimeOf(model)!;
    const seen: string[] = [];
    el("mtp-play").addEventListener("mtp-state", (e) => {
      const s = state(e.target as Element);
      seen.push("state");
      expect([rt.value(rt.id("p"), "step"), rt.value(rt.id("p"), "playing")]).toEqual([Number(s["step"]), s["playing"] === ""]);
    });
    model.addEventListener("mtp-change", () => seen.push("change"));
    input("mtp-play", "button").click();
    expect(seen.indexOf("state")).toBeLessThan(seen.indexOf("change"));
    pass(2.5);
    expect(seen.filter((s) => s === "state").length).toBeGreaterThanOrEqual(3);
  });

  it("a press on any copy gives the step", () => {
    const { model } = open(`(real k 0) (play p ${STEPS}) (readout r f'{p.step}')`, "mtp-play p", "mtp-play p", "mtp-readout r");
    const rt = runtimeOf(model)!;
    (all("mtp-play [data-mtp-input=button]")[1] as HTMLElement).click();
    pass(1.5);
    expect([rt.value(rt.id("p"), "step"), text("mtp-readout")]).toEqual([2, "2"]);
  });
});

describe("rules control-stylesheet and page-custom-properties", () => {
  const css = () => [...document.querySelectorAll("style")].filter((s) => s.textContent!.includes(".mtp-thumb")).map((s) => s.textContent!);

  it("one stylesheet for the controls, which reads the properties of the page", () => {
    open(TURN, "mtp-slider s", "mtp-slider s");
    expect(css().length).toBe(1);
    const names = "rest active ink soft paper line hover-line hover press highlight focus error font size corner line-width".split(" ");
    const read = new Set([...css()[0]!.matchAll(/var\(--mtp-control-([a-z-]+), /g)].map((m) => m[1]!));
    expect([...read].sort()).toEqual([...names].sort());
    // Every other name that the stylesheet reads is one that the runtime sets itself.
    const others = [...css()[0]!.matchAll(/var\(--([a-z0-9-]+)/g)].map((m) => m[1]!).filter((n) => n.length > 1);
    expect(others.filter((n) => !n.startsWith("mtp-"))).toEqual([]);
  });

  it("the colors of the controls, with the defaults of the rule", () => {
    open(TURN, "mtp-slider s");
    for (const state of ["rest", "active"]) {
      expect(css()[0]).toContain(`var(--mtp-control-${state}, light-dark(#0361a1, #2ba1ea))`);
      expect(css()[0]).toContain(`var(--mtp-control-${state}, light-dark(#027ac7, #1a8cd4))`);
    }
  });

  it("a font takes the family, the style and the weight that the page sets", () => {
    const sheet = document.createElement("style");
    sheet.textContent = "mtp-model { --mtp-sans-family: Georgia; --mtp-sans-weight: 300 }";
    document.head.append(sheet);
    const { model } = open(
      "(font sans (family 'sans-serif')) (string|none f2 sans.family) (real w2 sans.weight) (font serif (family 'serif') (weight 700)) (scene s (text t 'a' (face serif))) (canvas v s) (string|none f serif.family) (real w serif.weight)",
      "mtp-canvas v",
    );
    const shown = () => el("mtp-canvas svg text").getAttribute("style") ?? "";
    expect(shown()).toMatch(/var\(--mtp-serif-family, *serif\)/);
    expect(shown()).toMatch(/var\(--mtp-serif-weight, *700\)/);
    const rt = runtimeOf(model)!;
    expect(["f", "w", "f2", "w2"].map((n) => rt.value(rt.id(n)))).toEqual(["serif", 700, "Georgia", 300]);
    sheet.remove();
  });
});

describe("rule movement-steps", () => {
  it.each([
    ["(in-order (move k (to 1) (duration 1)) (wait 1) (move k (to 0) (duration 1)))", 3],
    ["(at-once (move k (to 1) (duration 1)) (move j (to 1) (duration 1)))", 1],
    ["(move k (to 1) (duration 1))", 1],
    ["(in-order (in-order (move k (to 1) (duration 1)) (wait 1)) (wait 1))", 2],
    ["(with-lag (move k (to 1) (duration 1)) (move j (to 1) (duration 1) (lag 0.5)))", 1],
    ["(go)", 2],
  ])("%s has %s steps", (effect, n) => {
    open(`(real k 0) (real j 0) (animation go () (move k (to 1) (duration 1)) (wait 1)) (stepper x ${effect})`, "mtp-stepper x");
    expect(all("mtp-stepper [data-mtp-input^=dot-]").length).toBe(n);
  });
});
