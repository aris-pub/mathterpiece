import { readFileSync } from "node:fs";
import { it } from "vitest";
import { Runtime } from "../src/runtime.ts";

it("debug", () => {
  const doc = JSON.parse(readFileSync("test/data/zz.mtpc", "utf8"));
  const rt = new Runtime(doc);
  let out: string;
  try {
    out = JSON.stringify(["a","b","c"].map((x) => rt.value(rt.id(x), null)));
  } catch (e) {
    out = `error ${(e as Error).message} ${(e as Error).stack?.split("\n").slice(0, 8).join(" | ")}`;
  }
  throw new Error(`OUT ${out}`);
});
