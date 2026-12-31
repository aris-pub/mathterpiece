// The check of a .mtpc that matches the schema against the rules of docs/spec/compiled-format.md that a
// JSON schema cannot express, before the runtime runs any part of it (docs/spec/compiler-runtime.md,
// rule corrupt-mtpc). scripts/check_mtpc.py makes the same checks for the compiler.
import SCHEMA from "virtual:mtpc-schema";
import { compare, readInt, readRatio } from "./exact.ts";

type Json = unknown;
type Names = ReadonlyMap<string, number>;
interface Entry {
  kind: string;
  "full-name": string | null;
  classes: string[];
  parent: number | null;
  attrs: Record<string, Json>;
  [member: string]: Json;
}
interface File {
  types: Json[];
  defaults: Record<string, Record<string, Json>>;
  functions: { params: [string, number][]; result: number; body: Json[] }[];
  objects: Entry[];
}

const FORMS = new Set(
  "value read object local let if or? list point text rec part spread is check wrap function fn call random move with-lag".split(" "),
);
const MADE_BY_RUNTIME = new Set(["name", "members", "pos", "shift", "x", "y", "step", "playing"]);
const BOX = ["x", "y", "width", "height"];
const LIMIT = 1e150;

/** The attributes that every entry of a kind has, as its schema lists them. */
const attributesOf = (() => {
  const known = new Map<string, string[]>();
  return (kind: string): string[] => {
    let found = known.get(kind);
    if (!found) {
      const defs = (SCHEMA as { $defs: Record<string, { properties: { attrs: { properties: object } } }> }).$defs;
      const all = Object.keys(defs[`entry-${kind}`]!.properties.attrs.properties);
      known.set(kind, (found = kind === "canvas" ? all.filter((a) => !BOX.includes(a)) : all));
    }
    return found;
  };
})();

const isExpression = (x: Json): x is Json[] => Array.isArray(x) && x.length > 1 && typeof x[0] === "string" && FORMS.has(x[0]);

class Problem extends Error {}

class Check {
  constructor(private file: File) {}

  private fail(where: string, what: string): never {
    throw new Problem(`${where}: ${what}`);
  }

  run(): void {
    this.types();
    for (const [kind, shared] of Object.entries(this.file.defaults)) {
      for (const [attr, c] of Object.entries(shared)) this.container(`defaults/${kind}/${attr}`, c);
    }
    this.file.functions.forEach((f, i) => {
      const where = `functions/${i}`;
      let names: Names = new Map();
      for (const [name, t] of f.params) names = this.bind(where, names, name, t);
      this.type(where, f.result);
      this.expression(where, f.body, names);
    });
    this.entries();
  }

  // Types and values --------------------------------------------------------------------

  private types(): void {
    const seen = new Set<string>();
    this.file.types.forEach((t, i) => {
      const where = `types/${i}`;
      const text = JSON.stringify(t);
      if (seen.has(text)) this.fail(where, "the type is listed twice");
      seen.add(text);
      if (typeof t === "string") return;
      const [head, ...rest] = t as [string, ...Json[]];
      const inside =
        head === "function" ? [...(rest[0] as number[]), rest[1] as number] : head === "union" ? (rest as number[]) : head === "object" ? [] : [rest[0] as number];
      if (inside.some((j) => j >= i)) this.fail(where, "a type inside it does not come before it");
      if (head !== "where") return;
      for (const [op, c] of rest[1] as [string, Json][]) {
        if (op !== "length") for (const v of op === "one-of" ? (c as Json[]) : [c]) this.value(where, v, rest[0] as number);
      }
    });
  }

  private type(where: string, t: number): void {
    if (t >= this.file.types.length) this.fail(where, `there is no type ${t}`);
  }

  /** The types that a union is made of, or the one type. */
  private kinds(t: number): number[] {
    const written = this.file.types[t];
    return Array.isArray(written) && written[0] === "union" ? (written.slice(1) as number[]) : [t];
  }

  private value(where: string, v: Json, t: number): void {
    if (!this.holds(v, t)) this.fail(where, `${JSON.stringify(v).slice(0, 60)} is not a value of its type, ${JSON.stringify(this.file.types[t])}`);
  }

  private holds(v: Json, t: number): boolean {
    const type = this.file.types[t]!;
    if (typeof type === "string") return this.isPlain(v, type);
    const [head, ...rest] = type as [string, ...Json[]];
    const inner = rest[0] as number;
    switch (head) {
      case "list":
        return Array.isArray(v) && v.every((x) => this.holds(x, inner));
      case "modular":
        return this.holds(v, inner) && Number(v) >= (rest[1] as number) && Number(v) < (rest[2] as number);
      case "where":
        return this.holds(v, inner) && (rest[1] as [string, Json][]).every((c) => this.meets(v, c, inner));
      case "union": {
        const none = (m: Json) => this.file.types[m as number] === "none";
        if (v === null) return rest.some(none);
        const others = rest.filter((m) => !none(m)) as number[];
        if (others.length === 1) return this.holds(v, others[0]!);
        if (!Array.isArray(v) || v.length !== 2 || !Number.isInteger(v[0])) return false;
        const m = rest[v[0] as number];
        return m !== undefined && !none(m) && this.holds(v[1], m as number);
      }
      case "object":
        if (Array.isArray(v)) {
          const own = this.file.types[v[0] as number];
          return v.length === 2 && own !== undefined && own !== "none" && !(Array.isArray(own) && own[0] === "object") && this.holds(v[1]!, v[0] as number);
        }
        return Number.isInteger(v) && (this.file.objects[v as number]?.classes.includes(rest[0] as string) ?? false);
      default:
        return false;
    }
  }

  private isPlain(v: Json, type: string): boolean {
    const reals = (n: number) => Array.isArray(v) && v.length === n && v.every(isReal);
    switch (type) {
      case "none":
        return v === null;
      case "bool":
        return typeof v === "boolean";
      case "string":
        return typeof v === "string";
      case "int":
        return isInt(v);
      case "real":
        return isReal(v);
      case "ratio": {
        if (!Array.isArray(v) || v.length !== 2 || !v.every(isInt)) return false;
        const [n, d] = v.map(BigInt) as [bigint, bigint];
        return d > 0n && gcd(n, d) === 1n;
      }
      case "complex":
      case "point":
        return reals(2);
      case "color":
        return (reals(4) || (reals(8) && JSON.stringify((v as Json[]).slice(0, 4)) !== JSON.stringify((v as Json[]).slice(4)))) && (v as number[]).every((c) => c >= 0 && c <= 1);
      default:
        return false;
    }
  }

  private meets(v: Json, [op, c]: [string, Json], base: number): boolean {
    if (op === "length") return (typeof v === "string" ? [...v].length : (v as Json[]).length) === c;
    if (op === "one-of") return (c as Json[]).some((x) => JSON.stringify(x) === JSON.stringify(v));
    const read = (x: Json) => (this.file.types[base] === "ratio" ? readRatio(x) : typeof x === "string" ? readInt(x) : (x as number));
    const d = compare(read(v), read(c));
    return op === ">=" ? d >= 0 : op === ">" ? d > 0 : op === "<=" ? d <= 0 : d < 0;
  }

  // Containers and expressions ----------------------------------------------------------

  private container(where: string, written: Json): void {
    const c = written as Record<string, Json>;
    this.type(where, c.type as number);
    for (const form of ["free", "const"]) if (form in c) this.value(where, c[form], c.type as number);
    for (const form of ["free-from", "const-from", "bound"]) {
      const e = c[form] as Json[] | undefined;
      if (!e) continue;
      if (e[0] === "value" || e[0] === "object") this.fail(where, "an expression known when compiling is not folded");
      this.expression(`${where}/${form}`, e, new Map());
    }
  }

  private entry(where: string, i: Json): Entry {
    const found = this.file.objects[i as number];
    if (!found) this.fail(where, `there is no entry ${String(i)}`);
    return found;
  }

  private reference(where: string, ref: Json): void {
    const [id, attr] = ref as [number, string | null];
    const e = this.entry(where, id);
    const variable = e.kind === "variable";
    const ok = attr === null ? variable : !variable && (attr in e.attrs || attributesOf(e.kind).includes(attr) || MADE_BY_RUNTIME.has(attr));
    if (!ok) this.fail(where, `entry ${id} has no container ${JSON.stringify(attr)}`);
  }

  private bind(where: string, names: Names, name: string, t: number): Names {
    this.type(where, t);
    if (names.has(name)) this.fail(where, `"${name}" is bound again inside its binding`);
    return new Map([...names, [name, t]]);
  }

  private fn(where: string, f: Json): void {
    if (typeof f === "number" && f >= this.file.functions.length) this.fail(where, `there is no function ${f}`);
  }

  private expression(where: string, e: Json[], names: Names): void {
    const [form, t, ...rest] = e as [string, number, ...Json[]];
    this.type(where, t);
    const go = (x: Json, within = names) => this.expression(where, x as Json[], within);
    switch (form) {
      case "value":
        return this.value(where, rest[0], t);
      case "read":
        return this.reference(where, rest);
      case "object":
        this.entry(where, rest[0]);
        return this.value(where, rest[0], t);
      case "local": {
        const bound = names.get(rest[0] as string);
        if (bound === undefined) this.fail(where, `no binding of "${String(rest[0])}" is around it`);
        const around = this.kinds(bound);
        if (this.kinds(t).some((m) => !around.includes(m))) this.fail(where, `"${String(rest[0])}" has another type where it is bound`);
        return;
      }
      case "let": {
        let within = names;
        for (const [name, x] of rest[0] as [string, Json[]][]) {
          go(x, within);
          within = this.bind(where, within, name, x[1] as number);
        }
        return go(rest[1], within);
      }
      case "fn": {
        let within = names;
        for (const [name, p] of rest[0] as [string, number][]) within = this.bind(where, within, name, p);
        return go(rest[1], within);
      }
      case "text":
        for (const part of rest[0] as Json[]) if (typeof part !== "string") go((part as Json[])[0]);
        return;
      case "rec":
        for (const [attr, c] of Object.entries(rest[1] as Record<string, Record<string, Json>>)) {
          if (c.bound) go(c.bound);
          else if ("const" in c) this.container(`${where}/${attr}`, c);
          else this.fail(where, `the attribute "${attr}" of a rec is neither const nor bound`);
        }
        return;
      case "function":
        return this.fn(where, rest[0]);
      case "call": {
        const [f, args, named] = rest as [Json, Json[], Record<string, Json>];
        if (isExpression(f)) go(f);
        else this.fn(where, f);
        if (typeof f === "number" && (args.length !== this.file.functions[f]!.params.length || Object.keys(named).length > 0)) {
          this.fail(where, `function ${f} has other parameters`);
        }
        for (const x of [...args, ...Object.values(named)]) go(x);
        return;
      }
      case "random":
        this.reference(where, rest[2]);
        for (const x of (rest.slice(3) as Json[][]).flat()) go(x as Json);
        return;
      case "move": {
        const m = rest[0] as Record<string, Json>;
        if (m.target === null && (m.to || m.ease || m.path)) this.fail(where, "a movement of none has only a duration and a lag");
        for (const ref of (m.target ?? []) as Json[]) this.reference(where, ref);
        for (const part of ["to", "ease", "path"]) if (m[part]) go(m[part]);
        return;
      }
      case "with-lag": {
        const g = rest[0] as { defaults: { ease: Json }; members: Json[] };
        if (g.defaults.ease) go(g.defaults.ease);
        g.members.forEach((m, i) => this.expression(`${where}/${i}`, m as Json[], names));
        return;
      }
      default:
        if (form === "is") this.type(where, rest.pop() as number);
        for (const part of rest) if (isExpression(part)) go(part);
    }
  }

  // Entries -----------------------------------------------------------------------------

  private entries(): void {
    const seen = new Set<string>();
    this.file.objects.forEach((o, i) => {
      const where = `objects/${i}`;
      const full = o["full-name"];
      const id = `${o.kind} ${full}`;
      if (full !== null && seen.has(id)) this.fail(where, `another ${o.kind} has the name ${full}`);
      seen.add(id);
      this.parents(where, i);
      const shared = this.file.defaults[o.kind] ?? {};
      for (const attr of attributesOf(o.kind)) if (!(attr in o.attrs) && !(attr in shared)) this.fail(where, `the attribute "${attr}" is missing`);
      for (const [attr, c] of Object.entries(o.attrs)) this.container(`${where}/${attr}`, c);
      if (o.exists) this.container(`${where}/exists`, o.exists);
      this.members(where, i, o);
    });
  }

  private parents(where: string, i: number): void {
    const seen = new Set([i]);
    for (let at = this.file.objects[i]!.parent; at !== null; at = this.entry(where, at).parent) {
      if (seen.has(at)) this.fail(where, "it is its own parent, through other entries");
      seen.add(at);
    }
  }

  private members(where: string, i: number, o: Entry): void {
    for (const m of ["members", "terms", "views", "canvases"]) for (const j of (o[m] ?? []) as Json[]) this.entry(`${where}/${m}`, j);
    for (const j of (o.members ?? []) as number[]) {
      if (this.file.objects[j]!.parent !== i) this.fail(where, `entry ${j} is a member and has another parent`);
    }
    for (const m of ["clip", "source"]) if (typeof o[m] === "number") this.entry(`${where}/${m}`, o[m]);
    if (o.kind === "variable") this.container(`${where}/value`, o.value);
    else if (o.value) this.expression(`${where}/value`, o.value as Json[], new Map());
    for (const m of ["target", "low", "high"]) for (const ref of (o[m] ?? []) as Json[]) this.reference(`${where}/${m}`, ref);
    for (const e of (o.items ?? []) as Json[][]) this.expression(`${where}/items`, e, new Map());
    for (const m of ["formula", "effect"]) if (o[m]) this.expression(`${where}/${m}`, o[m] as Json[], new Map());
    if (o.movement) {
      const names: Names = typeof o.as === "string" ? new Map([[o.as, this.file.types.indexOf("point")]]) : new Map();
      this.expression(`${where}/movement`, o.movement as Json[], names);
      const view = o.parent === null ? null : this.file.objects[o.parent]!.kind;
      if (view === null || !["canvas", "display", "readout"].includes(view)) this.fail(where, "the parent of a listener is not a view");
    }
    for (const g of (o.guards ?? []) as Record<string, Json>[]) {
      this.reference(`${where}/guards`, g.container);
      this.expression(`${where}/guards`, g.limit as Json[], new Map());
      if (g.exists) this.container(`${where}/guards`, g.exists);
    }
    for (const p of (o.options ?? []) as Record<string, Json>[]) {
      for (const c of [p.value, p.label, p.exists]) if (c) this.container(`${where}/options`, c);
    }
  }
}

function isInt(v: Json): v is number | string {
  if (typeof v === "string") return /^-?[1-9][0-9]*$/.test(v) && !Number.isSafeInteger(Number(v));
  return Number.isSafeInteger(v);
}

const isReal = (v: Json): v is number => typeof v === "number" && Math.abs(v) <= LIMIT;

function gcd(a: bigint, b: bigint): bigint {
  while (b !== 0n) [a, b] = [b, a % b];
  return a < 0n ? -a : a;
}

/** Why a .mtpc that matches the schema breaks the format, or null when it does not. */
export function corruptProblem(file: unknown): string | null {
  try {
    new Check(file as File).run();
    return null;
  } catch (err) {
    if (err instanceof Problem) return `the .mtpc is corrupt: ${err.message}`;
    throw err;
  }
}
