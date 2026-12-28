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
