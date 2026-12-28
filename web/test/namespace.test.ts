// Namespaces (mtp-4rc; docs/reference.md, "Namespaces").
import { describe, expect, it } from "vitest";
import { draw, paintCss } from "../src/svg.ts";
import { at } from "./file-runtime.ts";
import { load } from "./helpers.ts";

describe("a namespace", () => {
  it("is read through its members", () => {
    const rt = load("namespace");
    expect(rt.value(rt.id("c"), "r")).toBe(0.4);
    rt.write(...at(rt, "theme.gap"), 1.5);
    expect(rt.value(rt.id("c"), "r")).toBe(1.5);
  });

  it("is never drawn", () => {
    const rt = load("namespace");
    const svg = draw(rt, rt.id("v"));
    expect(svg.querySelector(`[data-mtp-id="${rt.id("theme")}"]`)).toBeNull();
  });
});
