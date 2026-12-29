// Conformance tests of the rule known-when-compiling (docs/spec/binding-time.md) for random values.
import { idIn } from "../../file-runtime.ts";
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { RANDOM } from "./shared.ts";

describe("rule known-when-compiling: a random value is known only while drawing", () => {
  it("is not written as a value in the .mtpc", () => {
    const doc = compile(RANDOM);
    const a = doc.objects[idIn(doc, "a")]! as { value: { bound?: unknown } };
    expect(a.value.bound).toBeDefined();
  });
});
