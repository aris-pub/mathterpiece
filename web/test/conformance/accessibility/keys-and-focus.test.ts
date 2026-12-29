// Conformance tests of the rules inputs-turned-off, focus-order, control-keys, page-keys, view-keys
// and reduced-motion (docs/spec/accessibility.md).
import { afterEach, describe, expect, it, vi } from "vitest";
import { all, el, input, inputs, isOff, key, markSeen, open, pass, pointer, tabbable } from "./shared.ts";

const STEPS = "(in-order (move a (to 1) (duration 1)) (move a (to 2) (duration 1)) (move a (to 3) (duration 1)))";
const P = "(string p 'x')";
const PS = "(list[string] p {'x'})";
const OPTIONS = "(label 'P') (opt 'x') (opt 'y') (opt 'z')";

/** The source of each kind of control, with an active argument, and its element. */
const CONTROLS: [string, string][] = [
  ["(real a 0) (button b (jump a 1) ACTIVE)", "mtp-button b"],
  ["(bool a true) (toggle b a ACTIVE)", "mtp-toggle b"],
  ["(real a 1) (slider b a (from 0) (to 9) ACTIVE)", "mtp-slider b"],
  ["(real a 1) (real c 2) (range-slider b a c (from 0) (to 9) ACTIVE)", "mtp-range-slider b"],
  ["(angle a 1) (dial b a ACTIVE)", "mtp-dial b"],
  ["(int a 1) (number-field b a ACTIVE)", "mtp-number-field b"],
  ["(string a 'x') (text-field b a ACTIVE)", "mtp-text-field b"],
  [`${P} (select b p ACTIVE ${OPTIONS})`, "mtp-select b"],
  [`${P} (select b p (kind 'buttons') ACTIVE ${OPTIONS})`, "mtp-select b"],
  [`${P} (select b p (kind 'radio') ACTIVE ${OPTIONS})`, "mtp-select b"],
  [`${PS} (multi-select b p (kind 'buttons') ACTIVE ${OPTIONS})`, "mtp-multi-select b"],
  [`${PS} (multi-select b p (kind 'checkbox') ACTIVE ${OPTIONS})`, "mtp-multi-select b"],
  [`(real a 0) (play b ${STEPS} ACTIVE (buttons true))`, "mtp-play b"],
  [`(real a 0) (stepper b ${STEPS} ACTIVE)`, "mtp-stepper b"],
];
const source = (s: string) => `(bool on true) ${s.replace("ACTIVE", "(active on)")}`;
// The parts that no reader's keyboard and no screen reader reaches, and the options in a closed list.
const PARTS = /^(track|ring|scrub|bar-\d+)$/;

describe("rule inputs-turned-off", () => {
  it.each(CONTROLS)("each input of a control that is not active: %s", (s, element) => {
    const { write } = open(source(s), element);
    const control = element.split(" ")[0]!;
    const list = () => [...inputs(control)].filter(([n, e]) => !PARTS.test(n) && e.getAttribute("role") !== "option").map(([, e]) => e);
    expect(list().length).toBeGreaterThan(0);
    write("on", false);
    expect(list().map(isOff)).toEqual(list().map(() => true));
    expect(list().filter(tabbable)).toEqual([]);
  });

  it("a press on an input that is turned off changes nothing", () => {
    const { value } = open("(real k 0) (button b (jump k 1) (active false))", "mtp-button b");
    input("mtp-button", "button").click();
    pass(0.2);
    expect(value("k")).toBe(0);
  });

  it("the back of a stepper at step 0, and its next at the last step", () => {
    const { write } = open(`(real a 0) (stepper s ${STEPS})`, "mtp-stepper s");
    const off = () => ["back", "next", "dot-1"].map((n) => isOff(input("mtp-stepper", n)));
    expect(off()).toEqual([true, false, false]);
    write("a", 3);
    expect(off()).toEqual([false, true, false]);
  });

  it("the controls of a canvas that is not ready, and its switch", () => {
    open(
      "(real r 1 (>= 0)) (scene s (circle c (r r))) (canvas v s (on-view (move r (to 2) (duration 1))) (on-live (jump r 3))) (slider sl r (from 0) (to 9))",
      "mtp-canvas v",
      "mtp-slider sl",
    );
    const off = () => [input("mtp-slider", "thumb"), input("mtp-canvas", "switch")].map(isOff);
    expect(off()).toEqual([true, true]);
    markSeen(el("mtp-canvas"));
    pass(1.5);
    expect(off()).toEqual([false, false]);
  });

  it("the focus may go to the row of the bars of a play that is turned off", () => {
    const { write } = open(`(bool on true) (real a 0) (play p ${STEPS} (active on))`, "mtp-play p");
    write("on", false);
    expect([isOff(el("mtp-play [role=slider]")), el("mtp-play [role=slider]").tabIndex]).toEqual([true, 0]);
  });
});

describe("rule focus-order", () => {
  const reached = (control: string) => all(`${control} *`).filter(tabbable).map((e) => e.dataset.mtpInput ?? e.getAttribute("role") ?? e.tagName);

  it.each<[string, string, string[]]>([
    [CONTROLS[0]![0], "mtp-button b", ["button"]],
    [CONTROLS[1]![0], "mtp-toggle b", ["box"]],
    [CONTROLS[2]![0], "mtp-slider b", ["thumb"]],
    [CONTROLS[3]![0], "mtp-range-slider b", ["low", "high"]],
    [CONTROLS[4]![0], "mtp-dial b", ["thumb"]],
    [CONTROLS[5]![0], "mtp-number-field b", ["box"]],
    [CONTROLS[6]![0], "mtp-text-field b", ["box"]],
    [CONTROLS[7]![0], "mtp-select b", ["menu"]],
    [CONTROLS[8]![0], "mtp-select b", ["option-1"]],
    [CONTROLS[10]![0], "mtp-multi-select b", ["option-1", "option-2", "option-3"]],
    [CONTROLS[11]![0], "mtp-multi-select b", ["option-1", "option-2", "option-3"]],
    [CONTROLS[12]![0], "mtp-play b", ["button", "slider"]],
  ])("the inputs that Tab reaches: %s", (s, element, expected) => {
    open(source(s), element);
    expect(reached(element.split(" ")[0]!)).toEqual(expected);
  });

  it("the chosen option of a select of buttons, or its first when none is chosen", () => {
    const { write } = open("(string p 'y') (select b p (kind 'buttons') (opt 'x') (opt 'y'))", "mtp-select b");
    expect(reached("mtp-select")).toEqual(["option-2"]);
    write("p", "other");
    expect(reached("mtp-select")).toEqual(["option-1"]);
  });

  it("the radio buttons of a select are one group, of which the browser reaches one", () => {
    open(`${P} (select b p (kind 'radio') ${OPTIONS})`, "mtp-select b");
    const names = [...inputs("mtp-select").values()].map((e) => (e as HTMLInputElement).name);
    expect(names[0]).not.toBe("");
    expect(new Set(names).size).toBe(1);
  });

  it("every input of a stepper", () => {
    const { write } = open(`(real a 0) (stepper s ${STEPS})`, "mtp-stepper s");
    write("a", 2);
    expect(reached("mtp-stepper")).toEqual(["back", "dot-1", "dot-2", "dot-3", "next"]);
  });

  it("the list of a menu in place of the menu while it is open", () => {
    open(`${P} (select b p ${OPTIONS})`, "mtp-select b");
    const menu = input("mtp-select", "menu");
    menu.focus();
    key(menu, "Enter");
    expect(document.activeElement).toBe(document.getElementById(menu.getAttribute("aria-controls")!));
  });

  it("a press on a track moves the focus to the thumb that it moves", () => {
    open("(real a 1) (slider b a (from 0) (to 10))", "mtp-slider b");
    const track = input("mtp-slider", "track");
    pointer(track, "pointerdown", 50);
    expect(document.activeElement).toBe(input("mtp-slider", "thumb"));
    pointer(track, "pointerup", 50);
  });
});

describe("rule control-keys", () => {
  it("the arrows, Home and End on a slider", () => {
    const { value } = open("(real a 2) (slider s a (from 0) (to 10) (step 1))", "mtp-slider s");
    const thumb = input("mtp-slider", "thumb");
    const after = (k: string, init: KeyboardEventInit = {}) => {
      key(thumb, k, init);
      pass(0.05);
      return value("a");
    };
    expect(["ArrowRight", "ArrowUp", "ArrowLeft", "ArrowDown", "End", "Home"].map((k) => after(k))).toEqual([3, 4, 3, 2, 10, 0]);
    expect([after("ArrowRight", { altKey: true }), after("ArrowRight", { ctrlKey: true }), after("ArrowRight", { metaKey: true })]).toEqual([0, 0, 0]);
  });

  it("End stops at the last value at which the thumb stops", () => {
    const { value } = open("(real a 0) (slider s a (from 0) (to 10) (step 4))", "mtp-slider s");
    key(input("mtp-slider", "thumb"), "End");
    expect(value("a")).toBe(8);
  });

  it("the arrows on a dial", () => {
    const { value } = open("(angle a 359) (dial d a (step 1))", "mtp-dial d");
    key(input("mtp-dial", "thumb"), "ArrowUp");
    expect(value("a")).toBe(0);
    key(input("mtp-dial", "thumb"), "ArrowLeft");
    expect(value("a")).toBe(359);
  });

  it("the keys of a menu", () => {
    const { value } = open(`${P} (select b p ${OPTIONS})`, "mtp-select b");
    const menu = input("mtp-select", "menu");
    const list = document.getElementById(menu.getAttribute("aria-controls")!)!;
    const active = () => document.getElementById(list.getAttribute("aria-activedescendant")!)!.textContent!.trim();
    const isOpen = () => menu.getAttribute("aria-expanded") === "true";
    key(menu, "ArrowDown");
    expect([isOpen(), active()]).toEqual([true, "x"]);
    const seen = ["ArrowDown", "End", "ArrowUp", "Home"].map((k) => (key(list, k), active()));
    expect(seen).toEqual(["y", "z", "y", "x"]);
    key(list, "End");
    key(list, "Escape");
    expect([isOpen(), document.activeElement, value("p")]).toEqual([false, menu, "x"]);
    key(menu, " ");
    key(list, "ArrowDown");
    key(list, "Enter");
    pass(0.05);
    expect([isOpen(), value("p")]).toEqual([false, "y"]);
    key(menu, "Enter");
    expect(active()).toBe("y");
    key(list, "Tab");
    expect(isOpen()).toBe(false);
  });

  it("a multi-select keeps its list open once an option is chosen", () => {
    const { value } = open(`${PS} (multi-select b p ${OPTIONS})`, "mtp-multi-select b");
    const menu = input("mtp-multi-select", "menu");
    const list = document.getElementById(menu.getAttribute("aria-controls")!)!;
    key(menu, "ArrowUp");
    key(list, "ArrowDown");
    key(list, " ");
    pass(0.05);
    expect([menu.getAttribute("aria-expanded"), value("p")]).toEqual(["true", ["x", "y"]]);
  });

  it("the arrows on a select of buttons go around", () => {
    const { value } = open(`${P} (select b p (kind 'buttons') ${OPTIONS})`, "mtp-select b");
    const seen: unknown[] = [];
    for (const k of ["ArrowRight", "ArrowDown", "ArrowRight", "ArrowLeft", "ArrowUp"]) {
      key(all("mtp-select [data-mtp-input]").find(tabbable)!, k);
      pass(0.05);
      seen.push([value("p"), (document.activeElement as HTMLElement).dataset.mtpInput]);
    }
    expect(seen).toEqual([
      ["y", "option-2"],
      ["z", "option-3"],
      ["x", "option-1"],
      ["z", "option-3"],
      ["y", "option-2"],
    ]);
  });

  it("the keys of a play with a bar for each step", () => {
    const steps = STEPS.replace("(move a (to 1)", "(move a (from 0) (to 1)");
    const { value } = open(`(real a 0) (play p ${steps} (buttons true))`, "mtp-play p");
    const row = el("mtp-play [role=slider]");
    key(row, "ArrowRight");
    pass(0.5);
    expect(value("a")).toBeCloseTo(0.5, 1);
    key(row, " ");
    const paused = value("a");
    pass(0.5);
    expect(value("a")).toBe(paused);
    key(row, "ArrowRight");
    pass(0.5);
    expect(value("a")).toBeCloseTo(1.5, 1);
    // Step 2 started more than 300 ms ago, so the left arrow plays it again.
    key(row, "ArrowLeft");
    pass(0.1);
    expect(value("a")).toBeCloseTo(1.1, 1);
    // And now less than 300 ms ago, so it plays step 1.
    key(row, "ArrowLeft");
    pass(0.1);
    expect(value("a")).toBeCloseTo(0.1, 1);
  });

  it("a key that repeats, or one held with Control, does nothing on a stepper", () => {
    const { value } = open(`(real a 0) (stepper s ${STEPS})`, "mtp-stepper s");
    const dot = input("mtp-stepper", "dot-3");
    key(dot, "ArrowRight", { repeat: true });
    key(dot, "ArrowRight", { ctrlKey: true });
    pass(1.5);
    expect(value("a")).toBe(0);
    key(dot, "ArrowRight");
    pass(1.5);
    expect(value("a")).toBe(1);
    key(dot, "ArrowRight");
    pass(1.5);
    expect(value("a")).toBe(2);
    key(dot, "ArrowLeft");
    pass(0.5);
    expect(value("a")).toBeCloseTo(1.5, 1);
  });
});

describe("rule page-keys", () => {
  it("the keys of the one play of a page act anywhere on the page", () => {
    const { value } = open(`(real a 0) (play p ${STEPS})`, "mtp-play p");
    key(document.body, " ");
    pass(0.5);
    expect(value("a")).toBeCloseTo(0.5, 1);
  });

  it("not on a page with two copies", () => {
    const { value } = open(`(real a 0) (play p ${STEPS})`, "mtp-play p", "mtp-play p");
    key(document.body, " ");
    pass(0.5);
    expect(value("a")).toBe(0);
  });

  it.each(["input", "textarea", "select", "button", "div contenteditable", "div role=slider"])("not while the focus is on %s", (what) => {
    const { value } = open(`(real a 0) (stepper s ${STEPS})`, "mtp-stepper s");
    const [tag, attr] = what.split(" ");
    const other = document.createElement(tag!);
    if (attr) other.setAttribute(attr.split("=")[0]!, attr.split("=")[1] ?? "true");
    other.tabIndex = 0;
    document.body.append(other);
    other.focus();
    key(other, "ArrowRight");
    pass(0.5);
    expect(value("a")).toBe(0);
  });
});

describe("rule view-keys", () => {
  const LIVE = "(real k 0) (scene s (circle c (r 1))) (canvas v (pan true) (zoom 1 9) s (on-live (jump k 1)) (on-click c (jump k 2)) (on-drag c c.pos))";

  it("Escape in a live copy presses its switch", () => {
    open(LIVE, "mtp-canvas v");
    const quiet = () => el("mtp-canvas").getAttribute("data-mtp-mode") === "quiet";
    input("mtp-canvas", "switch").click();
    expect(quiet()).toBe(false);
    key(input("mtp-canvas", "switch"), "Escape");
    expect(quiet()).toBe(true);
    key(input("mtp-canvas", "switch"), "Escape");
    expect(quiet()).toBe(true);
  });

  it("the switch is a button, which Enter and Space press", () => {
    open(LIVE, "mtp-canvas v");
    expect(input("mtp-canvas", "switch").tagName).toBe("BUTTON");
  });

  it("no key clicks, drags, pans or zooms", () => {
    const { value } = open("(real k 0) (scene s (circle c (r 1))) (canvas v (pan true) (zoom 1 9) s (on-click c (jump k 2)) (on-drag c c.pos))", "mtp-canvas v");
    const box = el("mtp-canvas svg").getAttribute("viewBox");
    for (const k of ["Enter", " ", "ArrowLeft", "ArrowUp", "+", "-", "Escape"]) for (const e of [el("mtp-canvas"), el("mtp-canvas svg"), el("mtp-canvas circle")]) key(e, k);
    pass(0.2);
    expect([value("k"), el("mtp-canvas svg").getAttribute("viewBox"), all("mtp-canvas svg [tabindex]").length]).toEqual([0, box, 0]);
  });
});

describe("rule reduced-motion", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("a control folds at once, and a movement takes its time", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("prefers-reduced-motion: reduce"), addEventListener() {}, removeEventListener() {} }));
    const { value } = open(
      "(real k 0) (scene s (circle c (x k))) (canvas v s (on-live (move k (to 4) (duration 1)))) (slider sl k (from 0) (to 9) (in v))",
      "mtp-canvas v",
      "mtp-slider sl",
    );
    const slider = el("mtp-slider");
    const folds = vi.fn();
    slider.animate = folds as never;
    input("mtp-canvas", "switch").click();
    pass(0.5);
    expect(folds).not.toHaveBeenCalled();
    expect(value("k")).toBeCloseTo(2, 1);
  });

  it("the stylesheet of the controls turns its transitions off", () => {
    open("(real a 1) (slider s a (from 0) (to 9))", "mtp-slider s");
    const css = [...document.querySelectorAll("style")].map((s) => s.textContent).join("\n");
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)[^@]*transition: none/);
  });
});
