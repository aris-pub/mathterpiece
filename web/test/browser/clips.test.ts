// What the clips of a group leave of its members on the screen while an on-show or an on-hide moves the
// group (docs/spec/scene.md, rule clips), against a button that moves a group that is drawn alike.
import { describe, expect, it } from "vitest";
import { type MtpModel, runtimeOf } from "../../src/elements.ts";
import { input, page, pass } from "../conformance/controls/shared.ts";
import { doc } from "../helpers.ts";

const SHAPES = ["sky", "sun", "hill", "edge"];
const STEP = 6;

function figure() {
  const canvas = (name: string) => `<mtp-canvas model="m" name="${name}" style="display: inline-block; width: 300px"></mtp-canvas>`;
  // A stand-in takes no press, so it takes them here for the points of the screen that it covers.
  const model = page(
    `<style>[data-mtp-id] { pointer-events: all !important }</style>${canvas("left")}${canvas("right")}<mtp-button model="m" name="show"></mtp-button><mtp-button model="m" name="hide"></mtp-button>`,
    doc("show-clip"),
  ) as MtpModel;
  const rt = runtimeOf(model)!;
  /** For each point of a grid over a canvas, the first letter of the shape that covers it. */
  const covered = (name: string, group: string): string[] => {
    const svg = document.querySelector(`mtp-canvas[name="${name}"] svg`)!;
    const names = new Map(SHAPES.map((n) => [String(rt.id(`${n}-${group}`)), n[0]!]));
    const box = svg.getBoundingClientRect();
    const rows: string[] = [];
    for (let y = STEP / 2; y < box.height; y += STEP) {
      let row = "";
      for (let x = STEP / 2; x < box.width; x += STEP) {
        const id = document.elementFromPoint(box.left + x, box.top + y)?.getAttribute("data-mtp-id");
        row += names.get(id ?? "") ?? ".";
      }
      rows.push(row);
    }
    return rows;
  };
  return {
    left: () => covered("left", "g"),
    right: () => covered("right", "e"),
    set: (on: boolean) => {
      rt.write(rt.id("on"), null, on);
      input(`mtp-button[name="${on ? "show" : "hide"}"]`, "button").click();
    },
  };
}

const letters = (rows: string[]) => new Set(rows.join(""));

describe("rule clips: a group that an on-show or an on-hide moves", () => {
  it("covers the same points of the screen as a group that a button moves", () => {
    const f = figure();
    pass(0.1);
    f.set(true);
    for (const step of [0.1, 0.2, 0.3, 0.2, 0.15]) {
      pass(step);
      expect(document.querySelectorAll("[data-mtp-stand-in]").length).toBeGreaterThan(0);
      expect(f.left()).toEqual(f.right());
      expect(letters(f.left()).size).toBeGreaterThan(3);
    }
    pass(0.2);
    expect(document.querySelectorAll("[data-mtp-stand-in]").length).toBe(0);
    expect(f.left()).toEqual(f.right());
    f.set(false);
    for (const step of [0.1, 0.4, 0.3]) {
      pass(step);
      expect(f.left()).toEqual(f.right());
      expect(letters(f.left()).size).toBeGreaterThan(3);
    }
    pass(0.4);
    expect([...letters(f.left())]).toEqual(["."]);
  });
});
