// The jumpers (docs/spec/controls.md) with real layout and a real pointer, from .mtpc files of two
// entries each (test/build.ts).
import { describe, expect, it } from "vitest";
import { cdp } from "vitest/browser";
import { type MtpModel, define, runtimeOf } from "../../src/elements.ts";
import { type Entry, control, free, mtpc, none, variable } from "../build.ts";

define();

const session = cdp();

const frames = (n = 2) =>
  new Promise<void>((r) => {
    const step = (k: number) => (k <= 0 ? r() : requestAnimationFrame(() => step(k - 1)));
    step(n);
  });

async function open(tag: string, v: Entry, c: Entry): Promise<MtpModel> {
  document.body.innerHTML = `<mtp-model id="m"></mtp-model><${tag} model="m" name="c"></${tag}>`;
  const model = document.querySelector("mtp-model") as MtpModel;
  model.doc = mtpc(v, c);
  await frames();
  return model;
}

// Values for the look, so that the colors that a control is drawn in can be told apart.
const ACTIVE = "rgb(0, 0, 200)";
const SUBTLE = "rgb(100, 100, 100)";
const HILITE = "rgb(186, 227, 253)";
function tokens(): void {
  const root = document.documentElement.style;
  root.setProperty("--mtp-control-rest", ACTIVE);
  root.setProperty("--mtp-control-active", ACTIVE);
  root.setProperty("--mtp-control-soft", SUBTLE);
  root.setProperty("--mtp-control-highlight", HILITE);
}

const box = (el: Element) => el.getBoundingClientRect();
const center = (el: Element): [number, number] => {
  const b = box(el);
  return [b.left + b.width / 2, b.top + b.height / 2];
};

async function tap([x, y]: [number, number]): Promise<void> {
  for (const type of ["mousePressed", "mouseReleased"] as const)
    await session.send("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons: type === "mousePressed" ? 1 : 0, clickCount: 1 });
  await frames();
}

describe("the jumpers in a browser", () => {
  it("a slider's thumb stands where its value is, and a press on the track writes the value there", async () => {
    const model = await open(
      "mtp-slider",
      variable("k", "real", 0.25),
      control("slider", "c", { target: [0, null], attrs: { label: free("string", "k"), from: free("real", 0), to: free("real", 1), step: none(), ticks: none() } }),
    );
    const track = document.querySelector("mtp-slider .mtp-track")!;
    const thumb = document.querySelector("mtp-slider .mtp-thumb")!;
    const t = box(track);
    expect([box(thumb).width, box(thumb).height]).toEqual([16, 16]);
    expect(center(thumb)[0]).toBeCloseTo(t.left + 8 + 0.25 * (t.width - 16), 0);
    await tap([t.left + 8 + 0.75 * (t.width - 16), t.top + t.height / 2]);
    expect(runtimeOf(model)!.value(0, null) as number).toBeCloseTo(0.75, 1);
    expect(document.activeElement).toBe(thumb);
  });

  describe("a range slider with both thumbs at the to", () => {
    async function range(dir: "ltr" | "rtl"): Promise<{ values: () => number[]; at: (u: number) => [number, number] }> {
      document.body.innerHTML = `<mtp-model id="m"></mtp-model><div dir="${dir}"><mtp-range-slider model="m" name="c"></mtp-range-slider></div>`;
      const model = document.querySelector("mtp-model") as MtpModel;
      const attrs = { label: free("string", "band"), from: free("real", 0), to: free("real", 1), step: none(), ticks: none() };
      model.doc = mtpc(variable("lo", "real", 1), variable("hi", "real", 1), control("range-slider", "c", { low: [0, null], high: [1, null], attrs }));
      await frames();
      const t = box(document.querySelector("mtp-range-slider .mtp-track")!);
      return {
        values: () => [0, 1].map((id) => runtimeOf(model)!.value(id, null) as number),
        at: (u) => [t.left + 8 + u * (t.width - 16), t.top + t.height / 2],
      };
    }

    it.each(["ltr", "rtl"] as const)("a mouse drags the low thumb off them, on a page written %s", async (dir) => {
      const { values, at } = await range(dir);
      const mouse = async (type: "mousePressed" | "mouseMoved" | "mouseReleased", u: number) => {
        const [x, y] = at(u);
        await session.send("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1 });
      };
      await mouse("mousePressed", 1);
      await mouse("mouseMoved", 0.8);
      await mouse("mouseMoved", 0.5);
      const [low, high] = ["low", "high"].map((n) => document.querySelector(`[data-mtp-input="${n}"]`)!);
      expect(document.activeElement).toBe(low);
      // The dot of the held thumb grows over a short transition.
      await new Promise((r) => setTimeout(r, 300));
      expect([low, high].map((e) => getComputedStyle(e!, "::after").width)).toEqual(["10px", "6px"]);
      await mouse("mouseReleased", 0.5);
      expect(values()[0]).toBeCloseTo(0.5, 1);
      expect(values()[1]).toBe(1);
      expect(center(low!)[0]).toBeCloseTo(at(0.5)[0], 0);
    });

    it("a finger drags the low thumb off them, also from a press beside the drawn thumbs", async () => {
      const { values, at } = await range("ltr");
      const finger = async (type: "touchStart" | "touchMove" | "touchEnd", u?: number, off = 0) => {
        const touchPoints = u === undefined ? [] : [{ x: at(u)[0] + off, y: at(u)[1] }];
        await session.send("Input.dispatchTouchEvent", { type, touchPoints });
        await frames(1);
      };
      await finger("touchStart", 1, -12);
      await finger("touchEnd");
      expect(values()).toEqual([1, 1]);
      await finger("touchStart", 1, 12);
      for (const u of [0.9, 0.7, 0.5]) await finger("touchMove", u);
      await finger("touchEnd");
      expect(values()[0]).toBeCloseTo(0.5, 1);
      expect(values()[1]).toBe(1);
    });
  });

  it("a dial's thumb sits on its ring, and a press on the ring writes the value there", async () => {
    const model = await open(
      "mtp-dial",
      variable("theta", { refine: "real", constraints: [["wrap", 0, 360]] }, 0),
      control("dial", "c", { target: [0, null], attrs: { label: free("string", "theta"), step: free({ union: ["real", "none"] }, 15), ticks: none() } }),
    );
    const svg = document.querySelector("mtp-dial svg")!;
    const thumb = document.querySelector("mtp-dial .mtp-thumb")!;
    const s = box(svg);
    const r = 0.4 * s.width;
    expect(center(thumb)[0]).toBeCloseTo(s.left + s.width / 2, 0);
    expect(center(thumb)[1]).toBeCloseTo(s.top + s.height / 2 - r, 0);
    await tap([s.left + s.width / 2 + r, s.top + s.height / 2]);
    expect(runtimeOf(model)!.value(0, null)).toBe(90);
    expect(center(thumb)[0]).toBeCloseTo(s.left + s.width / 2 + r, 0);
    expect(document.querySelectorAll("mtp-dial .mtp-tick").length).toBe(24);
  });

  // The browser scrolls to what gets the focus, which would move the control from under the pointer.
  describe("a press on a control that is partly outside the window", () => {
    const attrs = { label: free("string", "k"), from: free("real", 0), to: free("real", 1), step: none(), ticks: none() };
    const at = (el: EventTarget, type: string, x: number, y: number) =>
      el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, pointerType: "mouse", button: 0 }));

    async function outside(tag: string, ...entries: Entry[]): Promise<MtpModel> {
      document.body.innerHTML = `<mtp-model id="m"></mtp-model><${tag} model="m" name="c" style="position: absolute; top: 20px; left: ${innerWidth - 60}px; width: 300px"></${tag}>`;
      const model = document.querySelector("mtp-model") as MtpModel;
      model.doc = mtpc(...entries);
      await frames();
      scrollTo(0, 0);
      return model;
    }

    it("a slider goes to the value under the pointer", async () => {
      const model = await outside("mtp-slider", variable("k", "real", 1), control("slider", "c", { target: [0, null], attrs }));
      const t = box(document.querySelector(".mtp-track")!);
      at(document.querySelector(".mtp-track")!, "pointerdown", t.left + 40, t.top + 5);
      at(window, "pointerup", t.left + 40, t.top + 5);
      expect(runtimeOf(model)!.value(0, null) as number).toBeCloseTo(32 / (t.width - 16), 3);
      expect(document.activeElement).toBe(document.querySelector(".mtp-thumb"));
      expect(scrollX).toBe(0);
    });

    it("a drag off both thumbs of a range slider goes to the value under the pointer", async () => {
      const model = await outside("mtp-range-slider", variable("lo", "real", 1), variable("hi", "real", 1), control("range-slider", "c", { low: [0, null], high: [1, null], attrs }));
      const track = document.querySelector(".mtp-track")!;
      const t = box(track);
      at(document.querySelector('[data-mtp-input="high"]')!, "pointerdown", t.right - 8, t.top + 5);
      at(window, "pointermove", t.left + 40, t.top + 5);
      at(window, "pointerup", t.left + 40, t.top + 5);
      expect(runtimeOf(model)!.value(0, null) as number).toBeCloseTo(32 / (t.width - 16), 3);
      expect(scrollX).toBe(0);
    });

    it("a dial goes to the value under the pointer", async () => {
      const type = { refine: "real", constraints: [["wrap", 0, 360]] } as const;
      const model = await outside("mtp-dial", variable("theta", type as never, 90), control("dial", "c", { target: [0, null], attrs: { label: free("string", "theta"), step: none(), ticks: none() } }));
      const s = box(document.querySelector("mtp-dial svg")!);
      const [x, y] = [s.left + 0.1 * s.width, s.top + s.height / 2];
      at(document.querySelector(".mtp-ring-hit")!, "pointerdown", x, y);
      at(window, "pointerup", x, y);
      expect(runtimeOf(model)!.value(0, null) as number).toBeCloseTo(270, 0);
      expect(scrollX).toBe(0);
    });
  });

  it("a number field outlines its box in red after a refused commit, and underlines a value that can only be scrubbed", async () => {
    await open(
      "mtp-number-field",
      variable("n", "real", 5),
      control("number-field", "c", { target: [0, null], attrs: { label: free("string", "n"), step: free("real", 1), buttons: free("bool", true), typing: free("bool", true) } }),
    );
    const field = document.querySelector("mtp-number-field .mtp-box")!;
    const before = getComputedStyle(field).borderTopColor;
    const input = document.querySelector("mtp-number-field input") as HTMLInputElement;
    input.focus();
    input.value = "many";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(field.classList.contains("mtp-refused")).toBe(true);
    // The outline comes in over a short transition.
    await new Promise((r) => setTimeout(r, 300));
    expect(getComputedStyle(field).borderTopColor).not.toBe(before);
    expect(box(document.querySelector("mtp-number-field .mtp-live")!).width).toBeLessThanOrEqual(1);

    await open(
      "mtp-number-field",
      variable("n", "real", 5),
      control("number-field", "c", { target: [0, null], attrs: { label: free("string", "n"), step: free("real", 1), buttons: free("bool", false), typing: free("bool", false) } }),
    );
    const value = document.querySelector("mtp-number-field .mtp-value")!;
    expect(getComputedStyle(value).textDecorationStyle).toBe("dotted");
    expect(getComputedStyle(value).cursor).toBe("ew-resize");
  });

  it("a select's menu opens a list under its button, and a press on an option chooses it", async () => {
    const model = await open(
      "mtp-select",
      variable("w", "string", "a"),
      control("select", "c", { target: [0, null], options: [{ value: free("string", "a") }, { value: free("string", "b") }], attrs: { label: free("string", "w"), kind: free("string", "menu") } }),
    );
    const button = document.querySelector("mtp-select .mtp-menu-button")!;
    await tap(center(button));
    const list = document.querySelector("mtp-select .mtp-listbox")!;
    expect(box(list).top).toBeGreaterThanOrEqual(box(button).bottom);
    await tap(center(document.querySelectorAll("mtp-select .mtp-option")[1]!));
    expect(runtimeOf(model)!.value(0, null)).toBe("b");
    expect(getComputedStyle(list).display).toBe("none");
  });

  it("a menu with nothing chosen shows its label in its button, in a quieter color than a chosen option's", async () => {
    tokens();
    await open(
      "mtp-select",
      variable("w", "string", "z"),
      control("select", "c", { target: [0, null], options: [{ value: free("string", "a") }, { value: free("string", "b") }], attrs: { label: free("string", "w"), kind: free("string", "menu") } }),
    );
    expect(getComputedStyle(document.querySelector("mtp-select .mtp-placeholder")!).color).toBe(SUBTLE);
    expect(getComputedStyle(document.querySelector("mtp-select .mtp-menu-text")!).color).toBe(ACTIVE);
  });

  it("a toggle's checkbox is drawn by the runtime, with the native checkbox unseen in the page", async () => {
    tokens();
    const model = await open(
      "mtp-toggle",
      variable("b", "bool", false),
      control("toggle", "c", {
        target: [0, null],
        attrs: { label: free("string", "show") },
      }),
    );
    const input = document.querySelector("mtp-toggle input") as HTMLInputElement;
    const label = document.querySelector("mtp-toggle label")!;
    expect(input.type).toBe("checkbox");
    expect(getComputedStyle(input).opacity).toBe("0");
    const drawn = () => getComputedStyle(label, "::before");
    const mark = () => getComputedStyle(label, "::after");
    expect([drawn().width, drawn().height]).toEqual(["16px", "16px"]);
    expect(drawn().backgroundColor).not.toBe(HILITE);
    expect(mark().content).toBe("none");
    // A press on the drawn box reaches the native checkbox through its label.
    const b = box(label);
    await tap([b.left + 8, b.top + b.height / 2]);
    expect(runtimeOf(model)!.value(0, null)).toBe(true);
    expect(input.checked).toBe(true);
    expect(drawn().backgroundColor).toBe(HILITE);
    expect(drawn().borderTopColor).toBe(ACTIVE);
    expect(mark().content).not.toBe("none");
    expect(mark().borderRightColor).toBe(ACTIVE);
    // The mixed state, of a toggle whose group's members differ, is a bar.
    input.checked = false;
    input.indeterminate = true;
    expect(drawn().backgroundColor).toBe(HILITE);
    expect([mark().width, mark().height, mark().backgroundColor]).toEqual(["8px", "2px", ACTIVE]);
  });

  it("a drawn checkbox shows a focus ring when the native checkbox has the focus from the keyboard", async () => {
    tokens();
    await open(
      "mtp-multi-select",
      variable("l", { list: "string" }, []),
      control("multi-select", "c", { target: [0, null], options: [{ value: free("string", "a") }], attrs: { label: free("string", "l"), kind: free("string", "checkbox") } }),
    );
    const line = document.querySelector("mtp-multi-select .mtp-mark")!;
    expect(getComputedStyle(line, "::before").outlineStyle).toBe("none");
    // A key pressed before the focus moves makes the browser count the focus as from the keyboard.
    await session.send("Input.dispatchKeyEvent", { type: "keyDown", key: "Shift", code: "ShiftLeft", windowsVirtualKeyCode: 16 });
    await session.send("Input.dispatchKeyEvent", { type: "keyUp", key: "Shift", code: "ShiftLeft", windowsVirtualKeyCode: 16 });
    (line.querySelector("input") as HTMLInputElement).focus();
    expect(getComputedStyle(line, "::before").outlineStyle).toBe("solid");
    expect(getComputedStyle(line, "::before").outlineWidth).toBe("2px");
  });

  it("a select's radio buttons are drawn by the runtime as round marks", async () => {
    tokens();
    const model = await open(
      "mtp-select",
      variable("w", "string", "a"),
      control("select", "c", { target: [0, null], options: [{ value: free("string", "a") }, { value: free("string", "b") }], attrs: { label: free("string", "w"), kind: free("string", "radio") } }),
    );
    const [first, second] = [...document.querySelectorAll("mtp-select .mtp-mark")];
    expect(getComputedStyle(first!.querySelector("input")!).opacity).toBe("0");
    expect(getComputedStyle(first!, "::before").borderTopLeftRadius).toBe("50%");
    expect(getComputedStyle(first!, "::before").backgroundColor).toBe(HILITE);
    expect(getComputedStyle(first!, "::after").backgroundColor).toBe(ACTIVE);
    expect(getComputedStyle(first!, "::after").borderTopLeftRadius).toBe("50%");
    expect(getComputedStyle(second!, "::after").content).toBe("none");
    const b = box(second!);
    await tap([b.left + 8, b.top + b.height / 2]);
    expect(runtimeOf(model)!.value(0, null)).toBe("b");
    expect(getComputedStyle(second!, "::before").borderTopColor).toBe(ACTIVE);
  });
});
