// The live model: reads an .mtpc (docs/mtpc.md), turns each expression into a function once,
// and holds the value of every variable and attribute. A write changes a free one and forgets
// only what depends on it; a bound one is computed again the next time it is read (data-model.md, "How reactivity
// works"). The compiler has proved every type, so nothing here checks or converts one.
import { arcBox } from "./arc.ts";
import { curveBox } from "./curve.ts";
import {
  BUILTINS,
  Complex,
  LIMIT,
  Ref,
  Tagged,
  Undefined,
  apply,
  compose,
  equal,
  exactly,
  light,
  pointsMean,
  roundHalfAway,
  scaledProduct,
  wrapInto,
} from "./builtins.ts";
import type { Clamp, Doc, Expr, Obj, Attribute, Type } from "./doc.ts";
import { isBound, isStart } from "./doc.ts";
import { cssVariable } from "./css.ts";
import * as exact from "./exact.ts";
import { isBig, toExact, toReal, type Exact } from "./exact.ts";
import { format, pyStr } from "./format.ts";
import { shuffle, unit } from "./random.ts";

export { cssVariable };

// What an instance gives its members and reads from them, as a group does.
const SPREAD = new Set([
  "fill",
  "stroke",
  "stroke-width",
  "opacity",
  "fill-opacity",
  "stroke-opacity",
  "dash",
  "dash-offset",
  "line-cap",
  "line-join",
  "drawn",
  "pointer-events",
]);
const SHAPES = new Set([
  "circle",
  "rect",
  "ellipse",
  "line",
  "triangle",
  "polyline",
  "polygon",
  "curve",
  "arc",
  "ring",
  "text",
  "group",
  "instance",
]);
// The shapes whose position is the mean of their list of points (mtp-4nt).
const THROUGH_POINTS = new Set(["polyline", "polygon"]);
const CORNERS: Record<string, string[]> = { line: ["from", "to"], triangle: ["a", "b", "c"] };
// A curve's position is the mean of its ends and controls (the author, 2026-11-06).
const fromPoints = (kind: string) => CORNERS[kind] !== undefined || THROUGH_POINTS.has(kind) || kind === "curve";
// The shift of a shape is its shift-x and its shift-y, as its pos is its x and its y
// (docs/spec/data-model.md, the part "Objects").
const SHIFT = ["shift-x", "shift-y"];
const isPoint = (p: unknown): p is number[] => Array.isArray(p) && p.length === 2 && typeof p[0] === "number" && typeof p[1] === "number";
// The attributes a write of such a shape's x, y or pos writes.
const PLACED_BY: Record<string, string[]> = { ...CORNERS, polyline: ["points"], polygon: ["points"], curve: ["from", "to", "controls"] };
const LISTS_OF_POINTS = new Set(["points", "controls"]);
// The attributes of each kind that are points in their shape's frame, which a read converts. The from
// and the to of an arc and of a ring are angles.
const POINT_ATTRS: Record<string, string[]> = { ...CORNERS, curve: ["from", "to"] };
// The built-ins that decide something with none themselves; every other one gives none when an
// argument is none (type-system.md 5.c).
const NONE_AWARE = new Set(["or?", "none?", "some?", "somes", "=", "!=", "font"]);
// The types whose values are plain numbers.
const NUMBERS = new Set(["real", "int", "ratio"]);
// What the arithmetic built-ins give for two plain numbers, as builtins.ts does: a result is
// clamped to the number limit, and a NaN, which has no value to clamp, is none.
const limit = (x: number) => (Number.isNaN(x) ? null : x > LIMIT ? LIMIT : x < -LIMIT ? -LIMIT : x);
/** Each number of a written point, list or complex clamped to the number limit (Rule number-limit). */
function withinLimit(v: unknown): unknown {
  if (typeof v === "number") return Math.min(Math.max(v, -LIMIT), LIMIT);
  if (v instanceof Complex) return new Complex(withinLimit(v.re) as number, withinLimit(v.im) as number);
  if (Array.isArray(v)) return v.map(withinLimit);
  return v;
}
const FAST: Record<string, (a: number, b: number) => number | boolean | null> = {
  "+": (a, b) => limit(a + b),
  "-": (a, b) => limit(a - b),
  "*": (a, b) => limit(a * b),
  "/": (a, b) => (b === 0 ? null : limit(a / b)),
  "^": (a, b) => ((a === 0 && b < 0) || (a < 0 && !Number.isInteger(b)) ? null : limit(a ** b)),
  mod: (a, b) => (b === 0 ? null : a - b * Math.floor(a / b)),
  min: (a, b) => Math.min(a, b),
  max: (a, b) => Math.max(a, b),
  "<": (a, b) => a < b,
  "<=": (a, b) => a <= b,
  ">": (a, b) => a > b,
  ">=": (a, b) => a >= b,
  "=": (a, b) => a === b,
  "!=": (a, b) => a !== b,
};
const COMPARE: Record<string, (c: number) => boolean> = {
  "<": (c) => c < 0,
  "<=": (c) => c <= 0,
  ">": (c) => c > 0,
  ">=": (c) => c >= 0,
  "=": (c) => c === 0,
  "!=": (c) => c !== 0,
};
const LISTS = new Set(["first", "index", "has?", "joined", "flattened", "slice", "repeated"]);
const COLLECTIONS = new Set(["map", "where", "sort", "reverse", "reduce", "sum", "count", "any", "all", "min-by", "max-by", "distinct"]);

/** What an expression needs to run: the names around it, and the frame of its caller. */
interface Ctx {
  locals: Record<string, unknown>;
  frame: number | null;
}

type Compiled = (ctx: Ctx) => unknown;

const FREE = 0;
const BOUND = 1;
const START = 2;

/** A variable or an attribute: its value, as written or as last computed, and how it gets it. */
interface Slot {
  id: number;
  key: string;
  type: Type;
  state: typeof FREE | typeof BOUND | typeof START;
  value: unknown;
  fn: Compiled | null;
  // Whether a bound value is computed and not forgotten since.
  cached: boolean;
  // Its CSS (see css), computed once until what it reads is written.
  css: string | null;
  cssKnown: boolean;
}
type CompiledCss = (ctx: Ctx) => string | null;
/** A function value: its arguments, and the frame of the expression calling it. */
export type FnValue = (args: unknown[], frame: number | null) => unknown;

const TOP: Ctx = { locals: {}, frame: null };


function key(id: number, attr: string | null): string {
  return `${id}:${attr ?? ""}`;
}

// A target of the file that is one item of a list or of a point, [id, attr, i, ...], is held in
// the page as [id, attr] with each index written after attr, such as "from[0]" or "[1]" for a
// variable. So every part of the page that reads or writes [id, attr] also takes an item.
type FileTarget = [number, string | null, ...number[]];

function asPair(t: FileTarget): [number, string | null] {
  const [id, attr, ...indices] = t;
  return [id, withIndices(attr, indices)];
}

function withIndices(attr: string | null, indices: number[]): string | null {
  return indices.length === 0 ? attr : `${attr ?? ""}${indices.map((i) => `[${i}]`).join("")}`;
}

/** The attribute and the indices of an item, or null when attr names no item. */
export function itemOf(attr: string | null): [string | null, number[]] | null {
  const at = attr?.indexOf("[") ?? -1;
  if (at < 0) return null;
  const indices = attr!.slice(at + 1, -1).split("][").map(Number);
  return [attr!.slice(0, at) || null, indices];
}

// An index below 0 counts back from the end (docs/spec/builtins.md, slice).
function place(list: unknown[], i: number): number | null {
  const j = i < 0 ? i + list.length : i;
  return j >= 0 && j < list.length ? j : null;
}

/** The item of a value at the indices, or null when there is no such item. */
export function itemAt(v: unknown, indices: number[]): unknown {
  for (const i of indices) {
    const j = Array.isArray(v) ? place(v, i) : null;
    if (j === null) return null;
    v = (v as unknown[])[j];
  }
  return v;
}

/** A copy of a value with the item at the indices replaced, or undefined when there is no such
 * item. */
export function withItem(whole: unknown, indices: number[], v: unknown): unknown {
  if (indices.length === 0) return v;
  const j = Array.isArray(whole) ? place(whole, indices[0]!) : null;
  if (j === null) return undefined;
  const item = withItem((whole as unknown[])[j], indices.slice(1), v);
  if (item === undefined) return undefined;
  const out = [...(whole as unknown[])];
  out[j] = item;
  return out;
}

/** Writes each target of an object that is one item, in its steps, its guards and its own
 * targets, as [id, attr] (see FileTarget). */
function holdItemsAsPairs(o: Obj): void {
  const pair = (t: unknown) => (Array.isArray(t) && t.length > 2 ? asPair(t as FileTarget) : t);
  const own = o as unknown as Record<string, unknown>;
  for (const k of ["target", "low", "high"]) if (own[k]) own[k] = pair(own[k]);
  for (const c of o.conditions ?? []) c.target = pair(c.target) as [number, string | null];
  const steps = (step: unknown): void => {
    if (!Array.isArray(step)) return;
    if (step[0] === "move") step[1] = pair(step[1]);
    else for (const x of step.slice(1)) steps(x);
  };
  if (o.kind === "animation") steps((o as { steps?: unknown }).steps);
}

/** A condition of a type or of a check, with the values in it. */
type Condition = [string, ...unknown[]];

// The expression forms, whose second item is always the expression's type (mtpc.md).
const OPS = new Set([
  "lit", "list", "format", "read", "obj", "check", "wrap", "local", "call", "apply", "func",
  "builtinfunc", "part", "spread", "if", "and", "or", "anchor", "rand", "builtin",
]);

/** Puts each type written by its position in the file's type table back in its place (mtp-qje3). */
function expandTypes(doc: Doc): void {
  const table = doc["type-table"];
  if (!table) return;
  const at = (t: unknown) => (typeof t === "number" ? table[t] : t);
  const walk = (x: unknown): void => {
    if (Array.isArray(x)) {
      if (x.length >= 2 && typeof x[0] === "string" && OPS.has(x[0])) x[1] = at(x[1]);
      for (const v of x) walk(v);
    } else if (x && typeof x === "object") {
      const o = x as Record<string, unknown>;
      for (const key of ["type", "result", "base"]) if (key in o) o[key] = at(o[key]);
      // A type's constraints hold no expression, and ["wrap", lo, hi] is not one.
      for (const [key, v] of Object.entries(o)) if (key !== "constraints") walk(v);
    }
  };
  for (const part of [doc.types, doc.objects, doc.functions, doc.shared]) walk(part);
  delete doc["type-table"];
}

export class Runtime {
  readonly doc: Doc;
  readonly objects: Obj[];
  /** How many bound values have been computed, so a test can see what a write recomputes. */
  evaluations = 0;
  /** Counts the writes that changed something; see touchedAt. */
  clock = 0;
  /** The views with a quiet mode, those with an on-live, and those of them quiet now (mtp-16z).
   * Each starts quiet. The listeners tied to a view hear nothing in it while it is quiet. */
  readonly quietMode = new Set<number>();
  readonly quiet = new Set<number>();
  /** The canvases not ready yet (docs/canvas-lifecycle.md): the listeners tied to one hear
   * nothing in it, and the controls that belong to it take no input. */
  readonly unready = new Set<number>();
  // How many jumps are under way: writes that set a state, which a canvas shows at once.
  private jumps = 0;
  private touched: number[] = [];
  private parents: (number | null)[];
  // Each object's variables and attributes, by attribute (null for a variable's value). Reads
  // are most of the runtime's work, so they find their slot without building a key.
  private slots: Map<string | null, Slot>[];
  private byKey = new Map<string, Slot>();
  /** Decides each write of a free value that changes something, by its key: a write it rejects
   * is skipped (docs/concurrency-model.md). */
  gate: ((k: string) => boolean) | null = null;
  // The axis a write of a shape's x or y writes into its points, ends or controls, if any.
  private axis: "x" | "y" | null = null;
  // free@ values whose starts are not read yet: each is read once, when the model is built.
  private starts: Slot[] = [];
  // For each object, the exists slots of it and of the containers around it.
  private existsChain: Slot[][] = [];
  // For each object, the copy-exists slots of it and of the containers around it.
  private copyChain: Slot[][] = [];
  // Each frame transform worked out since the last write, by shape and frame.
  private frames = new Map<number, number[] | null>();
  // Each box worked out since the last write, by shape and frame.
  private boxes = new Map<number, number[] | null>();
  private css_ = new Map<string, CompiledCss | null>();
  private made = new WeakMap<Expr, Compiled>();
  private madeExact = new WeakMap<Expr, Compiled>();
  private pure: boolean[] | null = null;
  // What each function that follows only from its arguments gave, by its arguments.
  private memos: Map<string, unknown>[] = [];
  // The last value of each function of the file, with what it captured. = compares functions by
  // identity (docs/spec/evaluation.md, rule identity), so two reads of one function with the same
  // captured values give the same JavaScript function.
  private fnValues: ({ around: Record<string, unknown> | undefined; f: FnValue } | undefined)[] = [];
  // The rows and columns whose members are being measured, so are not moved to their places.
  private unplaced = new Set<number>();
  private dependents = new Map<string, Set<string>>();
  private functions: Compiled[] = [];
  private listeners: ((changed: Set<string>) => void)[] = [];
  // Each row's and column's places, as placesIn last worked them out.
  private places = new Map<number, Map<number, number[]>>();
  // While writes are made together, what they changed, told to the listeners once at the end.
  private pending: Set<string> | null = null;
  // The named types the file declares (type-system.md 5.a), by name.
  private named = new Map<string, Type>();

  constructor(doc: Doc) {
    this.doc = doc;
    expandTypes(doc);
    // Each shape gets back the values its kind shares, each a copy, as it was before the file
    // wrote them once (mtp-jru8).
    for (const o of doc.objects) {
      const table = o.attrs && doc.shared?.[o.kind === "instance" ? `instance:${o.of}` : o.kind];
      if (!table) continue;
      for (const [attr, p] of Object.entries(table)) if (!(attr in o.attrs!)) o.attrs![attr] = structuredClone(p);
    }
    this.objects = doc.objects;
    for (const o of doc.objects) holdItemsAsPairs(o);
    for (const d of doc.types as { name: string; kind: string; type?: Type }[]) {
      if (d.kind === "type") this.named.set(d.name, d.type!);
    }
    for (const o of doc.objects) if (o.kind === "on-live") this.quietMode.add(o.view!);
    for (const v of this.quietMode) this.quiet.add(v);
    this.parents = doc.objects.map(() => null);
    this.slots = doc.objects.map(() => new Map());
    doc.objects.forEach((o, i) => {
      for (const m of o.members ?? []) this.parents[m] = i;
      if (o.clip !== undefined) this.parents[o.clip] = i;
    });
    for (const f of doc.functions) for (const p of f.params) this.localTypes.set(p.name, p.type);
    this.functions = doc.functions.map((f) => this.compileFor(f.result ?? f.body[1], f.body));
    doc.objects.forEach((o, i) => {
      if (o.value) this.load(i, null, o.value);
      if (o["copy-exists"]) this.load(i, "copy-exists", o["copy-exists"]);
      for (const [attr, p] of Object.entries(o.attrs ?? {})) this.load(i, attr, p);
    });
    // While a shape does not exist every read of it, and of its members when it is a container,
    // is none, so each of their attributes follows its exists-when (mtp-b9g0).
    doc.objects.forEach((o, i) => {
      if (o.kind === "variable" && o["copy-exists"]) {
        const ck = key(i, "copy-exists");
        if (!this.dependents.has(ck)) this.dependents.set(ck, new Set());
        this.dependents.get(ck)!.add(key(i, null));
      }
      if (!o.attrs?.exists) return;
      const ek = key(i, "exists");
      if (!this.dependents.has(ek)) this.dependents.set(ek, new Set());
      const follow = (j: number) => {
        for (const attr of Object.keys(this.objects[j]!.attrs ?? {})) {
          if (j !== i || attr !== "exists") this.dependents.get(ek)!.add(key(j, attr));
        }
        for (const m of this.objects[j]!.members ?? []) follow(m);
      };
      follow(i);
    });
    const chainOf = (id: number, attrs: string[]) => {
      const chain: Slot[] = [];
      for (let i: number | null = id; i !== null; i = this.parent(i)) {
        for (const attr of attrs) {
          const s = this.slots[i]!.get(attr);
          if (s) chain.push(s);
        }
      }
      return chain;
    };
    this.existsChain = doc.objects.map((_, id) => chainOf(id, ["exists", "copy-exists"]));
    this.copyChain = doc.objects.map((_, id) => chainOf(id, ["copy-exists"]));
    // A start may read another, which is then read first.
    for (const s of this.starts) if (s.state === START) this.started(s);
    this.starts = [];
  }

  private started(s: Slot): unknown {
    const fn = s.fn!;
    s.fn = null;
    s.state = FREE;
    const v = fn(TOP);
    s.value = v;
    return v;
  }

  private resolve(t: Type): Type {
    while (typeof t === "object" && "named" in t && this.named.has(t.named)) t = this.named.get(t.named)!;
    // A seed is read as an int (Rule mtpc-values).
    return t === "rand-seed" ? "int" : t;
  }

  /** A type with its name, broadening and narrowing taken off: what its values are. */
  /** Whether a type holds none: a union with none, or a type that refines one. */
  mayBeNone(t: Type): boolean {
    t = this.resolve(t);
    while (typeof t === "object" && "refine" in t) t = this.resolve(t.refine);
    return typeof t === "object" && "union" in t && t.union.some((m) => this.resolve(m) === "none");
  }

  core(t: Type): Type {
    t = this.resolve(t);
    while (typeof t === "object" && ("union" in t || "refine" in t)) {
      t = this.resolve("union" in t ? t.union[0] : t.refine);
    }
    return t;
  }

  /** The constraints of a type, with those of each type it refines, as a control reads its
   * target's range from them. */
  constraintsOf(t: Type): Condition[] {
    return this.constraints(t);
  }

  private constraints(t: Type): Condition[] {
    t = this.resolve(t);
    while (typeof t === "object" && "union" in t) t = this.resolve(t.union[0]);
    if (typeof t !== "object" || !("refine" in t)) return [];
    // Each write reads the conditions of its target, so they are decoded once.
    let found = this.conditions.get(t);
    if (found === undefined) {
      found = [...this.constraints(t.refine), ...this.conditionsFor(t.refine, t.constraints)];
      this.conditions.set(t, found);
    }
    return found;
  }

  /** Conditions on values of a type, with the values in them as the runtime holds them: a ratio is
   * written [n, d] (docs/spec/compiled-format.md, rule mtpc-constraints). */
  private conditionsFor(t: Type, written: readonly Condition[]): Condition[] {
    return written.map((c): Condition => {
      const [op, x] = c;
      if (op === "one-of") return [op, (x as unknown[]).map((v) => this.decode(t, v))];
      if (op in COMPARE) return [op, Array.isArray(x) ? exact.readRatio(x) : exact.readInt(x)];
      return c;
    });
  }

  private readonly conditions = new Map<Type, Condition[]>();

  /** The type of each parameter and let name, by its name, as its value is held. */
  private readonly localTypes = new Map<string, Type>();

  private load(id: number, attr: string | null, p: Attribute): void {
    const k = key(id, attr);
    const s: Slot = { id, key: k, type: p.type, state: FREE, value: null, fn: null, cached: false, css: null, cssKnown: false };
    this.slots[id]!.set(attr, s);
    this.byKey.set(k, s);
    if (isStart(p)) {
      s.state = START;
      s.fn = this.compileFor(p.type, p.start);
      this.starts.push(s);
    } else if (isBound(p)) {
      s.state = BOUND;
      s.fn = this.compileFor(p.type, p.bound);
      for (const [d, a] of p.deps) {
        const dk = key(d, a);
        if (!this.dependents.has(dk)) this.dependents.set(dk, new Set());
        this.dependents.get(dk)!.add(k);
      }
    } else {
      s.value = this.decode(p.type, p.free);
    }
  }

  /** Called with the variables and attributes that may have changed after every write. */
  onChange(listener: (changed: Set<string>) => void): void {
    this.listeners.push(listener);
  }

  /** Whether a shape exists now: not while its exists-when, or a container's around it, does
   * not hold. */
  exists(id: number): boolean {
    for (const s of this.existsChain[id]!) if (!this.get(s)) return false;
    return true;
  }

  /** Whether an object takes writes now. An object in a copy of a foreach that does not exist
   * takes none, so the copy holds what it had when it comes back (docs/spec/core.md, rule
   * foreach-bounded-length). An exists-when alone does not stop writes. */
  writable(id: number): boolean {
    for (const s of this.copyChain[id]!) if (!this.get(s)) return false;
    return true;
  }

  /** Whether a shape may stop existing: it, or a container around it, has an exists-when. */
  mayVanish(id: number): boolean {
    return this.existsChain[id]!.length > 0;
  }

  /** A number brought into the range its attribute's type allows, for a value drawn but never
   * written, as a stand-in's (mtp-7i3j). */
  inRange(id: number, attr: string, value: unknown): unknown {
    const t = this.typeOf(id, attr);
    if (t === undefined || typeof value !== "number") return value;
    let v = value;
    for (const [op, limit] of this.constraints(t)) {
      if ((op === ">=" || op === ">") && v < (limit as number)) v = Number(limit);
      if ((op === "<=" || op === "<") && v > (limit as number)) v = Number(limit);
    }
    return v;
  }

  /** The clock at the last write that changed one of an object's variables or attributes, or
   * anything bound that they read: what was worked out from them after that still holds. */
  touchedAt(id: number): number {
    return this.touched[id] ?? 0;
  }

  /** The id of a named object. */
  id(name: string): number {
    const i = this.doc.names[name];
    if (i === undefined) throw new Error(`no object named ${name}`);
    return i;
  }

  /** A variable's or an attribute's value as stored, in its shape's own frame; pos is x and y. */
  value(id: number, attr: string | null = null): unknown {
    const item = itemOf(attr);
    if (item) return itemAt(this.value(id, item[0]), item[1]);
    const o = this.objects[id]!;
    if (attr !== "exists" && !this.exists(id)) return null;
    if (attr === null && o.kind !== "variable") return new Ref(id);
    const s = this.slots[id]!.get(attr);
    if (s) return this.get(s);
    if (attr === "shift" && this.has(id, "shift-x")) return SHIFT.map((part) => this.value(id, part));
    if (attr === "pos") {
      if (fromPoints(o.kind)) return this.mean(id, null);
      return [this.value(id, "x"), this.value(id, "y")];
    }
    if ((attr === "x" || attr === "y") && fromPoints(o.kind)) {
      return (this.mean(id, null) as number[])[attr === "x" ? 0 : 1];
    }
    throw new Error(`no variable or attribute ${key(id, attr)}`);
  }

  has(id: number, attr: string | null): boolean {
    return this.slots[id]!.has(itemOf(attr)?.[0] ?? attr);
  }

  private get(s: Slot): unknown {
    if (s.state === FREE) return s.value;
    if (s.state === START) return this.started(s);
    if (s.cached) return s.value;
    this.evaluations++;
    const v = s.fn!(TOP);
    s.value = v;
    s.cached = true;
    return v;
  }

  /** The container an object sits in: a group, an instance or the scene; null for globals. */
  parent(id: number): number | null {
    return this.parents[id] ?? null;
  }

  /**
   * The transform from a shape's frame to its container's: an instance's x and y (when
   * members), then its translate, then its transform (reference.md, "Coordinates"). The members
   * of a fixed-size group are in screen pixels: pixel is how many scene units one pixel is on
   * the canvas drawing them. Anything else that reads them, which no canvas sizes, sees them all
   * at the group's position, its box of no size (mtp-ggs).
   */
  local(id: number, members = false, pixel = 0): number[] {
    const o = this.objects[id]!;
    const steps: number[][] = [];
    if (members && o["fixed-size"]) steps.push([pixel, 0, 0, pixel, 0, 0]);
    if (o.kind === "instance" && members) {
      steps.push([1, 0, 0, 1, this.value(id, "x") as number, this.value(id, "y") as number]);
    }
    if (this.has(id, "translate")) {
      const [tx, ty] = this.value(id, "translate") as number[];
      steps.push([1, 0, 0, 1, tx!, ty!]);
    }
    if (this.has(id, "transform")) steps.push(this.value(id, "transform") as number[]);
    // A member of a row or a column is moved last to its place after the members before it.
    const row = this.parents[id];
    if (row !== null && row !== undefined && this.objects[row]!.layout && !this.unplaced.has(row)) {
      const [dx, dy] = this.placesIn(row).get(id) ?? [0, 0];
      steps.push([1, 0, 0, 1, dx!, dy!]);
    }
    return compose(...steps);
  }

  /**
   * Where a row's or a column's members are moved to (mtp-50n): the first that exists stays
   * where it is; each next one goes a gap after the box of the one before, along the row (or down
   * the column), lined up with the first by the edge align names. A member that does not exist
   * takes no space.
   */
  private placesIn(row: number): Map<number, number[]> {
    // Each box below reads the places of the rows inside it, so with layouts inside layouts the
    // work multiplies; places stay as they are until something is written.
    const known = this.places.get(row);
    if (known) return known;
    const o = this.objects[row]!;
    const layout = o.layout!;
    const gap = this.evaluate(layout.gap) as number;
    const align = this.evaluate(layout.align) as string;
    const out = new Map<number, number[]>();
    // The members' boxes as they would be with no place given yet.
    this.unplaced.add(row);
    try {
      let first: number[] | null = null;
      let last: number[] | null = null;
      for (const m of o.members ?? []) {
        const b = this.box(m, row);
        if (b === null) continue;
        if (first === null || last === null) {
          first = last = b;
          continue;
        }
        const across = (lo: number, hi: number) =>
          align === "middle"
            ? (first![lo]! + first![hi]!) / 2 - (b[lo]! + b[hi]!) / 2
            : align === "bottom" || align === "left"
              ? first![lo]! - b[lo]!
              : first![hi]! - b[hi]!;
        const dx: number = layout.axis === "row" ? last[2]! + gap - b[0]! : across(0, 2);
        const dy: number = layout.axis === "row" ? across(1, 3) : last[1]! - gap - b[3]!;
        out.set(m, [dx, dy]);
        last = [b[0]! + dx, b[1]! + dy, b[2]! + dx, b[3]! + dy];
      }
    } finally {
      this.unplaced.delete(row);
    }
    this.places.set(row, out);
    return out;
  }

  /** The transform from the frame a container's members live in to the scene's. pixel is as in
   * local. */
  toScene(container: number | null, pixel = 0): number[] {
    const steps: number[][] = [];
    for (let j = container; j !== null; j = this.parents[j]!) {
      if (this.objects[j]!.kind === "scene") break;
      steps.push(this.local(j, true, pixel));
    }
    return compose(...steps);
  }

  /** The type of a variable or an attribute. */
  typeOf(id: number, attr: string | null): Type | undefined {
    const item = itemOf(attr);
    if (!item) return this.slots[id]!.get(attr)?.type;
    let t = this.typeOf(id, item[0]);
    for (const _ of item[1]) {
      const c = t === undefined ? undefined : this.core(t);
      t = c === "point" ? "real" : typeof c === "object" && "list" in c ? c.list : undefined;
    }
    return t;
  }

  /**
   * Writes a free variable or attribute (a shape's pos writes its x and y; a group's attribute,
   * and an instance's fill, stroke and so on, each member's), brought into its type's constraints
   * first (type-system.md 5.b). Gives whether anything changed.
   */
  write(id: number, attr: string | null, value: unknown): boolean {
    const changed = new Set<string>();
    this.writeInto(id, attr, value, changed);
    if (changed.size === 0) return false;
    if (this.pending) for (const k of changed) this.pending.add(k);
    else this.tell(changed);
    return true;
  }

  /**
   * Runs work whose writes the listeners hear of once, at the end, as one change: a drag that
   * tries many values must not redraw the page for each.
   */
  together<T>(work: () => T): T {
    if (this.pending) return work();
    const changed = (this.pending = new Set<string>());
    try {
      return work();
    } finally {
      this.pending = null;
      if (changed.size > 0) this.tell(changed);
    }
  }

  /**
   * Runs work whose writes set a state, as a play or a stepper does before it plays its steps and
   * a drag along a play's bars does at each point, told to the listeners at its end as one
   * change. While the listeners are told of it, jumping is true, and a canvas shows and hides
   * shapes at once and ends every on-show and on-hide that plays (the author, 2026-11-14).
   */
  jump<T>(work: () => T): T {
    this.jumps++;
    if (this.jumps > 1 || this.pending) {
      try {
        return work();
      } finally {
        this.jumps--;
      }
    }
    // The listeners are told even of a jump that changes nothing, since it still ends what plays.
    const changed = (this.pending = new Set<string>());
    try {
      return work();
    } finally {
      this.pending = null;
      try {
        this.tell(changed);
      } finally {
        this.jumps--;
      }
    }
  }

  /** Whether the writes that the listeners are told of now set a state (see jump). */
  get jumping(): boolean {
    return this.jumps > 0;
  }

  // What the listeners write as they hear of a change, a control its own step say, is no writer's.
  private tell(changed: Set<string>): void {
    const gate = this.gate;
    this.gate = null;
    try {
      for (const l of this.listeners) l(changed);
    } finally {
      this.gate = gate;
    }
  }

  /**
   * The shapes' attributes and the variables a write of a target ("id:attr") reaches, as
   * "id:attr": a group's or an instance's attribute that is not its own is each member's, at any
   * depth, as writeInto writes it, and a position is its x and its y. A shape whose position is
   * worked out from its points, ends, controls or corners has its x and y written into those
   * (mtp-gzs9). Each end or corner is reached as its x and its y parts, "id:from.x", so a writer
   * of a line's x does not meet a writer of its y. The points and the controls are lists, and an
   * item of a list is not a container, so each of those is reached whole
   * (docs/spec/concurrency.md, rule target-containers).
   */
  reached(target: string): string[] {
    const at = target.indexOf(":");
    const id = Number(target.slice(0, at));
    const attr = target.slice(at + 1) || null;
    const o = this.objects[id]!;
    if (attr === "shift" && this.has(id, "shift-x")) return SHIFT.map((part) => `${id}:${part}`);
    if ((o.kind === "group" || o.kind === "instance") && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind === "group") return this.membersWith(o, attr).flatMap((m) => this.reached(`${m}:${attr}`));
    }
    const held = PLACED_BY[o.kind];
    if (held && attr !== null) {
      const parts = attr === "pos" ? ["x", "y"] : attr === "x" || attr === "y" ? [attr] : null;
      const split = (c: string, axes: string[]) => (LISTS_OF_POINTS.has(c) ? [`${id}:${c}`] : axes.map((p) => `${id}:${c}.${p}`));
      if (parts) return held.flatMap((c) => split(c, parts));
      if (held.includes(attr)) return split(attr, ["x", "y"]);
    }
    return attr === "pos" ? [`${id}:x`, `${id}:y`] : [target];
  }

  /** The members that a write to a spread reaches: those that have the attribute, or hold a shape
   * that has it, at any depth (docs/spec/scene.md, rule spreads). */
  private membersWith(o: Obj, attr: string): number[] {
    return (o.members ?? []).filter((m) => this.takes(m, attr));
  }

  private takes(id: number, attr: string): boolean {
    if (this.has(id, attr)) return true;
    if (attr === "shift") return this.has(id, "shift-x");
    const o = this.objects[id]!;
    if (o.kind === "group" || o.kind === "instance") {
      if (attr !== "pos" || o.kind === "group") return this.membersWith(o, attr).length > 0;
    }
    if (fromPoints(o.kind)) return attr === "x" || attr === "y" || attr === "pos";
    return attr === "pos" && this.has(id, "x") && this.has(id, "y");
  }

  /** The objects a read or a write of a target is each of: a group's or an instance's attribute
   * that is not its own is each member's, at any depth, as writeInto writes it. */
  holders(id: number, attr: string | null): number[] {
    const o = this.objects[id]!;
    if (attr === "shift" && this.has(id, "shift-x")) return [id];
    if ((o.kind === "group" || o.kind === "instance") && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind === "group") return this.membersWith(o, attr).flatMap((m) => this.holders(m, attr));
    }
    return [id];
  }

  /** A value as a write of it to a free variable or attribute would keep it, brought into its
   * type's constraints; as given when that is not a free one. */
  fitted(id: number, attr: string | null, value: unknown): unknown {
    const item = itemOf(attr);
    if (item) {
      // Worked out in the same way as writeInto keeps a write to an item.
      const now = this.value(id, item[0]);
      const t = this.typeOf(id, attr);
      const fit = t === undefined ? value : this.constrain(t, value, itemAt(now, item[1]));
      if (fit === undefined) return itemAt(now, item[1]);
      const whole = withItem(now, item[1], fit);
      return whole === undefined ? value : itemAt(this.fitted(id, item[0], whole), item[1]);
    }
    const s = this.slots[id]!.get(attr);
    if (!s || s.state !== FREE) return value;
    const v = this.constrain(s.type, value, s.value);
    return v === undefined ? s.value : v;
  }

  /** The value of a free variable or attribute, by key. */
  freeValue(k: string): unknown {
    return this.byKey.get(k)?.value;
  }

  /** The free values a write of a target writes, as their keys, worked out as writeInto does. */
  slotsOf(id: number, attr: string | null): string[] {
    const item = itemOf(attr);
    if (item) return this.slotsOf(id, item[0]);
    const o = this.objects[id]!;
    if (attr === "shift" && this.has(id, "shift-x")) return SHIFT.map((part) => key(id, part));
    if ((o.kind === "group" || o.kind === "instance") && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind === "group") return this.membersWith(o, attr).flatMap((m) => this.slotsOf(m, attr));
    }
    if (fromPoints(o.kind) && (attr === "x" || attr === "y") && !this.has(id, attr)) return this.slotsOf(id, "pos");
    if (attr === "pos" && !this.has(id, "pos")) {
      if (THROUGH_POINTS.has(o.kind)) return [key(id, "points")];
      if (o.kind === "curve") return ["from", "to", "controls"].map((c) => key(id, c));
      if (CORNERS[o.kind]) return CORNERS[o.kind]!.map((c) => key(id, c));
      return [key(id, "x"), key(id, "y")];
    }
    return [key(id, attr)];
  }

  private writeInto(id: number, attr: string | null, value: unknown, changed: Set<string>): void {
    if (!this.writable(id)) return;
    const o = this.objects[id]!;
    if (attr === "shift" && this.has(id, "shift-x")) {
      const [x, y] = value as number[];
      this.writeKey(key(id, "shift-x"), x, changed);
      this.writeKey(key(id, "shift-y"), y, changed);
      return;
    }
    // A group's or an instance's attribute that is not its own is each member's (mtp-4cw5).
    if ((o.kind === "group" || o.kind === "instance") && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind === "group") {
        for (const m of this.membersWith(o, attr)) this.writeInto(m, attr, value, changed);
        return;
      }
    }
    const item = itemOf(attr);
    if (item) {
      // A write to an item puts a new list or point into what holds it (docs/spec/well-formedness.md,
      // rule writable-targets). The x and the y of a point that a variable or an attribute holds
      // are two containers, so a write to one of them is decided on that one alone. An item of a
      // list is not a container, so a write to its x or its y is decided on the whole list
      // (docs/spec/concurrency.md, rule target-containers).
      const [held, indices] = item;
      const whole = this.value(id, held);
      // The conditions of the type of the item, such as those of list[(real (>= 0))], are
      // conditions of the type of the list too.
      const t = this.typeOf(id, attr);
      const fit = t === undefined ? value : this.constrain(t, value, itemAt(whole, indices));
      if (fit === undefined) return;
      const next = withItem(whole, indices, fit);
      if (next === undefined) return;
      const around = withIndices(held, indices.slice(0, -1));
      const last = indices[indices.length - 1]!;
      const was = this.axis;
      if (indices.length === 1 && this.core(this.typeOf(id, around) ?? "real") === "point") {
        this.axis = last === 0 || last === -2 ? "x" : "y";
      }
      try {
        return this.writeInto(id, held, next, changed);
      } finally {
        this.axis = was;
      }
    }
    // A shape whose position is worked out from its points, ends, corners or controls has no x or
    // y of its own: a write of one writes those (mtp-gzs9).
    if (fromPoints(o.kind) && (attr === "x" || attr === "y") && !this.has(id, attr)) {
      const [mx, my] = this.mean(id, null) as number[];
      // A write of its x writes each point's x only, and so for y.
      const was = this.axis;
      this.axis = attr;
      try {
        return this.writeInto(id, "pos", attr === "x" ? [value, my] : [mx, value], changed);
      } finally {
        this.axis = was;
      }
    }
    if (attr === "pos" && !this.has(id, "pos")) {
      const [x, y] = value as number[];
      if (THROUGH_POINTS.has(o.kind)) {
        // A polyline's position moves every point together.
        const [mx, my] = this.mean(id, null) as number[];
        const points = this.value(id, "points") as number[][];
        this.writeKey(key(id, "points"), points.map(([px, py]) => [px! + x! - mx!, py! + y! - my!]), changed);
        return;
      }
      if (o.kind === "curve") {
        // A curve's position moves its ends and its controls together.
        const [mx, my] = this.mean(id, null) as number[];
        const by = ([px, py]: number[]) => [px! + x! - mx!, py! + y! - my!];
        for (const c of ["from", "to"]) this.writeKey(key(id, c), by(this.value(id, c) as number[]), changed);
        this.writeKey(key(id, "controls"), (this.value(id, "controls") as number[][]).map(by), changed);
        return;
      }
      if (CORNERS[o.kind]) {
        // A line's or triangle's position moves every end or corner together.
        const [mx, my] = this.mean(id, null) as number[];
        for (const c of CORNERS[o.kind]!) {
          const [cx, cy] = this.value(id, c) as number[];
          this.writeKey(key(id, c), [cx! + x! - mx!, cy! + y! - my!], changed);
        }
        return;
      }
      this.writeKey(key(id, "x"), x, changed);
      this.writeKey(key(id, "y"), y, changed);
      return;
    }
    this.writeKey(key(id, attr), value, changed);
  }

  /**
   * What of a write of the slot k is accepted, or undefined when none is. A point is two free
   * values, its x and its y, and a part rejected keeps its old value. An item of a list is not a
   * container, so a list of points is one free value, and a writer of a polyline's x and a writer
   * of its y meet on its points (docs/spec/concurrency.md, rule target-containers).
   */
  private decide(k: string, v: unknown, old: unknown): unknown {
    const gate = this.gate!;
    const axes = this.axis === null ? [0, 1] : [this.axis === "x" ? 0 : 1];
    const point = (p: number[], was: unknown, at: string): number[] | undefined => {
      const out = [...p];
      let any = false;
      for (const a of axes) {
        if (gate(`${at}.${a === 0 ? "x" : "y"}`)) any = true;
        else if (isPoint(was)) out[a] = was[a]!;
        else return undefined;
      }
      return any ? out : undefined;
    };
    if (isPoint(v)) return point(v, old, k);
    return gate(k) ? v : undefined;
  }

  private writeKey(k: string, value: unknown, changed: Set<string>): void {
    const s = this.byKey.get(k);
    if (!s || s.state !== FREE) throw new Error(`${k} is not a free variable or attribute`);
    const old = s.value;
    let v = this.constrain(s.type, value, old);
    // A write to a const is not made. Every other is decided, free value by free value, and takes
    // ownership whether or not it changes anything (docs/spec/concurrency.md, rule write-decision).
    if (v === undefined) return;
    if (this.gate) {
      const kept = this.decide(k, v, old);
      if (kept === undefined) return;
      v = kept;
    }
    // A write that changes nothing is skipped, so nothing downstream is computed again.
    if (equal(v, old)) return;
    s.value = v;
    s.cssKnown = false;
    this.touched[s.id] = ++this.clock;
    changed.add(k);
    this.places.clear();
    this.frames.clear();
    this.boxes.clear();
    this.forget(k, changed);
  }

  private forget(k: string, changed: Set<string>): void {
    for (const d of this.dependents.get(k) ?? []) {
      const s = this.byKey.get(d)!;
      this.touched[s.id] = this.clock;
      if (!s.cached && changed.has(d)) continue;
      s.cached = false;
      s.cssKnown = false;
      changed.add(d);
      this.forget(d, changed);
    }
  }

  /**
   * A write brought into a type: a range clamps, an int rounds, and every number stays within
   * ±10^150. A value that breaks a strict bound, a choice or a length is not written, and old is
   * returned, so the write is still decided and takes the container from its old owner
   * (docs/spec/concurrency.md, rule write-decision). undefined means the target is const and
   * there is no write.
   */
  private constrain(t: Type, value: unknown, old: unknown): unknown {
    if (this.constraints(t).some(([op]) => op === "const")) return undefined;
    if (value === null) return value;
    const base = this.core(t);
    if (typeof base === "object" && "tagged" in base) return this.constrainTagged(base, value, old);
    // A real holds a real whatever the writer writes (docs/spec/evaluation.md, rule number-types).
    if (base === "complex") value = asComplex(value);
    else if (this.holdsReals(t)) value = asReals(value);
    let v: unknown = value;
    if (isBig(v)) {
      // An int or a ratio, such as a select or a jump writes, brought into its type exactly.
      let x = exact.add([v, 0]);
      if (base === "int") x = exact.round(x);
      for (const [op, limit, top] of this.constraints(t)) {
        if (op === "wrap") x = exact.wrap(x, limit as number, top as number);
        const c = op === "wrap" || op === "one-of" || op === "length" ? 0 : exact.compare(x, limit as number);
        if ((op === ">=" && c < 0) || (op === "<=" && c > 0)) x = toExact(limit) as Exact;
        if ((op === ">" && c <= 0) || (op === "<" && c >= 0)) return old;
      }
      v = x;
    } else if (typeof v === "number") {
      v = Math.min(Math.max(v, -LIMIT), LIMIT);
      // Rounded first, so an int that wraps never rounds up out of its interval.
      if (base === "int") v = roundHalfAway(v as number);
      for (const [op, limit, top] of this.constraints(t)) {
        if (op === "wrap") v = wrapInto(v as number, limit as number, top as number);
        if (!(op in COMPARE)) continue;
        const c = exact.compare(v as Exact, limit as Exact);
        if ((op === ">=" && c < 0) || (op === "<=" && c > 0)) v = limit;
        if ((op === ">" && c <= 0) || (op === "<" && c >= 0)) return old;
      }
      if (base === "int") v = isBig(v) ? exact.round(v) : roundHalfAway(v as number);
    } else {
      v = withinLimit(v);
    }
    if (Array.isArray(v) && typeof base === "object" && "list" in base) {
      // The conditions of the item type are brought in on each item. An item that cannot be
      // brought in stops the whole list from being written, so no old item is kept in its place.
      const items = v.map((x) => this.constrain(base.list, x, undefined));
      if (items.some((x) => x === undefined)) return old;
      v = items;
    }
    for (const [op, choices] of this.constraints(t)) {
      if (op === "one-of") {
        const choice = (choices as unknown[]).find((c) => equal(c, v));
        if (choice === undefined) return old;
        v = choice;
      }
      if (op === "length" && !holds(op, v, choices)) return old;
    }
    return v;
  }

  /**
   * A write into a tagged union. A value written with no kind, as a text field or the pointer
   * writes it, is a string where the union has a string, and a point where it has a point and the
   * value is two numbers.
   */
  private constrainTagged(t: { tagged: Type[] }, value: unknown, old: unknown): unknown {
    let kind: string | null = null;
    if (value instanceof Tagged) kind = value.kind;
    else if (typeof value === "string") kind = this.memberOfKind(t, "string") ? "string" : "color";
    else if (Array.isArray(value)) {
      const point = value.length === 2 && value.every((x) => typeof x === "number");
      kind = point && this.memberOfKind(t, "point") ? "point" : "list";
    }
    const m = kind === null ? undefined : this.memberOfKind(t, kind);
    if (m === undefined) return value;
    const before = old instanceof Tagged && old.kind === kind ? old.value : undefined;
    const v = this.constrain(m, untag(value), before);
    if (v === undefined) return undefined;
    return v === before && before !== untag(value) ? old : new Tagged(kind!, v);
  }

  /** A writer's clamp: the value its condition allows for this write. */
  clamp(c: Clamp, value: number): number {
    if (c["copy-exists"] && this.evaluate(c["copy-exists"]) !== true) return value;
    const lim = this.evaluate(c.limit) as number;
    if (c.op === ">=" || c.op === ">") return Math.max(value, lim);
    return Math.min(value, lim);
  }

  /**
   * A color variable or attribute as CSS, when it is computed from tokens: through each token's
   * CSS variable, so the page's CSS restyles it too (docs/mtpc.md, "Objects"). null when it reads
   * no token, or reads one only where this does not follow it (inside a function's body or a
   * let), and is then drawn with its value.
   */
  css(id: number, attr: string | null): string | null {
    const f = this.cssOf(id, attr);
    if (!f) return null;
    // It reads what the value reads, so it is forgotten with the value.
    const s = this.slots[id]!.get(attr);
    if (!s) return f(TOP);
    if (!s.cssKnown) {
      s.css = f(TOP);
      s.cssKnown = true;
    }
    return s.css;
  }

  private cssOf(id: number, attr: string | null): CompiledCss | null {
    const k = key(id, attr);
    if (this.css_.has(k)) return this.css_.get(k)!;
    const o = this.objects[id]!;
    let f: CompiledCss | null = null;
    if (attr === null && o.kind === "variable" && o.token) {
      f = () => {
        const v = this.value(id, null);
        return v === null ? null : `var(${cssVariable(o.name!)}, ${String(v)})`;
      };
    } else {
      const p = attr === null ? o.value : o.attrs?.[attr];
      if (p && isBound(p)) f = this.compileCss(p.bound as Expr);
    }
    this.css_.set(k, f);
    return f;
  }

  // A color expression as CSS, or null when no token reaches it through the parts followed.
  private compileCss(e: Expr): CompiledCss | null {
    const [op] = e;
    const parts = e.slice(2);
    // A part that reads no token is drawn with its value.
    const either = (part: Expr): CompiledCss => {
      const css = this.compileCss(part);
      if (css) return css;
      const f = this.compile(part);
      return (ctx) => {
        const v = f(ctx);
        return v === null ? null : String(v);
      };
    };
    switch (op) {
      case "read":
        return this.cssOf(parts[0] as number, parts[1] as string | null);
      case "part": {
        // A member read through a variable or parameter that holds a namespace stays its
        // token, as a read of it by its own name does (mtp-ateh).
        const [whole, attr] = parts as [Expr, unknown];
        if (typeof attr !== "string") return null;
        const [of, plain] = [this.compile(whole), this.compile(e)];
        return (ctx) => {
          const g = of(ctx);
          if (g instanceof Ref && this.objects[g.id]!.kind === "namespace") {
            const css = this.cssOf(this.member(g.id, attr), null);
            if (css) return css(ctx);
          }
          const v = plain(ctx);
          return v === null ? null : String(v);
        };
      }
      case "check":
        return this.compileCss(parts[0] as Expr);
      case "if": {
        const [c, a, b] = parts as Expr[];
        if (!this.compileCss(a!) && !this.compileCss(b!)) return null;
        const [test, fa, fb] = [this.compile(c!), either(a!), either(b!)];
        return (ctx) => (test(ctx) ? fa(ctx) : fb(ctx));
      }
      case "cond": {
        const clauses = parts[0] as [Expr, Expr][];
        const otherwise = parts[1] as Expr;
        if (!clauses.some(([, v]) => this.compileCss(v)) && !this.compileCss(otherwise)) return null;
        const tests = clauses.map(([c, v]) => [this.compile(c), either(v)] as const);
        const last = either(otherwise);
        return (ctx) => {
          for (const [c, v] of tests) if (c(ctx)) return v(ctx);
          return last(ctx);
        };
      }
      case "builtin": {
        const [name, ...args] = parts as [string, ...Expr[]];
        const toward: Record<string, Expr> = {
          lighten: ["lit", "color", "#ffffffff"],
          darken: ["lit", "color", "#000000ff"],
        };
        if (name === "light-dark") {
          const [a, b] = args as [Expr, Expr];
          if (!this.compileCss(a) && !this.compileCss(b)) return null;
          const [fa, fb] = [either(a), either(b)];
          return (ctx) => {
            const [ca, cb] = [fa(ctx), fb(ctx)];
            return ca === null || cb === null ? null : `light-dark(${ca}, ${cb})`;
          };
        }
        if (name !== "mix" && !(name in toward)) return null;
        const [a, b, t] = name === "mix" ? args : [args[0]!, toward[name]!, args[1]!];
        if (!this.compileCss(a!) && !this.compileCss(b!)) return null;
        const [fa, fb, ft] = [either(a!), either(b!), this.compile(t!)];
        return (ctx) => {
          const [ca, cb, w] = [fa(ctx), fb(ctx), ft(ctx) as number];
          if (ca === null || cb === null || w === null) return null;
          return `color-mix(in srgb, ${ca} ${percent(1 - w)}, ${cb} ${percent(w)})`;
        };
      }
      default:
        return null;
    }
  }

  /** The value of a condition, a limit or a when, which belong to no attribute. */
  evaluate(p: Attribute, locals: Record<string, unknown> = {}): unknown {
    const ctx = { ...TOP, locals };
    if (isStart(p)) return this.compiled(p.type, p.start)(ctx);
    if (!isBound(p)) return this.decode(p.type, p.free);
    this.evaluations++;
    return this.compiled(p.type, p.bound)(ctx);
  }

  // Conditions, actives and canvas items are evaluated again and again, so each is made once.
  private compiled(t: Type, e: Expr): Compiled {
    const made = this.isExact(t) ? this.madeExact : this.made;
    let f = made.get(e);
    if (!f) {
      f = this.compileFor(t, e);
      made.set(e, f);
    }
    return f;
  }

  // Values ------------------------------------------------------------------------------

  /** A value as the .mtpc writes it, read by its type (mtpc.md, "Values"). */
  decode(t: Type, v: unknown): unknown {
    if (v === null || v === undefined) return null;
    const c = this.core(t);
    if (c === "int") return exact.readInt(v);
    if (c === "ratio") return exact.readRatio(v);
    if (c === "complex") {
      const [re, im] = v as [number, number];
      return new Complex(re, im);
    }
    if (typeof c === "object" && "list" in c) return (v as unknown[]).map((x) => this.decode(c.list, x));
    if (typeof c === "object" && "tagged" in c) {
      const { tag, value } = v as { tag: number; value: unknown };
      const m = c.tagged[tag]!;
      const kind = this.kindOf(m);
      const inner = this.decode(m, value);
      return kind === null || inner === null ? inner : new Tagged(kind, inner);
    }
    if (typeof v === "object" && !Array.isArray(v)) {
      const o = v as Record<string, unknown>;
      if ("ref" in o) return new Ref(o.ref as number);
      if ("func" in o) return this.functionValue(o.func as number, {});
      if ("builtin" in o) return builtinValue(o.builtin as string);
    }
    return v;
  }

  // Expressions -------------------------------------------------------------------------

  /** Whether the values of a type are ints or ratios, which are held exactly (docs/spec/evaluation.md,
   * rule number-types). */
  isExact(t: Type): boolean {
    const c = this.core(t);
    return c === "int" || c === "ratio";
  }

  /** Whether the values of a type are lists, at any depth, of ints or ratios. */
  private isExactList(t: Type): boolean {
    const c = this.core(t);
    return typeof c === "object" && "list" in c && (this.isExact(c.list) || this.isExactList(c.list));
  }

  /**
   * An expression as one function, made once, when the file loads. An int or a ratio is given as
   * the nearest real, as code that reads numbers needs it. compileExact gives it exactly.
   */
  compile(e: Expr): Compiled {
    if (!this.isExact(e[1])) return this.compileRaw(e);
    const f = this.compileExact(e);
    return (ctx) => {
      const v = f(ctx);
      return typeof v === "number" || v === null ? v : toReal(v);
    };
  }

  /** An expression whose value goes where a type t is expected: exact when t holds ints or ratios,
   * and with each int and ratio as a real when t holds reals (docs/spec/evaluation.md, rule
   * number-types). */
  private compileFor(t: Type, e: Expr): Compiled {
    const f = this.compileForKind(t, e);
    const fit = this.fitter(t, e[1]);
    return fit ? (ctx) => fit(f(ctx)) : f;
  }

  private compileForKind(t: Type, e: Expr): Compiled {
    if (this.isExact(t) && this.isExact(e[1])) return this.compileExact(e);
    const f = this.compile(e);
    if (this.core(t) === "complex" && this.core(e[1]) !== "complex") return (ctx) => asComplex(f(ctx));
    return this.holdsReals(t) && this.isExactList(e[1]) ? (ctx) => asReals(f(ctx)) : f;
  }

  /** The kind that a Tagged value of type t has: "string", "color", "point" or "list", and null for
   * a type whose values the runtime tells apart by themselves. */
  kindOf(t: Type): string | null {
    const c = this.core(t);
    if (c === "string" || c === "color" || c === "point") return c;
    return typeof c === "object" && "list" in c ? "list" : null;
  }

  /** Whether a value of type t is a Tagged value, or a list that holds some at any depth. */
  private holdsTags(t: Type): boolean {
    const c = this.core(t);
    if (typeof c !== "object") return false;
    return "tagged" in c || ("list" in c && this.holdsTags(c.list));
  }

  /** The first member of a tagged union whose values have the given kind. */
  private memberOfKind(c: { tagged: Type[] }, kind: string): Type | undefined {
    return c.tagged.find((m) => this.kindOf(m) === kind);
  }

  /**
   * A function that brings a value of the type from into the way that the type t holds it: with
   * its kind where t is a tagged union and from is not, and without it where from is a tagged union
   * and t is not, such as a read of x in the branch of (if (is x color) …) (docs/spec/types.md, rule
   * membership). null when the two types hold their values the same way.
   */
  private fitter(t: Type, from: Type): ((v: unknown) => unknown) | null {
    if (!this.holdsTags(t) && !this.holdsTags(from)) return null;
    const ct = this.core(t);
    const cf = this.core(from);
    const isTagged = (c: Type): c is { tagged: Type[] } => typeof c === "object" && "tagged" in c;
    if (isTagged(ct) && isTagged(cf)) return null;
    if (isTagged(ct)) {
      const kind = this.kindOf(cf);
      if (kind === null) return null;
      const inner = this.fitter(this.memberOfKind(ct, kind) ?? from, from);
      return (v) => (v === null || v instanceof Tagged ? v : new Tagged(kind, inner ? inner(v) : v));
    }
    if (isTagged(cf)) {
      const inner = new Map<string, ((v: unknown) => unknown) | null>();
      for (const m of cf.tagged) {
        const kind = this.kindOf(m);
        if (kind !== null && !inner.has(kind)) inner.set(kind, this.fitter(t, m));
      }
      return (v) => {
        if (!(v instanceof Tagged)) return v;
        const f = inner.get(v.kind);
        return f ? f(v.value) : v.value;
      };
    }
    if (typeof ct === "object" && "list" in ct && typeof cf === "object" && "list" in cf) {
      const item = this.fitter(ct.list, cf.list);
      return item && ((v) => (Array.isArray(v) ? v.map(item) : v));
    }
    return null;
  }

  /** The type of a variable or an attribute as the .mtpc declares it, also before it is loaded. */
  private declaredType(id: number, attr: string | null): Type | undefined {
    const item = itemOf(attr);
    if (item) {
      let t = this.declaredType(id, item[0]);
      for (const _ of item[1]) {
        const c = t === undefined ? undefined : this.core(t);
        t = c === "point" ? "real" : typeof c === "object" && "list" in c ? c.list : undefined;
      }
      return t;
    }
    const o = this.doc.objects[id];
    return (attr === null ? o?.value : o?.attrs?.[attr])?.type;
  }

  /** Whether the values of a type are reals, or lists of them at any depth. */
  private holdsReals(t: Type): boolean {
    const c = this.core(t);
    return c === "real" || (typeof c === "object" && "list" in c && this.holdsReals(c.list));
  }

  /** The item type of a list type, and any other type itself. */
  private itemType(t: Type): Type {
    const c = this.core(t);
    return typeof c === "object" && "list" in c ? c.list : t;
  }

  /** An expression with an int or a ratio kept exact, as a variable or the body of a function
   * keeps it. */
  private compileKept(e: Expr): Compiled {
    return this.isExact(e[1]) ? this.compileExact(e) : this.compile(e);
  }

  /**
   * An expression of type int or ratio that gives its value exactly: an int beyond 2^53 as a
   * bigint and a ratio as a Ratio, as the compiler folds it (docs/spec/evaluation.md, rule
   * same-value-at-both-times).
   */
  compileExact(e: Expr): Compiled {
    const [op, t] = e;
    const parts = e.slice(2);
    switch (op) {
      case "lit": {
        const v = this.decode(t, parts[0]);
        return () => v;
      }
      case "if": {
        const c = this.compile(parts[0] as Expr);
        const [a, b] = (parts.slice(1) as Expr[]).map((p) => this.compileExact(p)) as [Compiled, Compiled];
        return (ctx) => (c(ctx) ? a(ctx) : b(ctx));
      }
      case "cond": {
        const clauses = (parts[0] as [Expr, Expr][]).map(([c, v]) => [this.compile(c), this.compileExact(v)] as const);
        const otherwise = this.compileExact(parts[1] as Expr);
        return (ctx) => {
          for (const [c, v] of clauses) if (c(ctx)) return v(ctx);
          return otherwise(ctx);
        };
      }
      case "let":
        return this.compileLet(parts, this.compileExact(parts[1] as Expr));
      case "check": {
        const inner = this.compileExact(parts[0] as Expr);
        const cs = this.conditionsFor(e[1], parts[1] as Condition[]);
        return (ctx) => {
          const v = inner(ctx) as Exact | null;
          // A comparison of an int or a ratio is made exactly, and one-of compares by equal.
          const meets = ([o, lim]: Condition) =>
            o === "one-of" ? holds(o, v, lim) : holds(o, exact.compare(v!, lim as Exact), 0);
          return v === null || cs.every(meets) ? v : null;
        };
      }
      case "wrap": {
        const inner = this.compileExact(parts[0] as Expr);
        const [lo, hi] = [parts[1] as number, parts[2] as number];
        return (ctx) => {
          const v = inner(ctx) as Exact | null;
          return v === null ? null : exact.wrap(v, lo, hi);
        };
      }
      case "builtin": {
        const f = this.compileExactBuiltin(parts);
        if (f) return f;
      }
    }
    const raw = this.compileRaw(e);
    return (ctx) => toExact(raw(ctx));
  }

  /** A call of an arithmetic built-in on ints and ratios, worked out exactly, and null for any other
   * call. */
  private compileExactBuiltin(parts: unknown[]): Compiled | null {
    const name = parts[0] as string;
    const exprs = parts.slice(1) as Expr[];
    if (exprs.length === 0) return null;
    const scalars = exprs.every((x) => this.isExact(x[1]));
    if (name === "sum" || ((name === "min" || name === "max") && !scalars)) {
      if (!exprs.every((x) => this.isExact(x[1]) || this.isExactList(x[1]))) return null;
      const args = exprs.map((x) => this.compileKept(x));
      return (ctx) => {
        const vs = args.map((f) => f(ctx));
        if (vs.includes(null)) return null;
        const items = vs.flatMap((v) => (Array.isArray(v) ? v : [v])).map(toExact) as Exact[];
        if (name === "sum") return items.length === 0 ? 0 : exact.add(items);
        return extremeOf(name, items);
      };
    }
    const ops: Record<string, (xs: Exact[]) => Exact | null> = {
      "+": (xs) => (xs.length === 1 ? xs[0]! : exact.add(xs)),
      "-": exact.subtract,
      "*": (xs) => (xs.length === 1 ? xs[0]! : exact.multiply(xs)),
      "/": ([a, b]) => exact.divide(a!, b!),
      mod: ([a, b]) => exact.mod(a!, b!),
      "^": ([a, b]) => exact.power(a!, b as number | bigint),
      abs: ([a]) => exact.abs(a!),
      sign: ([a]) => exact.sign(a!),
      floor: ([a]) => exact.floor(a!),
      ceil: ([a]) => exact.ceil(a!),
      unwrap: ([a]) => a!,
      min: (xs) => extremeOf("min", xs),
      max: (xs) => extremeOf("max", xs),
    };
    if (exprs.length === 1) ops["round"] = ([a]) => exact.round(a!);
    const op = ops[name];
    if (!op || !scalars) return null;
    const args = exprs.map((x) => this.compileExact(x));
    return (ctx) => {
      const vs = args.map((f) => f(ctx)) as (Exact | null)[];
      if (vs.includes(null)) return null;
      try {
        return op(vs as Exact[]);
      } catch (err) {
        if (err instanceof exact.NotDefined) return null;
        throw err;
      }
    };
  }

  /** A let: each binding worked out in order, then the body. */
  private compileLet(parts: unknown[], body: Compiled): Compiled {
    const bindings = (parts[0] as [string, Expr][]).map(([n, x]) => [n, this.compileKept(x)] as const);
    return (ctx) => {
      const inner = { locals: { ...ctx.locals }, frame: ctx.frame };
      for (const [n, f] of bindings) inner.locals[n] = f(inner);
      return body(inner);
    };
  }

  private compileRaw(e: Expr): Compiled {
    const [op, t] = e;
    const parts = e.slice(2);
    switch (op) {
      case "lit": {
        const v = this.decode(t, parts[0]);
        return () => v;
      }
      case "list": {
        // Each item is held by the item type, so an int in a list of reals is a real.
        const point = this.core(t) === "point";
        const items = (parts as Expr[]).map((p) => (point ? this.compile(p) : this.compileFor(this.itemType(t), p)));
        // A point with a coordinate that is none is none (type-system.md, "Where it comes from").
        if (point) {
          return (ctx) => {
            const xy = items.map((f) => f(ctx));
            return xy.includes(null) ? null : xy;
          };
        }
        return (ctx) => items.map((f) => f(ctx));
      }
      case "format":
        return this.compileFormat(parts);
      case "read": {
        const [id, attr, frame] = parts as [number, string | null, number | null | "caller"];
        const held = this.declaredType(id, attr);
        const fit = held === undefined ? null : this.fitter(t, held);
        if (fit) return (ctx) => fit(this.read(id, attr, frame === "caller" ? ctx.frame : frame));
        return (ctx) => this.read(id, attr, frame === "caller" ? ctx.frame : frame);
      }
      case "obj": {
        const ref = new Ref(parts[0] as number);
        return () => ref;
      }
      case "is": {
        // (is X T) worked out while drawing: whether the value is of one of the kinds listed
        // (docs/spec/types.md, rule membership).
        // An int or a ratio stays exact, since conditions on it are compared exactly.
        const inner = this.compileKept(parts[0] as Expr);
        const tests = parts[1] as unknown[];
        return (ctx) => {
          const v = inner(ctx);
          return tests.some((test) => this.isOf(v, test));
        };
      }
      case "wrap": {
        const inner = this.compile(parts[0] as Expr);
        const [lo, hi] = [parts[1] as number, parts[2] as number];
        return (ctx) => {
          const v = inner(ctx);
          return v === null ? null : wrapInto(v as number, lo, hi);
        };
      }
      case "check": {
        const inner = this.compile(parts[0] as Expr);
        const cs = this.conditionsFor(e[1], parts[1] as Condition[]);
        return (ctx) => {
          const v = inner(ctx);
          return v === null || cs.every(([o, lim]) => holds(o, v, lim)) ? v : null;
        };
      }
      case "local": {
        const name = parts[0] as string;
        const held = this.localTypes.get(name);
        const fit = held === undefined ? null : this.fitter(t, held);
        if (fit) return (ctx) => fit(ctx.locals[name]);
        return (ctx) => ctx.locals[name];
      }
      case "call": {
        const fid = parts[0] as number;
        const params = this.doc.functions[fid]!.params;
        const args = (parts.slice(1) as Expr[]).map((p, i) => this.compileFor(params[i]?.type ?? "real", p));
        return (ctx) => this.call(fid, params, args.map((f) => f(ctx)), ctx.frame);
      }
      case "apply": {
        const f = this.compile(parts[0] as Expr);
        const fn = this.core((parts[0] as Expr)[1]);
        const params = typeof fn === "object" && "func" in fn ? fn.func : [];
        const args = (parts.slice(1) as Expr[]).map((p, i) => this.compileFor(params[i] ?? p[1], p));
        return (ctx) => (f(ctx) as FnValue)(args.map((a) => a(ctx)), ctx.frame);
      }
      case "func": {
        const fid = parts[0] as number;
        const captured = parts[1] as string[];
        return (ctx) => {
          if (captured.length === 0) return this.functionValue(fid);
          const around: Record<string, unknown> = {};
          for (const name of captured) around[name] = ctx.locals[name];
          return this.functionValue(fid, around);
        };
      }
      case "builtinfunc": {
        const f = builtinValue(parts[0] as string);
        return () => f;
      }
      case "part":
        return this.compilePart(parts);
      case "spread": {
        const whole = this.compile(parts[0] as Expr);
        const attr = parts[1] as string;
        return (ctx) => {
          const g = whole(ctx) as Ref;
          return (this.objects[g.id]!.members ?? []).map((m) => this.attrOf(m, attr, ctx.frame));
        };
      }
      case "if": {
        const c = this.compile(parts[0] as Expr);
        const [a, b] = (parts.slice(1) as Expr[]).map((p) => this.compileFor(t, p)) as [Compiled, Compiled];
        return (ctx) => (c(ctx) ? a(ctx) : b(ctx));
      }
      case "cond": {
        const clauses = (parts[0] as [Expr, Expr][]).map(([c, v]) => [this.compile(c), this.compileFor(t, v)]);
        const otherwise = this.compileFor(t, parts[1] as Expr);
        return (ctx) => {
          for (const [c, v] of clauses) if (c!(ctx)) return v!(ctx);
          return otherwise(ctx);
        };
      }
      case "and":
      case "or": {
        const items = (parts as Expr[]).map((p) => this.compile(p));
        const stop = op === "or";
        return (ctx) => {
          for (const f of items) if (Boolean(f(ctx)) === stop) return stop;
          return !stop;
        };
      }
      case "let":
        for (const [n, x] of parts[0] as [string, Expr][]) this.localTypes.set(n, x[1]);
        return this.compileLet(parts, this.compileFor(t, parts[1] as Expr));
      case "rand":
      case "rand-int":
      case "pick":
      case "shuffle": {
        // The place it is written, the seed it follows, then its arguments (mtp-bjn0).
        const site = parts[0] as number;
        const seed = this.compile(parts[1] as Expr);
        const args = (parts.slice(2) as Expr[]).map((p) => this.compile(p));
        return (ctx) => {
          const s = seed(ctx) as number;
          const vs = args.map((f) => f(ctx));
          if (op === "shuffle") return shuffle(vs[0] as unknown[], s, site);
          const u = unit(s, site);
          if (op === "pick") {
            const xs = vs[0] as unknown[];
            return xs.length ? xs[Math.floor(u * xs.length)] : null;
          }
          const [lo, hi] = vs.length ? (vs as number[]) : [0, 1];
          // Rule operations-that-give-none.
          if (lo! > hi!) return null;
          if (op === "rand-int") return lo! + Math.floor(u * (hi! - lo! + 1));
          return lo! + u * (hi! - lo!);
        };
      }
      case "anchor": {
        const [side, target, gap, frame] = parts as [string, Expr, Expr, number | null | "caller"];
        const shape = this.compile(target);
        const by = this.compile(gap);
        return (ctx) => {
          const ref = shape(ctx) as Ref | null;
          const box = ref === null ? null : this.box(ref.id, frame === "caller" ? ctx.frame : frame);
          return box === null ? null : anchorOf(side, box, by(ctx) as number);
        };
      }
      case "builtin":
        return this.compileBuiltin(t, parts);
      default:
        throw new Error(`unknown expression ${op}`);
    }
  }

  private compileFormat(parts: unknown[]): Compiled {
    const pieces = parts.map((p) => {
      if (typeof p === "string") return () => p;
      const [e, spec] = p as [Expr, string];
      const f = this.compileKept(e);
      const t = this.core(e[1]);
      const core = (x: Type) => this.core(x);
      return (ctx: Ctx) => {
        const v = f(ctx);
        if (v === null) return null;
        return spec ? show(v, t, spec) : literal(v, t, core);
      };
    });
    return (ctx) => {
      let out = "";
      for (const piece of pieces) {
        const s = piece(ctx);
        // A string with a part that is none is none.
        if (s === null) return null;
        out += s;
      }
      return out;
    };
  }

  private compilePart(parts: unknown[]): Compiled {
    const held = this.compile(parts[0] as Expr);
    // A part of a point or a list of a tagged union is a part of the point or the list.
    const whole = this.holdsTags((parts[0] as Expr)[1])
      ? (ctx: Ctx) => {
          const w = held(ctx);
          return w instanceof Tagged ? w.value : w;
        }
      : held;
    const k = parts[1];
    if (typeof k === "string") return (ctx) => this.partOf(whole(ctx), k, ctx.frame);
    const index = this.compile(k as Expr);
    return (ctx) => {
      const w = whole(ctx);
      const i = index(ctx);
      if (w === null) return null;
      if (w instanceof Ref) {
        const members = this.objects[w.id]!.members ?? [];
        if (typeof i === "string") {
          const m = members.find((x) => this.objects[x]!.name === i);
          return m === undefined ? null : new Ref(m);
        }
        const m = members.at(i as number);
        return m === undefined ? null : new Ref(m);
      }
      const items = w as unknown[];
      const n = i as number;
      return n >= -items.length && n < items.length ? items.at(n) : null;
    };
  }

  /** Whether a value of the kind of a type meets its conditions, and each item of a list those of
   * the item type. */
  private meetsConditions(t: Type, v: unknown): boolean {
    if (v instanceof Tagged) v = v.value;
    if (v === null) return this.mayBeNone(t);
    if (this.holdsReals(t)) v = asReals(v);
    const c = this.core(t);
    return (
      this.constraints(t).every(([op, x]) => {
        if (op in COMPARE) return COMPARE[op]!(exact.compare(v as Exact, x as Exact));
        return op === "wrap" || op === "const" || holds(op, v, x);
      }) &&
      (typeof c !== "object" || !("list" in c) || (v as unknown[]).every((x) => this.meetsConditions(c.list, x)))
    );
  }

  private isOf(v: unknown, test: unknown): boolean {
    const color = (x: unknown) => typeof x === "string" && (/^#[0-9a-f]{8}$/.test(x) || x.startsWith("light-dark("));
    if (typeof test === "object" && test !== null) {
      if ("test" in test) return this.isOf(v, test.test) && this.meetsConditions((test as unknown as { type: Type }).type, v);
      if ("list" in test) {
        // A list whose every item passes one of the tests.
        if (!this.isOf(v, "list")) return false;
        const tests = test.list as unknown[];
        return ((v instanceof Tagged ? v.value : v) as unknown[]).every((x) => tests.some((k) => this.isOf(x, k)));
      }
      if (!(v instanceof Ref)) return false;
      const o = this.objects[v.id]!;
      if ("kind" in test) return o.kind === (test as { kind: string }).kind;
      return o.kind === "instance" && o.of === (test as { of: string }).of;
    }
    // A string, a color, a point or a list in a tagged union is held as a Tagged value, with its kind.
    const kind = v instanceof Tagged ? v.kind : null;
    if (v instanceof Tagged) v = v.value;
    switch (test) {
      case "none":
        return v === null;
      case "bool":
        return typeof v === "boolean";
      case "number":
        return typeof v === "number" || isBig(v);
      case "int":
        return Number.isInteger(v) || typeof v === "bigint";
      case "string":
        return kind === null ? typeof v === "string" : kind === "string";
      case "color":
        return kind === null ? color(v) : kind === "color";
      case "point":
        return (kind === null || kind === "point") && Array.isArray(v) && v.length === 2 && v.every((x) => typeof x === "number");
      case "list":
        return kind === null ? Array.isArray(v) : kind === "list";
      case "function":
        return typeof v === "function";
      default:
        return v instanceof Ref;
    }
  }

  private compileBuiltin(t: Type, parts: unknown[]): Compiled {
    const name = parts[0] as string;
    if (name in COMPARE && parts.length === 3 && (parts.slice(1) as Expr[]).every((x) => this.isExact(x[1]))) {
      // Two ints or ratios are compared exactly (docs/spec/evaluation.md, rule equality-by-content).
      const [fa, fb] = (parts.slice(1) as Expr[]).map((x) => this.compileExact(x)) as [Compiled, Compiled];
      const holds = COMPARE[name]!;
      return (ctx) => {
        const [a, b] = [fa(ctx), fb(ctx)] as [Exact | null, Exact | null];
        if (a === null || b === null) return name === "=" ? a === b : name === "!=" ? a !== b : null;
        return holds(exact.compare(a, b));
      };
    }
    const args = this.compileArgs(name, t, parts.slice(1) as Expr[]);
    if (COLLECTIONS.has(name) || name === "somes" || LISTS.has(name)) {
      const f = LISTS.has(name) ? this.compileList(name, args) : this.compileCollection(name, args);
      // A list of reals joined with one of ints, say, has items of both, each held as a real.
      const mixed = this.holdsReals(t) && (parts.slice(1) as Expr[]).some((p) => this.isExactList(p[1]));
      return mixed ? (ctx) => asReals(f(ctx)) : f;
    }
    if (name === "or?") {
      const [x, d] = (parts.slice(1) as Expr[]).map((p) => this.compileFor(t, p)) as [Compiled, Compiled];
      return (ctx) => {
        const v = x(ctx);
        return v === null ? d(ctx) : v;
      };
    }
    if (name === "none?" || name === "some?") {
      const [x] = args as [Compiled];
      return (ctx) => (x(ctx) === null) === (name === "none?");
    }
    const impl = BUILTINS[name];
    if (!impl) throw new Error(`unknown built-in ${name}`);
    const aware = NONE_AWARE.has(name);
    const isInt = this.core(t) === "int";
    const fast = FAST[name];
    const exprs = parts.slice(1) as Expr[];
    const plain = exprs.every((x) => NUMBERS.has(this.core(x[1]) as string));
    if (plain && exprs.length > 2 && (name === "+" || name === "-" || name === "*")) {
      // More than two plain numbers: the exact result, rounded once and clamped once, as the
      // compiler folds it (docs/spec/evaluation.md, rule correctly-rounded-reals).
      return (ctx) => {
        const vs = args.map((f) => f(ctx) as number | null);
        if (vs.includes(null)) return null;
        let v: number;
        if (vs.every((x) => Number.isFinite(x))) v = exactly(name, vs as number[]);
        else {
          v = vs[0]!;
          for (let i = 1; i < vs.length; i++) {
            const x = vs[i]!;
            v = name === "+" ? v + x : name === "-" ? v - x : v * x;
          }
          if (name === "*" && !Number.isFinite(v)) v = scaledProduct(vs) as number;
        }
        const w = limit(v);
        return isInt && w !== null ? Math.round(w) : w;
      };
    }
    if (fast && exprs.length === 2 && plain) {
      // Two plain numbers: the operator itself, with what the built-in would check.
      const [fa, fb] = args as [Compiled, Compiled];
      return (ctx) => {
        const a = fa(ctx) as number | null;
        const b = fb(ctx) as number | null;
        if (!aware && (a === null || b === null)) return null;
        const v = fast(a!, b!);
        return isInt && typeof v === "number" ? Math.round(v) : v;
      };
    }
    if (args.length === 1 && !aware) {
      // One argument, as most built-ins take, with no list made for it.
      const [fa] = args as [Compiled];
      return (ctx) => {
        const a = fa(ctx);
        if (a === null) return null;
        try {
          const v = impl(a);
          return isInt && typeof v === "number" ? Math.round(v) : v;
        } catch (err) {
          if (err instanceof Undefined) return null;
          throw err;
        }
      };
    }
    return (ctx) => {
      const vs = args.map((f) => f(ctx));
      if (!aware && vs.some((v) => v === null)) return null;
      try {
        const v = impl(...vs);
        return isInt && typeof v === "number" ? Math.round(v) : v;
      } catch (err) {
        if (err instanceof Undefined) return null;
        throw err;
      }
    };
  }

  /**
   * The arguments of a built-in, where one of them or the result holds Tagged values. = and !=
   * compare a value of a tagged union with the kind of each side, so a string is never equal to a
   * color. A list function keeps the kinds of the items that it gives back. Every other built-in
   * takes its arguments without their kinds.
   */
  private compileArgs(name: string, t: Type, exprs: Expr[]): Compiled[] {
    const tagged = exprs.find((x) => this.holdsTags(x[1]));
    if (tagged === undefined && !this.holdsTags(t)) return exprs.map((p) => this.compile(p));
    return exprs.map((p) => {
      const f = this.compile(p);
      let fit: ((v: unknown) => unknown) | null = null;
      if ((name === "=" || name === "!=") && tagged !== undefined) fit = this.fitter(tagged[1], p[1]);
      else if (COLLECTIONS.has(name) || name === "somes" || LISTS.has(name)) fit = this.fitter(t, p[1]);
      else if (this.holdsTags(p[1])) fit = untag;
      return fit ? (ctx: Ctx) => fit(f(ctx)) : f;
    });
  }

  /** The list functions of docs/spec/builtins.md whose arguments are not all functions. */
  private compileList(name: string, args: Compiled[]): Compiled {
    return (ctx) => {
      const vs = args.map((f) => f(ctx));
      switch (name) {
        case "first": {
          if (vs[0] === null) return null;
          const f = vs[1] as FnValue;
          return this.items(vs[0]).find((x) => f([x], ctx.frame)) ?? null;
        }
        case "index": {
          if (vs[0] === null) return null;
          const k = this.items(vs[0]).findIndex((x) => equal(x, vs[1]));
          return k < 0 ? null : k;
        }
        case "has?":
          return vs[0] !== null && this.items(vs[0]).some((x) => equal(x, vs[1]));
        case "joined":
          return vs.includes(null) ? null : vs.flatMap((xs) => this.items(xs));
        case "flattened":
          return vs[0] === null ? null : this.items(vs[0]).flatMap((xs) => (xs === null ? [] : this.items(xs)));
        case "slice": {
          if (vs.includes(null)) return null;
          const items = this.items(vs[0]);
          // A negative index counts back from the end, and an index past an end is that end.
          const at = (i: number) => Math.max(0, Math.min(items.length, i < 0 ? i + items.length : i));
          return items.slice(at(vs[1] as number), Math.max(at(vs[1] as number), at(vs[2] as number)));
        }
        case "repeated":
          return vs[1] === null ? null : Array.from({ length: vs[1] as number }, () => vs[0]);
        default:
          throw new Error(`unknown list function ${name}`);
      }
    };
  }

  private compileCollection(name: string, args: Compiled[]): Compiled {
    return (ctx) => {
      const vs = args.map((f) => f(ctx));
      if (vs[0] === null) return null;
      const items = this.items(vs[0]);
      const f = vs[vs.length - 1] as FnValue;
      const call = (...a: unknown[]) => f(a, ctx.frame);
      switch (name) {
        case "map":
          return items.map((x) => call(x));
        case "where":
          return items.filter((x) => call(x));
        case "sort": {
          const keys = items.map((x) => call(x) as number);
          return items.map((x, i) => [x, keys[i]!] as const).sort((a, b) => a[1] - b[1]).map(([x]) => x);
        }
        case "reverse":
          return [...items].reverse();
        case "reduce":
          return items.reduce((acc, x) => (f as FnValue)([acc, x], ctx.frame), vs[1]);
        case "sum":
          // "+" clamps the sum once. Each item lies within the number limit, so no step passes
          // the largest binary64 number, and the sum is never none.
          return items.length === 0 ? 0 : (BUILTINS["+"]!(...items) as number);
        case "count":
          return vs.length === 1 ? items.length : items.filter((x) => call(x)).length;
        case "any":
          return vs.length === 1 ? items.some(Boolean) : items.some((x) => call(x));
        case "all":
          return vs.length === 1 ? items.every(Boolean) : items.every((x) => call(x));
        case "somes":
          return items.filter((x) => x !== null);
        case "min-by":
        case "max-by": {
          // The first item with the smallest or the largest key, and none for no items
          // (docs/spec/builtins.md, rule min-and-max).
          let best: unknown = null;
          let bestKey = 0;
          for (const x of items) {
            const k = call(x) as number;
            if (best === null || (name === "min-by" ? k < bestKey : k > bestKey)) [best, bestKey] = [x, k];
          }
          return best;
        }
        case "distinct": {
          // Each item whose key equals no key of an item before it, in order.
          const keys: unknown[] = [];
          const out: unknown[] = [];
          for (const x of items) {
            const k = vs.length === 1 ? x : call(x);
            if (keys.some((y) => equal(y, k))) continue;
            keys.push(k);
            out.push(x);
          }
          return out;
        }
        default:
          throw new Error(`unknown collection function ${name}`);
      }
    };
  }

  /** A collection's items: a list's, or a group's or the scene's members. */
  private items(v: unknown): unknown[] {
    if (v instanceof Ref) return (this.objects[v.id]!.members ?? []).map((m) => new Ref(m));
    return v as unknown[];
  }

  /** A function of the file, by id, as a value. */
  fn(fid: number): FnValue {
    return this.functionValue(fid);
  }

  /** The function that an ease or a path holds now. */
  heldFn(held: { func: number } | Attribute, locals: Record<string, unknown> = {}): FnValue {
    return "func" in held ? this.fn(held.func) : (this.evaluate(held, locals) as FnValue);
  }

  private functionValue(fid: number, around?: Record<string, unknown>): FnValue {
    const last = this.fnValues[fid];
    if (last && sameAround(last.around, around)) return last.f;
    const params = this.doc.functions[fid]!.params;
    const f: FnValue = (args, frame) => this.call(fid, params, args, frame, around);
    this.fnValues[fid] = { around, f };
    return f;
  }

  // around holds the names a function value took from where it was made; a function with none
  // whose value follows only from its arguments is called once for each list of arguments.
  private call(
    fid: number,
    params: { name: string; type: Type }[],
    args: unknown[],
    frame: number | null,
    around?: Record<string, unknown>,
  ): unknown {
    const locals: Record<string, unknown> = { ...around };
    for (let i = 0; i < params.length; i++) {
      const p = params[i]!;
      // A parameter that does not accept none makes the call none (type-system.md 5.c).
      if (args[i] === null && !acceptsNone(p.type)) return null;
      locals[p.name] = args[i];
    }
    const k = around === undefined && this.pureFns()[fid] ? argsKey(args) : null;
    if (k === null) return this.functions[fid]!({ locals, frame });
    let memo = this.memos[fid];
    if (!memo) memo = this.memos[fid] = new Map();
    if (memo.has(k)) return memo.get(k);
    const v = this.functions[fid]!({ locals, frame });
    if (memo.size >= MEMO_SIZE) memo.clear();
    memo.set(k, v);
    return v;
  }

  /** Whether a function of the file is called once for each list of arguments (see pureFns). */
  isPure(fid: number): boolean {
    return this.pureFns()[fid]!;
  }

  /**
   * Which functions give a value that follows only from their arguments: their bodies read no
   * variable but a const one, no attribute and no shape, draw no random numbers, call no
   * function value they are given, and call only functions that do the same. Worked out once,
   * for every function together, so functions that call each other are found too.
   */
  private pureFns(): boolean[] {
    if (this.pure) return this.pure;
    const fns = this.doc.functions;
    const calls: number[][] = fns.map(() => []);
    const ok = fns.map((f, i) => this.pureExpr(f.body, calls[i]!));
    for (let changed = true; changed; ) {
      changed = false;
      fns.forEach((_, i) => {
        if (ok[i] && calls[i]!.some((c) => !ok[c])) [ok[i], changed] = [false, true];
      });
    }
    this.pure = ok;
    return ok;
  }

  // Whether an expression's value follows only from its locals, if the functions it calls (put
  // in calls) do.
  private pureExpr(e: Expr, calls: number[]): boolean {
    const [op] = e;
    const parts = e.slice(2);
    const all = (xs: unknown[]) => xs.every((x) => this.pureExpr(x as Expr, calls));
    switch (op) {
      case "lit": {
        // A literal may hold a function or a shape, which are objects.
        const plain = (v: unknown): boolean => v === null || typeof v !== "object" || (Array.isArray(v) && v.every(plain));
        return plain(parts[0]);
      }
      case "local":
      case "builtinfunc":
        return true;
      case "list":
      case "if":
      case "and":
      case "or":
        return all(parts);
      case "builtin":
        return all(parts.slice(1));
      case "format":
        return parts.every((p) => typeof p === "string" || this.pureExpr((p as [Expr, string])[0], calls));
      case "wrap":
      case "check":
        return this.pureExpr(parts[0] as Expr, calls);
      case "cond":
        return (parts[0] as [Expr, Expr][]).every(([c, v]) => this.pureExpr(c, calls) && this.pureExpr(v, calls)) && this.pureExpr(parts[1] as Expr, calls);
      case "let":
        return (parts[0] as [string, Expr][]).every(([, x]) => this.pureExpr(x, calls)) && this.pureExpr(parts[1] as Expr, calls);
      case "call":
        calls.push(parts[0] as number);
        return all(parts.slice(1));
      case "func":
        calls.push(parts[0] as number);
        return true;
      case "part": {
        // A part of a point, a list, a string or a color is the value's own; of a shape, the
        // model's.
        const whole = parts[0] as Expr;
        const c = this.core(whole[1]);
        const own = typeof c === "string" ? ["point", "complex", "string", "color", "transform"].includes(c) : "list" in c;
        return own && this.pureExpr(whole, calls) && (typeof parts[1] === "string" || this.pureExpr(parts[1] as Expr, calls));
      }
      case "read": {
        const [id, attr] = parts as [number, string | null];
        const s = this.slots[id]?.get(attr);
        return attr === null && this.objects[id]!.kind === "variable" && s !== undefined && s.state === FREE && this.constraints(s.type).some(([c]) => c === "const");
      }
      default:
        return false;
    }
  }

  // Reads and frames --------------------------------------------------------------------

  /**
   * A variable's or an attribute's value as read from a container: a shape's position converts through every
   * translate and transform that applies to the shape read but not to that container
   * (reference.md, "Coordinates").
   */
  read(id: number, attr: string | null, frame: number | null): unknown {
    const o = this.objects[id]!;
    // A fixed-size group has no position stored: it is where its frame puts its origin.
    if (o["fixed-size"] && attr === "pos") return this.exists(id) ? this.attrOf(id, "pos", frame) : null;
    const v = this.value(id, attr);
    if (attr === null || !SHAPES.has(o.kind) || v === null) return v;
    const isPoint = attr === "pos" || Boolean(POINT_ATTRS[o.kind]?.includes(attr));
    const isCoord = attr === "x" || attr === "y";
    if (!isPoint && !isCoord) return v;
    const m = this.frameOf(id, frame);
    if (m === null) return v;
    if (isPoint) return apply(m, v as number[]);
    const p = apply(m, this.value(id, "pos") as number[]);
    return p[attr === "x" ? 0 : 1];
  }

  /**
   * A shape's box as seen from a frame, [left, bottom, right, top], or null when it does not
   * exist: the box around its own geometry's corners after every transform on the way, and a
   * container's, the box around its members' that exist, cut to its clip's (reference.md,
   * "Placing").
   */
  box(id: number, frame: number | null): number[] | null {
    // A box reads the boxes of every member, and anchors read the same boxes again and again, so
    // each is kept until the next write; not while a row is measured, when its members are not
    // at their places.
    if (this.unplaced.size > 0) return this.boxNow(id, frame);
    const n = this.objects.length;
    const k = id * (n + 1) + (frame === null ? n : frame);
    let b = this.boxes.get(k);
    if (b === undefined) {
      b = this.boxNow(id, frame);
      this.boxes.set(k, b);
    }
    return b;
  }

  private boxNow(id: number, frame: number | null): number[] | null {
    if (!this.exists(id)) return null;
    const o = this.objects[id]!;
    if (o["fixed-size"]) {
      const [x, y] = this.attrOf(id, "pos", frame) as number[];
      return [x!, y!, x!, y!];
    }
    if (o.kind === "group" || o.kind === "instance") {
      const boxes = (o.members ?? []).map((m) => this.box(m, frame)).filter((b) => b !== null);
      if (boxes.length === 0) return null;
      const around = [0, 1, 2, 3].map((k) => (k < 2 ? Math.min : Math.max)(...boxes.map((b) => b![k]!)));
      const clip = o.clip === undefined ? null : this.box(o.clip, frame);
      return clip === null ? around : cutTo(around, clip);
    }
    const v = (attr: string) => this.value(id, attr) as number;
    let corners: number[][];
    if (o.kind === "line" || o.kind === "triangle") {
      corners = CORNERS[o.kind]!.map((c) => this.value(id, c) as number[]);
    } else if (THROUGH_POINTS.has(o.kind)) {
      corners = this.value(id, "points") as number[][];
      if (corners.length === 0) return null;
    } else if (o.kind === "curve") {
      const ends = [this.value(id, "from"), this.value(id, "to")] as number[][];
      const controls = this.value(id, "controls") as number[][] | null;
      if (controls === null || ends.some((e) => e === null)) return null;
      const [x0, y0, x1, y1] = curveBox(ends[0]!, controls, ends[1]!) as [number, number, number, number];
      corners = [
        [x0, y0],
        [x1, y0],
        [x1, y1],
        [x0, y1],
      ];
    } else if (o.kind === "arc" || o.kind === "ring") {
      const own = arcBox(v("x"), v("y"), v("r"), o.kind === "ring" ? v("width") : null, v("from"), v("to"));
      if (own === null) return null;
      const [x0, y0, x1, y1] = own as [number, number, number, number];
      corners = [
        [x0, y0],
        [x1, y0],
        [x1, y1],
        [x0, y1],
      ];
    } else {
      const [x, y] = [v("x"), v("y")];
      const [hw, hh] =
        o.kind === "circle" ? [v("r"), v("r")] : o.kind === "rect" ? [v("width") / 2, v("height") / 2] : [v("rx"), v("ry")];
      corners = [
        [x - hw, y - hh],
        [x + hw, y - hh],
        [x + hw, y + hh],
        [x - hw, y + hh],
      ];
    }
    if (corners.some((c) => c === null || c.some((n) => n === null || n === undefined))) return null;
    const m = this.frameOf(id, frame);
    const seen = m === null ? corners : corners.map((c) => apply(m, c) as number[]);
    const xs = seen.map((c) => c[0]!);
    const ys = seen.map((c) => c[1]!);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  }

  /**
   * The box [left, bottom, right, top], in the scene's own coordinates, around the shapes given
   * that exist, or null when none does: what a canvas with no view box of its own shows. Each
   * shape counts by its box, as box gives it, but a text by text(id), its box as drawn, or by its
   * position when that is null. A container counts by its members, cut to its clip.
   */
  shownBox(ids: number[], text: (id: number) => number[] | null): number[] | null {
    const boxes: number[][] = [];
    for (const id of ids) {
      const b = this.shownBoxOf(id, text);
      if (b !== null) boxes.push(b);
    }
    return boxes.length === 0 ? null : [0, 1, 2, 3].map((k) => (k < 2 ? Math.min : Math.max)(...boxes.map((b) => b[k]!)));
  }

  private shownBoxOf(id: number, text: (id: number) => number[] | null): number[] | null {
    const o = this.objects[id]!;
    if (o.kind === "scene") return this.shownBox(o.members ?? [], text);
    if (!this.exists(id)) return null;
    if (o["fixed-size"]) return this.box(id, null);
    if (o.kind === "group" || o.kind === "instance") {
      const around = this.shownBox(o.members ?? [], text);
      const clip = around === null || o.clip === undefined ? null : this.box(o.clip, null);
      return clip === null ? around : cutTo(around!, clip);
    }
    if (o.kind === "text") {
      const drawn = text(id);
      if (drawn !== null) return drawn;
      const [x, y] = this.attrOf(id, "pos", null) as number[];
      return [x!, y!, x!, y!];
    }
    return this.box(id, null);
  }

  /** The transform from a shape's frame to its container frame's, or null when there is none. */
  private frameOf(id: number, frame: number | null): number[] | null {
    // While a row is measured its members are not at their places, so nothing is kept then.
    if (this.unplaced.size > 0) return this.frameNow(id, frame);
    const n = this.objects.length;
    const k = id * (n + 1) + (frame === null ? n : frame);
    let m = this.frames.get(k);
    if (m === undefined) {
      m = this.frameNow(id, frame);
      this.frames.set(k, m);
    }
    return m;
  }

  private frameNow(id: number, frame: number | null): number[] | null {
    const shared = new Set<number>();
    for (let j: number | null = frame; j !== null; j = this.parents[j]!) shared.add(j);
    const steps: number[][] = [];
    for (let j: number | null = id; j !== null && !shared.has(j); j = this.parents[j]!) {
      if (this.objects[j]!.kind === "scene") break;
      steps.push(this.local(j, j !== id));
    }
    const m = compose(...steps);
    return m.every((x, i) => x === [1, 0, 0, 1, 0, 0][i]) ? null : m;
  }

  /** An attribute of a shape known only while drawing, read from a frame. */
  private attrOf(id: number, attr: string, frame: number | null): unknown {
    const o = this.objects[id]!;
    if (attr === "name") return o.name;
    // A transition's duration is known when compiling and written on it, not as an attribute.
    if (o.kind === "transition" && attr === "duration") return o.duration;
    if (o["fixed-size"] && attr === "pos") {
      const m = this.frameOf(id, frame);
      return m === null ? [0, 0] : apply(m, [0, 0]);
    }
    if (o.kind === "group" && !this.has(id, attr) && attr !== "length" && attr !== "members") {
      return (o.members ?? []).map((m) => this.attrOf(m, attr, frame));
    }
    if (o.kind === "instance" && !this.has(id, attr) && SPREAD.has(attr)) {
      return (o.members ?? []).map((m) => this.attrOf(m, attr, frame));
    }
    if (o.kind === "namespace") {
      // A member is an object of its own, named by the namespace: theme.ink (mtp-4rc).
      const m = this.member(id, attr);
      return this.objects[m]!.kind === "namespace" ? new Ref(m) : this.value(m, null);
    }
    if (attr === "length" && o.members) return o.members.length;
    if (attr === "members") return (o.members ?? []).map((m) => new Ref(m));
    if (o.kind === "instance" && !this.has(id, attr)) {
      const m = (o.members ?? []).find((x) => this.objects[x]!.name === attr);
      if (m !== undefined) return new Ref(m);
    }
    if (fromPoints(o.kind) && (attr === "x" || attr === "y" || attr === "pos")) {
      const p = this.mean(id, frame) as number[];
      return attr === "pos" ? p : p[attr === "x" ? 0 : 1];
    }
    return this.read(id, attr, frame);
  }

  /** The id of a namespace's member, by its own name. */
  member(id: number, attr: string): number {
    const o = this.objects[id]!;
    const m = (o.members ?? []).find((x) => this.objects[x]!.name === `${o.name}.${attr}`);
    if (m === undefined) throw new Error(`${o.name} has no member ${attr}`);
    return m;
  }

  /** The mean of a line's ends, a triangle's corners or a polyline's points: its position. */
  private mean(id: number, frame: number | null): number[] {
    const kind = this.objects[id]!.kind;
    if (THROUGH_POINTS.has(kind) || kind === "curve") {
      const points =
        kind === "curve"
          ? ([this.value(id, "from"), this.value(id, "to"), ...(this.value(id, "controls") as number[][])] as number[][])
          : (this.value(id, "points") as number[][]);
      const own = pointsMean(points);
      // The mean of the points seen from a frame is their mean, moved to that frame.
      const m = frame === null ? null : this.frameOf(id, frame);
      return m === null ? own : (apply(m, own) as number[]);
    }
    const pts = CORNERS[kind]!.map((c) => (frame === null ? this.value(id, c) : this.read(id, c, frame)) as number[]);
    return [0, 1].map((k) => pts.reduce((s, p) => s + p[k]!, 0) / pts.length);
  }

  private partOf(w: unknown, k: string, frame: number | null): unknown {
    if (w === null) return null;
    if (w instanceof Ref) return this.attrOf(w.id, k, frame);
    if (w instanceof Complex || (Array.isArray(w) && (k === "mod" || k === "arg"))) {
      // A complex number, or a point read as one: its parts, its modulus and its argument, an
      // angle in degrees from 0 up to 360 that is none for 0 (docs/spec/data-model.md).
      const [re, im] = w instanceof Complex ? [w.re, w.im] : [w[0] as number, w[1] as number];
      if (k === "re") return re;
      if (k === "im") return im;
      if (k === "mod") return Math.hypot(re, im);
      if (re === 0 && im === 0) return null;
      const deg = (Math.atan2(im, re) * 180) / Math.PI;
      return deg < 0 ? deg + 360 : deg;
    }
    if (Array.isArray(w)) {
      if (k === "length") return w.length;
      return w[k === "x" ? 0 : 1];
    }
    if (typeof w === "string") {
      if (k === "length") return [...w].length;
      // The model never knows which mode a page is in, so a color's channels are its light
      // value's (mtp-m34w.1).
      const i = "rgba".indexOf(k);
      const c = light(w);
      return Number.parseInt(c.slice(1 + 2 * i, 3 + 2 * i), 16) / 255;
    }
    return (w as Record<string, unknown>)[k];
  }
}

// A function's results kept, at most, before they are forgotten all at once.
const MEMO_SIZE = 20000;

// A list of arguments as a key, when each is a number, a string, a bool, none, or a short list
// of them such as a point; null otherwise. -0 is kept apart from 0, since a function may tell
// them apart.
function argsKey(args: unknown[]): string | null {
  let k = "";
  for (const a of args) {
    const part = keyOf(a, 2);
    if (part === null) return null;
    k += part;
  }
  return k;
}

function keyOf(a: unknown, depth: number): string | null {
  if (typeof a === "number") return Object.is(a, -0) ? "-0," : `${a},`;
  if (isBig(a)) return `${a.toString()}n,`;
  if (typeof a === "string") return `${JSON.stringify(a)},`;
  if (typeof a === "boolean") return a ? "t," : "f,";
  if (a === null) return "n,";
  if (!Array.isArray(a) || depth === 0 || a.length > 8) return null;
  let k = "[";
  for (const x of a) {
    const part = keyOf(x, depth - 1);
    if (part === null) return null;
    k += part;
  }
  return `${k}],`;
}

/** Whether a value meets one condition of a check: a comparison, (length n) on a string or a
 * list, or (one-of v...) (docs/spec/compiled-format.md, rule mtpc-expressions). */
function holds(op: string, v: unknown, lim: unknown): boolean {
  if (op === "length") return (typeof v === "string" ? [...v].length : Array.isArray(v) ? v.length : -1) === lim;
  if (op === "one-of") return (lim as unknown[]).some((c) => equal(v, c));
  const [x, y] = [v as number, lim as number];
  return op === ">=" ? x >= y : op === ">" ? x > y : op === "<=" ? x <= y : op === "<" ? x < y : false;
}

/** The first smallest or the first largest of several ints and ratios, and none for none. */
function extremeOf(name: string, xs: Exact[]): Exact | null {
  if (xs.length === 0) return null;
  let best = xs[0]!;
  for (const x of xs) if (exact.compare(x, best) === (name === "min" ? -1 : 1)) best = x;
  return best;
}

function acceptsNone(t: Type): boolean {
  return typeof t === "object" && "union" in t;
}

function sameAround(a?: Record<string, unknown>, b?: Record<string, unknown>): boolean {
  if (a === undefined || b === undefined) return a === b;
  for (const n in b) if (a[n] !== b[n]) return false;
  return true;
}

// One function value for each built-in function, as = compares functions by identity.
const builtinValues = new Map<string, FnValue>();

/** A value of a type of reals: each int and ratio that it holds as a real. */
/** A value with the kind of each Tagged value in it taken off. */
function untag(v: unknown): unknown {
  if (v instanceof Tagged) return untag(v.value);
  if (Array.isArray(v) && v.some((x) => x instanceof Tagged || Array.isArray(x))) return v.map(untag);
  return v;
}

function asReals(v: unknown): unknown {
  if (Array.isArray(v)) return v.some((x) => isBig(x) || Array.isArray(x)) ? v.map(asReals) : v;
  return toReal(v);
}

/** A value of type complex: a number as a complex. */
function asComplex(v: unknown): unknown {
  return typeof v === "number" || isBig(v) ? new Complex(toReal(v) as number, 0) : v;
}

function builtinValue(name: string): FnValue {
  let f = builtinValues.get(name);
  if (!f) builtinValues.set(name, (f = makeBuiltinValue(name)));
  return f;
}

function makeBuiltinValue(name: string): FnValue {
  const impl = BUILTINS[name]!;
  return (args) => {
    if (args.some((a) => a === null)) return null;
    try {
      return impl(...args);
    } catch (err) {
      if (err instanceof Undefined) return null;
      throw err;
    }
  };
}

/** A value shown in a string: by its format spec, or as Python shows it with none. */
export function show(v: unknown, t: Type, spec: string): string {
  v = untag(v);
  const kind = typeof t === "string" ? t : "real";
  // A ratio, and an int beyond 2^53, is shown with every digit, as the compiler shows it, unless a
  // format spec rounds it.
  if (spec) return format(typeof v === "bigint" && kind === "int" ? v : toReal(v), spec, kind === "string" || typeof v === "string" ? "str" : kind);
  if (isBig(v) || (kind === "ratio" && typeof v === "number")) return exact.text(v as Exact);
  if (typeof v === "number") return kind === "int" ? String(Math.round(v)) : pyStr(v);
  if (typeof v === "boolean") return v ? "True" : "False";
  if (Array.isArray(v)) return `(${v.map((x) => pyStr(Number(x))).join(", ")})`;
  if (v instanceof Complex) return `(${pyStr(v.re)}${v.im < 0 ? "-" : "+"}${pyStr(Math.abs(v.im))}j)`;
  return String(v);
}

/**
 * The text of a value as an mtp literal, as (fmt X) writes it (docs/spec/builtins.md,
 * string-functions). t is the type of the value, and core strips a type to its core.
 */
export function literal(v: unknown, t: Type, core: (t: Type) => Type): string {
  if (v === null) return "none";
  if (v instanceof Tagged) {
    const c = core(t);
    const kinds = (m: Type) => {
      const k = core(m);
      return typeof k === "object" && "list" in k ? "list" : k;
    };
    const member = typeof c === "object" && "tagged" in c ? c.tagged.find((m) => kinds(m) === v.kind) : undefined;
    return literal(v.value, member ?? t, core);
  }
  if (typeof v === "boolean") return v ? "true" : "false";
  if (typeof v === "string") return v;
  if (typeof v === "bigint") return String(v);
  if (v instanceof exact.Ratio) return exact.text(v);
  if (v instanceof Complex) return `${pyStr(v.re)}${v.im < 0 ? "-" : "+"}${pyStr(Math.abs(v.im))}i`;
  const c = core(t);
  if (Array.isArray(v)) {
    if (typeof c === "object" && "list" in c) return `{${v.map((x) => literal(x, c.list, core)).join(" ")}}`;
    return `[${v.map((x) => pyStr(Number(x))).join(" ")}]`;
  }
  if (typeof v === "number" && c === "ratio") return exact.text(v);
  if (typeof v === "number") return c === "int" && Number.isInteger(v) ? String(v) : pyStr(v);
  return String(v);
}

export function percent(x: number): string {
  return `${Number((100 * x).toFixed(6))}%`;
}

// Each side of a box [left, bottom, right, top] moved into a clip's box: the two boxes' overlap,
// or, with none, a box of no size at the clip's edge nearest the first.
function cutTo(box: number[], clip: number[]): number[] {
  return box.map((n, k) => Math.min(Math.max(n, clip[k % 2]!), clip[(k % 2) + 2]!));
}

// A point on a box [left, bottom, right, top]: the middle of a side or a corner, pushed out by
// gap on each side it names.
function anchorOf(side: string, box: number[], gap: number): number[] {
  const [l, b, r, t] = box as [number, number, number, number];
  const x = side.includes("left") ? l - gap : side.includes("right") ? r + gap : (l + r) / 2;
  const y = side.startsWith("top") ? t + gap : side.startsWith("bottom") ? b - gap : (b + t) / 2;
  return [x, y];
}
