// The live model of a .mtpc as the compiler writes it, for the tests.
import { type Doc, load } from "../src/doc.ts";
import { Runtime } from "../src/runtime.ts";

/** A .mtpc as JSON gives it. A test may change its parts before it loads it. */
// biome-ignore lint/suspicious/noExplicitAny: the tests reach into the file freely.
export type File = any;

/** The live model of a file. */
export class FileRuntime extends Runtime {
  constructor(file: File) {
    super(load(structuredClone(file)) as Doc);
  }
}

/** The index in a file of the entry with a full name. */
export function idIn(file: File, name: string): number {
  return file.objects.findIndex((o: { "full-name": string | null }) => o["full-name"] === name);
}

/** A variable by its full name, as the pair that reads and writes take. One that is declared in the
 * scene, in a record or in a formula is an attribute of that object. */
export function at(rt: Runtime, name: string): [number, string | null] {
  const id = rt.find(name);
  if (id !== undefined) return [id, null];
  const dot = name.lastIndexOf(".");
  const attr = name.slice(dot + 1);
  const holder = dot < 0 ? rt.objects.findIndex((o) => o.kind === "scene" && attr in o.attrs) : (rt.find(name.slice(0, dot)) ?? -1);
  if (holder < 0) throw new Error(`no variable named ${name}`);
  return [holder, attr];
}
