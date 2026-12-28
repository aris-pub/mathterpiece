// Conformance tests of the rule runtime-adds-no-objects (docs/spec/compiler-runtime.md).
import { runtimeOf } from "../../../src/elements.ts";
import { describe, expect, it } from "vitest";
import { compile, live } from "../compile.ts";
import { FIGURE, page } from "./shared.ts";

describe("rule runtime-adds-no-objects: the live model holds the objects of the .mtpc", () => {
  it("drawing and writing add no object", () => {
    const doc = compile(FIGURE);
    const count = doc.objects.length;
    const model = page(`<mtp-canvas model="m" name="v"></mtp-canvas>`, doc);
    runtimeOf(model)!.write(runtimeOf(model)!.id("k"), null, 4);
    expect(runtimeOf(model)!.doc.objects.length).toBe(count);
  });
});
