// Conformance tests of the rules step-read and explore-mode (docs/spec/time.md).
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { compile } from "../compile.ts";
import { page, pass } from "../controls/shared.ts";

const SOURCE = "(real k 0) (real j 0) (KIND p (in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1))))";

function open(kind: "play" | "stepper") {
  const model = page(`<mtp-${kind} model="m" name="p"></mtp-${kind}>`, compile(SOURCE.replace("KIND", kind)));
  const rt = runtimeOf(model)!;
  const el = document.querySelector(`mtp-${kind}`)!;
  return { rt, el, step: () => rt.value(rt.id("p"), "step"), playing: () => rt.value(rt.id("p"), "playing"), write: (n: string, v: number) => rt.write(rt.id(n), null, v) };
}

describe.each(["play", "stepper"] as const)("rule step-read: the step of a %s", (kind) => {
  it("is 0, and it is not playing, while the containers are in no state", () => {
    const { step, playing } = open(kind);
    expect([step(), playing()]).toEqual([0, false]);
  });

  it("is the highest step whose state the containers are in", () => {
    const { step, write } = open(kind);
    write("k", 2);
    expect(step()).toBe(2);
    write("k", 1);
    expect(step()).toBe(1);
    write("k", 1.5);
    expect(step()).toBe(0);
  });

  it("does not depend on a container that it does not write", () => {
    const { step, write } = open(kind);
    write("k", 1);
    write("j", 7);
    expect(step()).toBe(1);
  });
});

describe("rule step-read: a play that plays", () => {
  it("is at the last step that has started", () => {
    const { el, step, playing } = open("play");
    (el.querySelector("[data-mtp-input=button]") as HTMLElement).click();
    pass(0.5);
    expect([step(), playing()]).toEqual([1, true]);
    pass(1);
    expect([step(), playing()]).toEqual([2, true]);
    pass(1);
    expect([step(), playing()]).toEqual([2, false]);
  });
});

describe("rule explore-mode: a play or a stepper", () => {
  it.each(["play", "stepper"] as const)("a %s shows the word Exploring while its step is 0", (kind) => {
    const { el, write } = open(kind);
    const shows = () => !(el.querySelector(".mtp-exploring") as HTMLElement).hidden;
    write("k", 1.5);
    pass(0.1);
    expect(shows()).toBe(true);
    write("k", 2);
    pass(0.1);
    expect(shows()).toBe(false);
  });
});
