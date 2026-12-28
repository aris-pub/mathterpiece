// Loading the .mtpc files the compiler writes from test/fixtures/runtime/*.mtp (built by
// `just web-examples`).
import { FileRuntime } from "./file-runtime.ts";
import type { File } from "./file-runtime.ts";
import type { Expr } from "../src/doc.ts";
import type { Runtime } from "../src/runtime.ts";

const docs = import.meta.glob("./data/runtime/*.mtpc", { query: "?raw", import: "default", eager: true });

/** A fresh copy of the document compiled from test/fixtures/runtime/<name>.mtp. */
export function doc(name: string): File {
  const raw = docs[`./data/runtime/${name}.mtpc`] as string | undefined;
  if (!raw) throw new Error(`${name} is not compiled; run just web-examples`);
  return JSON.parse(raw) as File;
}

/** The text of the document compiled from test/fixtures/runtime/<name>.mtp, as written. */
export function source(name: string): string {
  const raw = docs[`./data/runtime/${name}.mtpc`] as string | undefined;
  if (!raw) throw new Error(`${name} is not compiled; run just web-examples`);
  return raw;
}

export function load(name: string): Runtime {
  return new FileRuntime(doc(name));
}

/** The id of the animation that the button run-NAME of a fixture plays: an animation declaration
 * is a template, so a fixture reaches each through a button. */
export function played(rt: Runtime, name: string): Expr {
  return rt.objects[rt.id(`run-${name}`)]!.effect!;
}
