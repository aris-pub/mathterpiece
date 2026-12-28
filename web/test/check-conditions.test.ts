// A check gives the value of its expression, and none where the value breaks one of its
// conditions (docs/spec/compiled-format.md, rule mtpc-expressions, and docs/spec/well-formedness.md,
// rule unproved-conditions). Each kind of condition has its own test: a comparison, (length n) on a
// string and on a list, and (one-of v...).
import { type File, FileRuntime, idIn } from "./file-runtime.ts";
import { describe, expect, it } from "vitest";
import type { Runtime } from "../src/runtime.ts";
import { doc, load } from "./helpers.ts";

/** The fixture with the conditions of the check of one variable replaced, and its expression
 * made to read another variable when reads is given. The compiler writes no check with one-of,
 * nor one of a list, so these are made here from the checks that it does write. */
function withCheck(name: string, conditions: unknown[], reads?: string): Runtime {
  const d: File = doc("check-conditions");
  const [, t, inner] = d.objects[idIn(d, name)].value.bound;
  const id = reads === undefined ? null : idIn(d, reads);
  const read = id === null ? inner : ["read", d.objects[id].value.type, id, null];
  const base = id === null ? d.types[d.types[t][1]][1] : read[1];
  d.types.push(["where", base, conditions]);
  d.types.push(["union", d.types.length - 1, d.types.indexOf("none")]);
  d.objects[idIn(d, name)].value = { type: d.types.length - 1, bound: ["check", d.types.length - 1, read] };
  return new FileRuntime(d);
}

describe("a check", () => {
  it("passes a string of the length of (length n) and refuses any other", () => {
    const rt = load("check-conditions");
    const v = () => rt.value(rt.id("a"), null);
    expect(v()).toBe("xy");
    rt.write(rt.id("b"), null, "xyz");
    expect(v()).toBeNull();
    rt.write(rt.id("b"), null, "x");
    expect(v()).toBeNull();
    rt.write(rt.id("b"), null, "yz");
    expect(v()).toBe("yz");
  });

  it("passes a list of the length of (length n) and refuses any other", () => {
    const rt = withCheck("a", [["length", 2]], "xs");
    const v = () => rt.value(rt.id("a"), null);
    expect(v()).toEqual([1, 2]);
    rt.write(rt.id("xs"), null, [1, 2, 3]);
    expect(v()).toBeNull();
  });

  it("passes a number that meets a comparison and refuses any other", () => {
    const rt = load("check-conditions");
    expect(rt.value(rt.id("m"), null)).toBe(1);
    rt.write(rt.id("n"), null, -1);
    expect(rt.value(rt.id("m"), null)).toBeNull();
  });

  it("passes one of the choices of (one-of v...) and refuses any other", () => {
    const ints = withCheck("m", [["one-of", [1, 2]]]);
    expect(ints.value(ints.id("m"), null)).toBe(1);
    ints.write(ints.id("n"), null, 3);
    expect(ints.value(ints.id("m"), null)).toBeNull();

    const strings = withCheck("a", [["one-of", ["xy", "ab"]]]);
    expect(strings.value(strings.id("a"), null)).toBe("xy");
    strings.write(strings.id("b"), null, "cd");
    expect(strings.value(strings.id("a"), null)).toBeNull();
  });
});
