// The live model (docs/spec/world-model.md): turns each expression of a .mtpc into a function once,
// and holds the value of every variable and attribute. A write changes a free one and forgets only
// what depends on it, and a bound one is computed again the next time that it is read
// (docs/spec/reactivity.md). The compiler has proved every type, so nothing here checks one.
import { BUILTINS, Complex, FontParts, LIMIT, RANGE_LIMIT, Ref, Tagged, Undefined, apply, compose, equal, exactly, invert, mod, pointsMean, roundHalfAway, wrapInto } from "./builtins.ts";
import { type Frac, type Step, addFractions, arg, frac, hypot, moved, movedFrom, partsOf, powerOfFractions, subtractFractions } from "./correct.ts";
import { type Geometry, type Bounds, type ExactBounds, boundsOf, cutTo, exactBoundsOf, exactCutTo, exactUnion, exactlyMoved, half, union } from "./bounds.ts";
import { channels, colorFrom, dark, light, lightDark, readColor } from "./colors.ts";
import type { Attribute, Doc, Expr, GroupParts, Guard, MoveParts, Obj, Param, Target, Type } from "./doc.ts";
import { isFixed } from "./doc.ts";
import { cssVariable } from "./css.ts";
import * as exact from "./exact.ts";
import { isBig, toExact, toReal, type Exact } from "./exact.ts";
import { format, pyStr } from "./format.ts";
import { addBits, nextSeed, part, shuffle, siteFor, within } from "./random.ts";

export { cssVariable };

// What a shape declared with a motif sets on the shapes of its body and reads from them, as a group
// does (docs/spec/scene.md, rule motif-shapes).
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
// The shapes whose box needs a sine or a square root.
const CURVED = new Set(["bezier", "arc", "ring"]);
/** The kinds of group (docs/spec/scene.md, rule collection-signatures). */
export const GROUPS = new Set(["group", "row", "column"]);
const FRAME = new Set(["shift-x", "shift-y", "rotate", "scale-x", "scale-y"]);
// The shapes whose position is the mean of their list of points.
const THROUGH_POINTS = new Set(["polyline", "polygon"]);
const CORNERS: Record<string, string[]> = { line: ["from", "to"], triangle: ["a", "b", "c"] };
// A curve's position is the mean of its ends and controls.
const fromPoints = (kind: string) => CORNERS[kind] !== undefined || THROUGH_POINTS.has(kind) || kind === "bezier";
// The shift of a shape is its shift-x and its shift-y, as its pos is its x and its y.
const SHIFT = ["shift-x", "shift-y"];
const isPoint = (p: unknown): p is number[] => Array.isArray(p) && p.length === 2 && typeof p[0] === "number" && typeof p[1] === "number";
// The attributes a write of such a shape's x, y or pos writes.
const PLACED_BY: Record<string, string[]> = { ...CORNERS, polyline: ["points"], polygon: ["points"], bezier: ["from", "to", "controls"] };
const LISTS_OF_POINTS = new Set(["points", "controls"]);
// The built-ins that decide something with none themselves; every other one gives none when an
// argument is none (docs/spec/evaluation.md, rule none-propagates).
const NONE_AWARE = new Set(["none?", "some?", "somes", "=", "!="]);
// The types whose values are plain numbers.
const NUMBERS = new Set(["real", "int", "ratio"]);
// What the arithmetic built-ins give for two plain numbers, as builtins.ts does: a result is
// clamped to the number limit, and a NaN, which has no value to clamp, is none.
const limit = (x: number) => (Number.isNaN(x) ? null : x > LIMIT ? LIMIT : x < -LIMIT ? -LIMIT : 0 + x);

/** Each number of a written point, list or complex clamped to the number limit (Rule number-limit). No
 * number is -0, which 0 + turns into 0. */
function withinLimit(v: unknown): unknown {
  if (typeof v === "number") return 0 + Math.min(Math.max(v, -LIMIT), LIMIT);
  if (v instanceof Complex) return new Complex(withinLimit(v.re) as number, withinLimit(v.im) as number);
  if (Array.isArray(v)) return v.map(withinLimit);
  return v;
}

const FAST: Record<string, (a: number, b: number) => number | boolean | null> = {
  "+": (a, b) => limit(a + b),
  "-": (a, b) => limit(a - b),
  "*": (a, b) => limit(a * b),
  "/": (a, b) => (b === 0 ? null : limit(a / b)),
  mod: (a, b) => (b === 0 ? null : mod(a, b)),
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
const COLLECTIONS = new Set(["map", "where", "sorted", "reversed", "reduce", "sum", "count", "any", "all", "min-by", "max-by", "distinct"]);
const BOX_POINTS = new Set(["top", "bottom", "left", "right", "top-left", "top-right", "bottom-left", "bottom-right"]);

/**
 * The frames that an expression is written in (docs/spec/compiled-format.md, rule mtpc-frames):
 * null for those of the scene alone, an id i from 0 for an attribute of the entry i, whose own frame
 * counts, and -1 - i for what the body of the entry i holds.
 */
export type Place = number | null;

/** What an expression needs to run: the names around it, and the frames of its caller. */
interface Ctx {
  locals: Record<string, unknown>;
  frame: Place;
}

type Compiled = (ctx: Ctx) => unknown;

/** A variable or an attribute: its value, as written or as last computed, and how it gets it. */
export interface Slot {
  id: number;
  attr: string | null;
  key: string;
  type: Type;
  // Computed once more after each change of what it reads, or held until a write.
  bound: boolean;
  // It takes no write: a bound or a const container.
  fixed: boolean;
  value: unknown;
  fn: Compiled | null;
  ctx: Ctx;
  // Whether a bound value is computed and not forgotten since, and what it was computed from.
  cached: boolean;
  reads: Slot[];
}
/** A function value: its arguments, and the frames of the expression calling it. */
export type FnValue = (args: unknown[], frame: Place) => unknown;

/** A record that a (rec …) made: each const attribute as its value, and each bound one as what
 * computes it, with the names from around the form (docs/spec/data-model.md, rule records). */
export class Rec {
  constructor(
    readonly classes: string[],
    readonly read: Record<string, () => unknown>,
    readonly types: Record<string, Type>,
  ) {}
}

/** A movement that an expression made, with the names from around it (docs/spec/time.md). */
export class Movement {
  constructor(
    readonly form: "move" | "with-lag",
    readonly parts: MoveParts | GroupParts,
    readonly locals: Record<string, unknown>,
  ) {}
}

const TOP: Ctx = { locals: {}, frame: null };

function key(id: number, attr: string | null): string {
  return `${id}:${attr ?? ""}`;
}

function withIndices(attr: string | null, indices: (number | string)[]): string | null {
  return indices.length === 0 ? attr : `${attr ?? ""}${indices.map((i) => `[${i}]`).join("")}`;
}

/** The attribute and the keys of a part of its value, or null when attr names a whole one. A key is
 * an index, or a word such as arg (docs/spec/compiled-format.md, rule mtpc-targets). */
export function itemOf(attr: string | null): [string | null, (number | string)[]] | null {
  const at = attr?.indexOf("[") ?? -1;
  if (at < 0) return null;
  const keys = attr!.slice(at + 1, -1).split("][").map((k) => (/^-?\d+$/.test(k) ? Number(k) : k));
  return [attr!.slice(0, at) || null, keys];
}

// An index below 0 counts back from the end (docs/spec/builtins.md, slice).
function place(list: unknown[], i: number): number | null {
  const j = i < 0 ? i + list.length : i;
  return j >= 0 && j < list.length ? j : null;
}

/** The part of a value at the keys, or null when there is no such part. */
export function itemAt(v: unknown, keys: (number | string)[]): unknown {
  for (const k of keys) {
    if (v === null || v === undefined) return null;
    if (typeof k === "string") v = ownPart(v, k);
    else {
      const j = Array.isArray(v) ? place(v, k) : null;
      if (j === null) return null;
      v = (v as unknown[])[j];
    }
  }
  return v;
}

/** A copy of a value with the part at the keys replaced, or undefined when there is no such part. */
export function withItem(whole: unknown, keys: (number | string)[], v: unknown): unknown {
  if (keys.length === 0) return v;
  const [k, ...rest] = keys as [number | string, ...(number | string)[]];
  if (typeof k === "string") return withPart(whole, k, v as number);
  const j = Array.isArray(whole) ? place(whole, k) : null;
  if (j === null) return undefined;
  const item = withItem((whole as unknown[])[j], rest, v);
  if (item === undefined) return undefined;
  const out = [...(whole as unknown[])];
  out[j] = item;
  return out;
}

/** A color with a channel replaced, or a point or a complex number with its re, im, mod or arg replaced: a new modulus keeps the
 * argument, and a new argument keeps the modulus (docs/spec/data-model.md). */
function withPart(whole: unknown, k: string, v: number): unknown {
  if (typeof whole === "string") {
    // A channel of a color, in its light value and in its dark value.
    const c = "rgba".indexOf(k);
    if (c < 0) return undefined;
    const put = (color: string) => colorFrom(channels(color).map((x, i) => (i === c ? v : x)));
    return lightDark(put(light(whole)), put(dark(whole)));
  }
  const c = whole instanceof Complex ? whole : isPoint(whole) ? new Complex(whole[0]!, whole[1]!) : null;
  if (c === null) return undefined;
  let [re, im] = [c.re, c.im];
  if (k === "re") re = v;
  else if (k === "im") im = v;
  else {
    const r = k === "mod" ? v : hypot(re, im);
    const a = k === "arg" ? v : ((ownPart(whole, "arg") as number | null) ?? 0);
    [re, im] = BUILTINS.polar!(r, a) as [number, number];
  }
  return whole instanceof Complex ? new Complex(re, im) : [re, im];
}

/** A point or each point of a list after some steps, and any other value as it is. */
function movedBy<T>(parts: Parts, v: T): T {
  if (v instanceof Tagged) return new Tagged(v.kind, movedBy(parts, v.value)) as T;
  if (isPoint(v)) return withinLimit(moved(parts, v as unknown as [number, number])) as T;
  return Array.isArray(v) ? (v.map((x) => movedBy(parts, x)) as T) : v;
}

/** A condition of a type, with the values in it. */
type Condition = [string, ...unknown[]];

type Parts = ReturnType<typeof partsOf>;

/** How a writer reads and writes a container that places something: in the coordinates in which an
 * expression outside the scene reads it, with the frames around the container as they were when this
 * was made (docs/spec/evaluation.md, rule point-writes). */
export interface Placing {
  /** What holds the point or the points: the attribute itself, or for a coordinate, that of its point. */
  whole: string | null;
  /** The coordinate that the container is, or null for a whole point or a list of points. */
  axis: 0 | 1 | null;
  /** Whether a frame turns, so that each coordinate outside depends on both inside. */
  turned: boolean;
  out: Parts;
  /** null when a frame with a scale of 0 cannot be undone. */
  back: Parts | null;
}

/** What was worked out since the last write, with the containers that it read. */
interface Known<T> {
  value: T;
  reads: Slot[];
}

/** The scene as the stand-ins of a canvas see it (docs/spec/lifecycle.md, rule stand-in-values): some
 * containers hold another value, and so do those that depend on them. The values worked out from it are
 * kept here, so the scene and what it keeps stay as they are. */
export interface Supposed {
  /** The containers whose value may be another one. */
  changed: Set<Slot>;
  /** The value of a container, given the one that it would have otherwise. */
  held(s: Slot, value: unknown): unknown;
  /** The last value of a container that counts with it, or undefined. */
  last(s: Slot): unknown;
  /** Whether an entry counts as existing though it has stopped existing. */
  alive(id: number): boolean;
  values: Map<Slot, unknown>;
  kept: Map<unknown, Map<unknown, Known<unknown>>>;
}

export class Runtime {
  readonly doc: Doc;
  readonly objects: Obj[];
  /** How many bound values have been computed, so a test can see what a write recomputes. */
  evaluations = 0;
  /** Counts the writes that changed something; see touchedAt. */
  clock = 0;
  /** The views with a quiet mode, those with an on-live, and those of them quiet now: every copy of
   * them is quiet (docs/spec/lifecycle.md, rule quiet-and-live). Each starts quiet. */
  readonly quietMode = new Set<number>();
  readonly quiet = new Set<number>();
  /** The canvases not ready yet (docs/spec/lifecycle.md, rule canvas-ready): the listeners in one
   * hear nothing, and the controls that write what it shows take no press. */
  readonly unready = new Set<number>();
  /** The value of a part of a font as the page's CSS sets it, or undefined when it sets none
   * (docs/spec/data-model.md, the part "Records"). The page sets this. */
  fontPart: (font: Obj, part: string) => unknown = () => undefined;
  // How many jumps are under way: writes that set a state, which a canvas shows at once.
  private jumps = 0;
  private touched: number[] = [];
  // Each object's variables and attributes, by attribute (null for a variable's value). Reads
  // are most of the runtime's work, so they find their slot without building a key.
  private slots: Map<string | null, Slot>[];
  private byKey = new Map<string, Slot>();
  private names = new Map<string, number[]>();
  private ids = new Map<Obj, number>();
  /** Decides each write of a free value that changes something, by its key: a write it rejects
   * is skipped (docs/spec/concurrency.md). */
  gate: ((k: string) => boolean) | null = null;
  // The axis a write of a shape's x or y writes into its points, ends or controls, if any.
  private axis: "x" | "y" | null = null;
  // For each object, the exists slots of it and of the entries around it.
  private existsChain: Slot[][] = [];
  /** What the scene is supposed to hold while a canvas draws a stand-in, or null. */
  supposed: Supposed | null = null;
  // The containers read by what is being computed now, if anything is (rule dependencies).
  private reading: Slot[] | null = null;
  // Each transform between two places, each set of bounds, and each row's and column's places,
  // worked out since the last write.
  private moves = new Map<string, Known<Parts | null>>();
  private boxes = new Map<number, Known<Bounds | null>>();
  private exactBoxes = new Map<number, Known<ExactBounds | null>>();
  private places = new Map<number, Known<Map<number, number[]>>>();
  private made = new WeakMap<Expr, Compiled>();
  private madeExact = new WeakMap<Expr, Compiled>();
  private pure: boolean[] | null = null;
  // What each function that follows only from its arguments gave, by its arguments.
  private memos: Map<string, unknown>[] = [];
  // Whether each function calls itself, and what the calls of such functions gave while the outermost
  // of them runs.
  private recursive: (boolean | undefined)[] = [];
  private given: Given | null = null;
  // The function value of each function of the file, and of each built-in function by its type. = compares
  // functions by identity (docs/spec/evaluation.md, rule equality-by-content).
  private fnValues: (FnValue | undefined)[] = [];
  private builtinValues = new Map<Type, Map<string, FnValue>>();
  // The rows and columns whose members are being measured, so are not moved to their places.
  private unplaced = new Set<number>();
  private dependents = new Map<string, Set<string>>();
  private functions: Compiled[] = [];
  private listeners: ((changed: Set<string>) => void)[] = [];
  // While writes are made together, what they changed, told to the listeners once at the end.
  private pending: Set<string> | null = null;

  constructor(doc: Doc) {
    this.doc = doc;
    this.objects = doc.objects;
    this.slots = doc.objects.map(() => new Map());
    doc.objects.forEach((o, i) => {
      this.ids.set(o, i);
      if (o.kind === "on-live") this.quietMode.add(o.parent!);
      const full = o["full-name"];
      if (full !== null) this.names.set(full, [...(this.names.get(full) ?? []), i]);
    });
    for (const v of this.quietMode) this.quiet.add(v);
    for (const f of doc.functions) for (const p of f.params) this.localTypes.set(p.name, p.type);
    this.functions = doc.functions.map((f) => this.compileFor(f.result, f.body));
    const starts: Slot[] = [];
    doc.objects.forEach((o, i) => {
      if (o.kind === "variable") starts.push(...this.load(i, null, o.value!));
      if (o.exists) this.load(i, "exists", o.exists);
      for (const [attr, p] of Object.entries(o.attrs)) starts.push(...this.load(i, attr, p));
      // The runtime works these two out (docs/spec/time.md, rule step-read).
      if (o.kind === "play" || o.kind === "stepper") {
        this.load(i, "step", { type: "int", free: 0 });
        this.load(i, "playing", { type: "bool", free: false });
      }
    });
    this.existsChain = doc.objects.map((_, id) => {
      const chain: Slot[] = [];
      for (let i: number | null = id; i !== null; i = this.objects[i]!.parent) {
        const s = this.slots[i]!.get("exists");
        if (s) chain.push(s);
      }
      return chain;
    });
    // While a shape does not exist every read of it, and of its members when it is a container,
    // is none, so each of their attributes follows its exists.
    this.existsChain.forEach((chain, id) => {
      for (const s of chain) for (const attr of this.slots[id]!.keys()) if (attr !== "exists") this.follow(s.key, key(id, attr));
    });
    // The starts may read each other: started gives the one that is read first its value first.
    for (const s of starts) this.started(s);
  }

  private follow(read: string, by: string): void {
    let found = this.dependents.get(read);
    if (!found) this.dependents.set(read, (found = new Set()));
    found.add(by);
  }

  /** The value of a free-from or a const-from container, computed once, when the page opens. */
  private started(s: Slot): unknown {
    if (s.fn === null || s.bound) return s.value;
    const fn = s.fn;
    s.fn = null;
    s.value = this.unread(() => this.constrain(s.type, fn(s.ctx), null));
    return s.value;
  }

  /** Runs work without counting what it reads as read by what is being computed now. */
  private unread<T>(work: () => T): T {
    const outer = this.reading;
    this.reading = null;
    try {
      return work();
    } finally {
      this.reading = outer;
    }
  }

  /** What is kept under k in kept, or made now, with its reads counted either way. */
  private keep<K, T>(kept: Map<K, Known<T>>, k: K, make: () => T): T {
    let known = kept.get(k);
    const w = this.supposed;
    if (w) {
      const usual = known;
      let own = w.kept.get(kept);
      if (!own) w.kept.set(kept, (own = new Map()));
      kept = own as Map<K, Known<T>>;
      known = kept.get(k);
      if (!known && usual && !usual.reads.some((s) => w.changed.has(s) || w.alive(s.id))) known = usual;
    }
    if (known === undefined) {
      const outer = this.reading;
      const reads: Slot[] = [];
      this.reading = reads;
      try {
        known = { value: make(), reads };
      } finally {
        this.reading = outer;
      }
      kept.set(k, known);
    }
    if (this.reading) for (const s of known.reads) this.reading.push(s);
    return known.value;
  }

  /** Whether a type holds none: a union with none, or a type that refines one. */
  mayBeNone(t: Type): boolean {
    while (typeof t === "object" && "refine" in t) t = t.refine;
    return t === "none" || (typeof t === "object" && ("union" in t || ("tagged" in t && t.tagged.includes("none"))));
  }

  /** A type with its conditions and its none taken off: what its values are. */
  core(t: Type): Type {
    while (typeof t === "object" && ("union" in t || "refine" in t)) t = "union" in t ? t.union[0] : t.refine;
    return t;
  }

  /** The conditions of a type, with those of each type it refines, as a control reads its
   * target's range from them. */
  constraintsOf(t: Type): Condition[] {
    return this.constraints(t);
  }

  private constraints(t: Type): Condition[] {
    while (typeof t === "object" && "union" in t) t = t.union[0];
    if (typeof t !== "object" || !("refine" in t)) return [];
    // Each write reads the conditions of its target, so they are decoded once.
    let found = this.conditions.get(t);
    if (found === undefined) {
      found = [...this.constraints(t.refine), ...this.conditionsFor(t.refine, t.constraints)];
      this.conditions.set(t, found);
    }
    return found;
  }

  /** Conditions on values of a type, with the values in them as the runtime holds them. */
  private conditionsFor(t: Type, written: readonly Condition[]): Condition[] {
    return written.map((c): Condition => {
      const [op, x] = c;
      if (op === "one-of") return [op, (x as unknown[]).map((v) => this.decode(t, v))];
      if (op in COMPARE) return [op, this.decode(t, x)];
      return c;
    });
  }

  private readonly conditions = new Map<Type, Condition[]>();

  /** The type of each parameter and let name, by its name, as its value is held. */
  private readonly localTypes = new Map<string, Type>();

  /** Makes the slot of a container, and gives it when its value is still to be computed. */
  private load(id: number, attr: string | null, p: Attribute): Slot[] {
    const k = key(id, attr);
    const e = p.bound ?? p["free-from"] ?? p["const-from"];
    const s: Slot = {
      id,
      attr,
      key: k,
      type: p.type,
      bound: p.bound !== undefined,
      fixed: isFixed(p),
      value: null,
      fn: e ? this.compileFor(p.type, e) : null,
      ctx: { locals: {}, frame: this.placeOf(id, attr) },
      cached: false,
      reads: [],
    };
    this.slots[id]!.set(attr, s);
    this.byKey.set(k, s);
    if (e) return s.bound ? [] : [s];
    s.value = this.decode(p.type, "free" in p ? p.free : p.const);
    return [];
  }

  /** Called with the variables and attributes that may have changed after every write. */
  onChange(listener: (changed: Set<string>) => void): void {
    this.listeners.push(listener);
  }

  /** Whether an entry exists now: not while its exists, or that of an entry around it, is false. */
  exists(id: number): boolean {
    if (this.supposed?.alive(id)) return true;
    for (const s of this.existsChain[id]!) if (!this.get(s)) return false;
    return true;
  }

  /** Whether an entry may stop existing: it, or an entry around it, has an exists. */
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

  /** The id of the entry with a full name, of one of the kinds given or of any kind, or undefined. */
  find(name: string, ...kinds: string[]): number | undefined {
    const found = this.names.get(name) ?? [];
    return kinds.length === 0 ? found[0] : found.find((i) => kinds.includes(this.objects[i]!.kind));
  }

  /** The id of an entry. */
  idOf(o: Obj): number {
    return this.ids.get(o)!;
  }

  /** The id of a named entry. */
  id(name: string): number {
    const i = this.find(name);
    if (i === undefined) throw new Error(`no object named ${name}`);
    return i;
  }

  /** A variable's or an attribute's value as stored, in its shape's own frame; pos is x and y. */
  value(id: number, attr: string | null = null): unknown {
    const item = itemOf(attr);
    if (item) return itemAt(untag(this.value(id, item[0])), item[1]);
    const o = this.objects[id]!;
    if (attr !== "exists" && !this.exists(id)) return null;
    if (attr === null && o.kind !== "variable") return new Ref(id);
    const s = this.slots[id]!.get(attr);
    if (s) {
      if (o.kind === "font") {
        const set = this.fontPart(o, attr!);
        if (set !== undefined) return set;
      }
      return this.get(s);
    }
    if (attr === "shift" && this.has(id, "shift-x")) return SHIFT.map((part) => this.value(id, part));
    if (attr === "pos") {
      if (fromPoints(o.kind)) return this.mean(id);
      const xy = [this.value(id, "x"), this.value(id, "y")];
      return xy.includes(null) ? null : xy;
    }
    if ((attr === "x" || attr === "y") && fromPoints(o.kind)) {
      const p = this.mean(id);
      return p === null ? null : p[attr === "x" ? 0 : 1];
    }
    throw new Error(`no variable or attribute ${key(id, attr)}`);
  }

  has(id: number, attr: string | null): boolean {
    return this.slots[id]!.has(itemOf(attr)?.[0] ?? attr);
  }

  private get(s: Slot): unknown {
    this.reading?.push(s);
    if (this.supposed) return this.getSupposed(this.supposed, s);
    if (!s.bound) return s.fn === null ? s.value : this.started(s);
    if (s.cached) return s.value;
    this.evaluations++;
    const outer = this.reading;
    const reads: Slot[] = [];
    this.reading = reads;
    try {
      s.value = s.fn!(s.ctx);
    } finally {
      this.reading = outer;
    }
    for (const r of reads) this.follow(r.key, s.key);
    s.reads = reads;
    s.cached = true;
    return s.value;
  }

  private getSupposed(w: Supposed, s: Slot): unknown {
    if (w.values.has(s)) return w.values.get(s);
    const usual = () => this.supposing(null, () => this.get(s));
    // Whether a shape exists follows the scene alone.
    if (s.attr === "exists") return usual();
    const last = w.last(s);
    const changed = w.changed.has(s);
    if (!changed && last !== undefined) return last;
    if (!changed && (!s.bound || s.cached)) return usual();
    const v = w.held(s, s.bound ? s.fn!(s.ctx) : last !== undefined ? last : usual());
    w.values.set(s, v);
    return v;
  }

  /** Runs work with the scene supposed to hold other values, or with none for null. */
  supposing<T>(w: Supposed | null, work: () => T): T {
    const was = this.supposed;
    this.supposed = w;
    try {
      return work();
    } finally {
      this.supposed = was;
    }
  }

  /** Some containers, given by their keys, and each one that depends on them (rule dependencies),
   * without whether an entry exists. */
  following(keys: Iterable<string>): Set<Slot> {
    const found = new Set<Slot>();
    const add = (k: string): void => {
      const s = this.byKey.get(k);
      if (!s || s.attr === "exists" || found.has(s)) return;
      found.add(s);
      this.dependents.get(k)?.forEach(add);
    };
    for (const k of keys) add(k);
    return found;
  }

  /** The containers of an entry that are among some. */
  among(id: number, slots: Set<Slot>): Slot[] {
    return [...this.slots[id]!.values()].filter((s) => slots.has(s));
  }

  /** The values that some containers were last computed from, at any depth. */
  sources(slots: Slot[], found = new Map<Slot, unknown>()): Map<Slot, unknown> {
    for (const s of slots) {
      this.get(s);
      for (const r of s.reads) {
        if (found.has(r) || r.attr === "exists") continue;
        found.set(r, this.get(r));
        if (r.bound) this.sources([r], found);
      }
    }
    return found;
  }

  /** Whether the frame of an entry, or its place in a row or a column, follows some containers. */
  framedBy(id: number, slots: Set<Slot>): boolean {
    if (this.among(id, slots).some((s) => FRAME.has(s.attr!) || (this.objects[id]!.kind === "motif" && (s.attr === "x" || s.attr === "y")))) return true;
    const row = this.parent(id);
    if (row === null || !this.isRow(row)) return false;
    this.placesIn(row);
    return this.places.get(row)?.reads.some((s) => slots.has(s)) ?? false;
  }

  /** The entry that holds an object: a group, a shape declared with a motif, the scene, a formula, a
   * term or a view; null for a declaration at the top level. */
  parent(id: number): number | null {
    return this.objects[id]!.parent;
  }

  /** The matrix of the frame of a shape (docs/spec/scene.md, rule frames): its scales, then its
   * rotation, then its shift. */
  frameOf(id: number): number[] {
    const { scale, turn, shift } = this.frameStep(id);
    const [[sx, sy], [dx, dy]] = [scale, shift];
    if (turn === 0) return [sx, 0, 0, sy, dx, dy];
    const [c, s] = [BUILTINS.cosd!(turn) as number, BUILTINS.sind!(turn) as number];
    return [c * sx, s * sx, -s * sy, c * sy, dx, dy];
  }

  /**
   * The transform from the coordinates of a shape to those of what holds it, or with members, from
   * the coordinates of the body of a group or of a shape declared with a motif. The members of a
   * fixed-size group are in screen pixels: pixel is how many scene units one pixel is on the canvas
   * drawing them. Anything else that reads them, which no canvas sizes, sees them all at the shift
   * of the group (docs/spec/scene.md, rule fixed-size-positions).
   */
  local(id: number, members = false, pixel = 0): number[] {
    const o = this.objects[id]!;
    const steps: number[][] = [];
    if (members && this.isFixedSize(id)) steps.push([pixel, 0, 0, pixel, 0, 0]);
    if (o.kind === "motif" && members) steps.push(this.origin(id));
    steps.push(this.frameOf(id));
    steps.push([1, 0, 0, 1, ...this.placeInRow(id)]);
    return compose(...steps);
  }

  /** How far a member of a row or a column is moved, last, to its place after the members before
   * it. */
  private placeInRow(id: number): number[] {
    const row = this.parent(id);
    return (row !== null && this.isRow(row) && !this.unplaced.has(row) && this.placesIn(row).get(id)) || [0, 0];
  }

  private frameStep(id: number): Step {
    const v = (attr: string, other: number) => (this.value(id, attr) as number | null) ?? other;
    return { scale: [v("scale-x", 1), v("scale-y", 1)], turn: v("rotate", 0), shift: [v("shift-x", 0), v("shift-y", 0)], undone: false };
  }

  /** The x and the y of a shape declared with a motif, which place the origin of its body. */
  private origin(id: number): number[] {
    return [1, 0, 0, 1, (this.value(id, "x") as number | null) ?? 0, (this.value(id, "y") as number | null) ?? 0];
  }

  /** Whether a shape is in a fixed-size group, at any depth. */
  inPixels(id: number): boolean {
    for (let j = this.parent(id); j !== null; j = this.parent(j)) if (this.isFixedSize(j)) return true;
    return false;
  }

  isFixedSize(id: number): boolean {
    return GROUPS.has(this.objects[id]!.kind) && this.value(id, "fixed-size") === true;
  }

  private isRow(id: number): boolean {
    const kind = this.objects[id]!.kind;
    return kind === "row" || kind === "column";
  }

  /** Whether an entry holds shapes: the scene, a group, or a shape declared with a motif. */
  holdsShapes(id: number): boolean {
    const kind = this.objects[id]!.kind;
    return kind === "scene" || kind === "motif" || GROUPS.has(kind);
  }

  /**
   * Where a row's or a column's members are moved to (docs/spec/scene.md, rule rows-and-columns):
   * the first that exists stays where it is; each next one goes a gap after the box of the one
   * before, along the row or down the column, lined up with the first by the edge align names. A
   * member that does not exist takes no space.
   */
  private placesIn(row: number): Map<number, number[]> {
    return this.keep(this.places, row, () => {
      const o = this.objects[row]!;
      const gap = this.value(row, "gap") as number;
      const align = this.value(row, "align") as string;
      const out = new Map<number, number[]>();
      // The members' boxes as they would be with no place given yet. A call may give another value for
      // them than for the members at their places.
      const given = this.given;
      this.given = null;
      this.unplaced.add(row);
      try {
        let first: number[] | null = null;
        let last: number[] | null = null;
        for (const m of o.members ?? []) {
          const b = this.box(m);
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
          const dx: number = o.kind === "row" ? last[2]! + gap - b[0]! : across(0, 2);
          const dy: number = o.kind === "row" ? across(1, 3) : last[1]! - gap - b[3]!;
          out.set(m, [dx, dy]);
          last = [b[0]! + dx, b[1]! + dy, b[2]! + dx, b[3]! + dy];
        }
      } finally {
        this.unplaced.delete(row);
        this.given = given;
      }
      return out;
    });
  }

  /** The transform from the coordinates of the body of a container to the scene's. pixel is as in
   * local. */
  toScene(container: number | null, pixel = 0): number[] {
    const steps: number[][] = [];
    for (let j = container; j !== null && this.objects[j]!.kind !== "scene"; j = this.parent(j)) steps.push(this.local(j, true, pixel));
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
    if (this.holdsShapes(id) && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind !== "motif") return this.membersWith(o, attr).flatMap((m) => this.reached(`${m}:${attr}`));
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
    if (this.holdsShapes(id)) {
      if (attr !== "pos" || o.kind !== "motif") return this.membersWith(o, attr).length > 0;
    }
    if (fromPoints(o.kind)) return attr === "x" || attr === "y" || attr === "pos";
    return attr === "pos" && this.has(id, "x") && this.has(id, "y");
  }

  /** The objects a read or a write of a target is each of: a group's or an instance's attribute
   * that is not its own is each member's, at any depth, as writeInto writes it. */
  holders(id: number, attr: string | null): number[] {
    const o = this.objects[id]!;
    if (attr === "shift" && this.has(id, "shift-x")) return [id];
    if (this.holdsShapes(id) && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind !== "motif") return this.membersWith(o, attr).flatMap((m) => this.holders(m, attr));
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
    if (!s || s.fixed) return value;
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
    if (this.holdsShapes(id) && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind !== "motif") return this.membersWith(o, attr).flatMap((m) => this.slotsOf(m, attr));
    }
    if (fromPoints(o.kind) && (attr === "x" || attr === "y") && !this.has(id, attr)) return this.slotsOf(id, "pos");
    if (attr === "pos" && !this.has(id, "pos")) {
      if (THROUGH_POINTS.has(o.kind)) return [key(id, "points")];
      if (o.kind === "bezier") return ["from", "to", "controls"].map((c) => key(id, c));
      if (CORNERS[o.kind]) return CORNERS[o.kind]!.map((c) => key(id, c));
      return [key(id, "x"), key(id, "y")];
    }
    return [key(id, attr)];
  }

  private writeInto(id: number, attr: string | null, value: unknown, changed: Set<string>): void {
    // The runtime makes no write to an entry that does not exist (docs/spec/compiled-format.md, rule
    // mtpc-exists).
    if (!this.exists(id)) return;
    const o = this.objects[id]!;
    if (attr === "shift" && this.has(id, "shift-x")) {
      const [x, y] = value as number[];
      this.writeKey(key(id, "shift-x"), x, changed);
      this.writeKey(key(id, "shift-y"), y, changed);
      return;
    }
    // A group's or an instance's attribute that is not its own is each member's (mtp-4cw5).
    if (this.holdsShapes(id) && attr !== null && !this.has(id, attr)) {
      if (attr !== "pos" || o.kind !== "motif") {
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
      const [mx, my] = this.mean(id) as number[];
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
        const [mx, my] = this.mean(id) as number[];
        const points = this.value(id, "points") as number[][];
        this.writeKey(key(id, "points"), points.map(([px, py]) => [px! + x! - mx!, py! + y! - my!]), changed);
        return;
      }
      if (o.kind === "bezier") {
        // A curve's position moves its ends and its controls together.
        const [mx, my] = this.mean(id) as number[];
        const by = ([px, py]: number[]) => [px! + x! - mx!, py! + y! - my!];
        for (const c of ["from", "to"]) this.writeKey(key(id, c), by(this.value(id, c) as number[]), changed);
        this.writeKey(key(id, "controls"), (this.value(id, "controls") as number[][]).map(by), changed);
        return;
      }
      if (CORNERS[o.kind]) {
        // A line's or triangle's position moves every end or corner together.
        const [mx, my] = this.mean(id) as number[];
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
    if (!s) throw new Error(`there is no variable or attribute ${k}`);
    if (s.fixed) return;
    const old = s.value;
    let v = this.constrain(s.type, value, old);
    // Every write is decided, free value by free value, and takes ownership whether or not it
    // changes anything (docs/spec/concurrency.md, rule write-decision).
    if (this.gate) {
      const kept = this.decide(k, v, old);
      if (kept === undefined) return;
      v = kept;
    }
    // A write that changes nothing is skipped, so nothing downstream is computed again.
    if (equal(v, old)) return;
    s.value = v;
    this.touched[s.id] = ++this.clock;
    changed.add(k);
    this.places.clear();
    this.moves.clear();
    this.boxes.clear();
    this.exactBoxes.clear();
    this.forget(k, changed);
  }

  private forget(k: string, changed: Set<string>): void {
    for (const d of this.dependents.get(k) ?? []) {
      const s = this.byKey.get(d)!;
      this.touched[s.id] = this.clock;
      if (!s.cached && changed.has(d)) continue;
      s.cached = false;
      changed.add(d);
      this.forget(d, changed);
    }
  }

  /**
   * A write brought into a type: a range clamps, an int rounds, and every number stays within
   * ±10^150. A value that breaks a strict bound, a choice or a length is not written, and old is
   * returned, so the write is still decided and takes the container from its old owner
   * (docs/spec/concurrency.md, rule write-decision).
   */
  private constrain(t: Type, value: unknown, old: unknown): unknown {
    if (value === null) return value;
    const base = this.core(t);
    // A choice type with none and with no choices left holds none alone.
    if (base === "none") return old;
    if (typeof base === "object" && "tagged" in base) return this.constrainTagged(base, value, old);
    // A writer with a target in each copy of a foreach may write a value of a union, whose kind a
    // container of one type does not hold.
    if (value instanceof Tagged) value = value.value;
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
      v = withinLimit(v);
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
    if (kind === null) {
      // A number, a bool or an object is told apart by itself, so it takes the conditions of the
      // first member that holds such a value.
      const own = t.tagged.find((x) => x !== "none" && this.isKind(value, x, this.core(x)));
      return own === undefined ? old : this.constrain(own, value, old);
    }
    const m = this.memberOfKind(t, kind);
    if (m === undefined) return value;
    const before = old instanceof Tagged && old.kind === kind ? old.value : undefined;
    const v = this.constrain(m, untag(value), before);
    if (v === undefined) return undefined;
    return v === before && before !== untag(value) ? old : new Tagged(kind!, v);
  }

  /** A value as a guard of a writer allows it for this write (docs/spec/reactivity.md, rule
   * guard-limits). */
  clamp(g: Guard, value: number, locals: Record<string, unknown> = {}): number {
    if (g.exists && this.held(g.exists) !== true) return value;
    const lim = this.evaluate(g.limit, locals) as number | null;
    if (lim === null) return value;
    return g.op === ">=" || g.op === ">" ? Math.max(value, lim) : Math.min(value, lim);
  }

  /** The value of an expression that belongs to no attribute, such as a limit or an item of a
   * canvas, with the names around it. */
  evaluate(e: Expr, locals: Record<string, unknown> = {}): unknown {
    this.evaluations++;
    return this.compiled(e[1], e)({ locals, frame: null });
  }

  /** The value of a container that belongs to no entry, such as the label of an option. */
  held(p: Attribute): unknown {
    const e = p.bound ?? p["free-from"] ?? p["const-from"];
    return e ? this.compiled(p.type, e)(TOP) : this.decode(p.type, "free" in p ? p.free : p.const);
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

  /** A value as the .mtpc writes it, read by its type (docs/spec/compiled-format.md, rule
   * mtpc-values). */
  decode(t: Type, v: unknown): unknown {
    if (v === null || v === undefined) return null;
    const c = this.core(t);
    if (c === "int") return exact.readInt(v);
    if (c === "ratio") return exact.readRatio(v);
    if (c === "color") return readColor(v as number[]);
    if (c === "complex") {
      const [re, im] = v as [number, number];
      return new Complex(re, im);
    }
    if (typeof c === "string") return v;
    if ("list" in c) return (v as unknown[]).map((x) => this.decode(c.list, x));
    if ("tagged" in c) {
      const [i, value] = v as [number, unknown];
      const m = c.tagged[i]!;
      const kind = this.kindOf(m);
      const inner = this.decode(m, value);
      return kind === null || inner === null ? inner : new Tagged(kind, inner);
    }
    if (!("object" in c)) return v;
    if (!Array.isArray(v)) return new Ref(v as number);
    // A value of an interface that is no object is written with its own type.
    return this.decode(this.doc.types[v[0] as number]!, v[1]);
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
    // An int or a ratio stays exact but where a real or a complex is expected, alone, in a list or in a
    // union.
    const f = this.compileKept(e);
    const held = this.numberHeld(t, e[1]);
    return held ? (ctx) => held(f(ctx)) : f;
  }

  /** The types that a value of a type may have: the members of a union, and any other type itself. */
  private members(t: Type): Type[] {
    const c = this.core(t);
    return typeof c === "object" && "tagged" in c ? c.tagged.map((m) => this.core(m)) : [c];
  }

  /**
   * A function that brings the numbers of a value of the type from into the way that the type t holds
   * them: an int or a ratio as a real where t holds reals, and each number as a complex where it holds
   * complexes (docs/spec/evaluation.md, rule number-types). null when the two types hold them the same
   * way.
   */
  private numberHeld(t: Type, from: Type): ((v: unknown) => unknown) | null {
    const [to, given] = [this.members(t), this.members(from)];
    const number = given.some((m) => m === "int" || m === "ratio" || m === "real");
    const own = to.includes("complex") && number ? asComplex : to.includes("real") && number ? toReal : null;
    const list = (types: Type[]) => types.find((m) => typeof m === "object" && "list" in m) as { list: Type } | undefined;
    const [toList, fromList] = [list(to), list(given)];
    const item = toList && fromList ? this.numberHeld(toList.list, fromList.list) : null;
    if (!own && !item) return null;
    const held = (v: unknown, point: boolean): unknown => {
      if (v instanceof Tagged) return item && v.kind === "list" ? new Tagged("list", held(v.value, false)) : v;
      if (Array.isArray(v)) return item && !point ? v.map(item) : v;
      return own ? own(v) : v;
    };
    // A point is held as a list of two numbers, which stay reals.
    return (v) => held(v, given.length === 1 && given[0] === "point");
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
    const o = this.doc.objects[id];
    return (attr === null ? o?.value : o?.attrs[attr])?.type;
  }

  /** Whether the values of a type are reals, or lists of them at any depth. */
  private holdsReals(t: Type): boolean {
    const c = this.core(t);
    return c === "real" || (typeof c === "object" && "list" in c && this.holdsReals(c.list));
  }

  /** Whether a type is a number type, or holds it in a list or in a union, at any depth. */
  private holdsNumber(t: Type, kind: "real" | "complex"): boolean {
    const c = this.core(t);
    if (typeof c !== "object") return c === kind;
    return "list" in c ? this.holdsNumber(c.list, kind) : "tagged" in c && c.tagged.some((m) => this.holdsNumber(m, kind));
  }

  /** Whether a type holds objects, or lists of them or functions that evaluate to one, at any depth. */
  private holdsObject(t: Type): boolean {
    if (typeof t !== "object") return false;
    if ("union" in t) return t.union.some((m) => this.holdsObject(m));
    if ("tagged" in t) return t.tagged.some((m) => this.holdsObject(m));
    if ("refine" in t) return this.holdsObject(t.refine);
    if ("func" in t) return this.holdsObject(t.result);
    return "list" in t ? this.holdsObject(t.list) : "object" in t;
  }

  /** A value with each font in it read as its parts. */
  private fontsRead(v: unknown): unknown {
    if (Array.isArray(v)) return v.map((x) => this.fontsRead(x));
    const parts = ["family", "style", "weight", "size"];
    if (v instanceof Ref && this.objects[v.id]!.kind === "font") return new FontParts(parts.map((p) => this.value(v.id, p)));
    if (v instanceof Rec && v.classes.includes("font")) return new FontParts(parts.map((p) => v.read[p]!()));
    return v;
  }

  /** Whether the values of a type are ints or ratios, or lists of them. */
  private allExact(t: Type): boolean {
    return this.isExact(t) || this.isExactList(t);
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
    const [form, t, ...parts] = e;
    switch (form) {
      case "value": {
        const v = this.decode(t, parts[0]);
        return () => v;
      }
      case "if": {
        const c = this.compile(parts[0] as Expr);
        const [a, b] = (parts.slice(1) as Expr[]).map((p) => this.compileExact(p)) as [Compiled, Compiled];
        return (ctx) => (c(ctx) ? a(ctx) : b(ctx));
      }
      case "let":
        return this.compileLet(parts, this.compileExact(parts[1] as Expr));
      case "check": {
        const inner = this.compileExact(parts[0] as Expr);
        return (ctx) => {
          const v = inner(ctx);
          return v === null || this.meetsConditions(t, v) ? v : null;
        };
      }
      case "wrap": {
        const inner = this.compileExact(parts[0] as Expr);
        const [lo, hi] = this.interval(t);
        return (ctx) => {
          const v = inner(ctx) as Exact | null;
          return v === null ? null : exact.wrap(v, lo, hi);
        };
      }
      case "call": {
        if (typeof parts[0] !== "string") break;
        const f = this.compileExactBuiltin([parts[0], ...(parts[1] as Expr[])], parts[2] as object);
        if (f) return f;
      }
    }
    const raw = this.compileRaw(e);
    return (ctx) => toExact(raw(ctx));
  }

  /** The ends of the interval of a modular type. */
  private interval(t: Type): [number, number] {
    const [, lo, hi] = this.constraints(t).find(([op]) => op === "wrap")! as [string, number, number];
    return [lo, hi];
  }

  /** A call of an arithmetic built-in on ints and ratios, worked out exactly, and null for any other
   * call. */
  private compileExactBuiltin(parts: unknown[], named: object): Compiled | null {
    if (Object.keys(named).length > 0) return null;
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
      "next-seed": ([s]) => nextSeed(s as number | bigint),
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
    const [form, t, ...parts] = e;
    switch (form) {
      case "value": {
        const v = this.decode(t, parts[0]);
        return () => v;
      }
      case "list": {
        // Each item is held by the item type, so an int in a list of reals is a real.
        const items = (parts as Expr[]).map((p) => this.compileFor(this.itemType(t), p));
        return (ctx) => items.map((f) => f(ctx));
      }
      case "point": {
        const [x, y] = (parts as Expr[]).map((p) => this.compile(p)) as [Compiled, Compiled];
        // A point with a coordinate that is none is none (rule none-propagates).
        return (ctx) => {
          const xy = [x(ctx), y(ctx)];
          return xy.includes(null) ? null : xy;
        };
      }
      case "text":
        return this.compileFormat(parts[0] as unknown[]);
      case "read": {
        const [id, attr] = parts as [number, string | null];
        const held = this.declaredType(id, attr);
        const fit = held === undefined ? null : this.fitter(t, held);
        if (fit) return (ctx) => fit(this.read(id, attr, ctx.frame));
        return (ctx) => this.read(id, attr, ctx.frame);
      }
      case "object": {
        const id = parts[0] as number;
        const ref = new Ref(id);
        return () => (this.exists(id) ? ref : null);
      }
      case "is": {
        // An int or a ratio stays exact, since conditions on it are compared exactly.
        const inner = this.compileKept(parts[0] as Expr);
        const [from, wanted] = [(parts[0] as Expr)[1], parts[1] as Type];
        return (ctx) => this.isIn(inner(ctx), from, wanted);
      }
      case "wrap": {
        const inner = this.compile(parts[0] as Expr);
        const [lo, hi] = this.interval(t);
        return (ctx) => {
          const v = inner(ctx);
          return v === null ? null : wrapInto(v as number, lo, hi);
        };
      }
      case "check": {
        const inner = this.compileFor(t, parts[0] as Expr);
        const c = this.core(t);
        // A value of a union meets the conditions of the member that it is in.
        const union = typeof c === "object" && "tagged" in c;
        const from = (parts[0] as Expr)[1];
        return (ctx) => {
          const v = inner(ctx);
          return v === null || (union ? this.isIn(v, from, t) : this.meetsConditions(t, v)) ? v : null;
        };
      }
      case "local": {
        const name = parts[0] as string;
        const held = this.localTypes.get(name);
        const fit = held === undefined ? null : this.fitter(t, held);
        if (fit) return (ctx) => fit(ctx.locals[name]);
        return (ctx) => ctx.locals[name];
      }
      case "function": {
        const f = parts[0] as string | number;
        const value = typeof f === "number" ? () => this.functionValue(f) : () => this.builtinValue(f, t);
        return value;
      }
      case "fn": {
        const params = parts[0] as Param[];
        for (const p of params) this.localTypes.set(p.name, p.type);
        const ft = this.core(t);
        const body = parts[1] as Expr;
        const run = this.compileFor(typeof ft === "object" && "func" in ft ? ft.result : body[1], body);
        return (ctx) => (args: unknown[], frame: Place) => this.enter(params, args, { locals: ctx.locals, frame }, run);
      }
      case "call":
        return this.compileCall(t, parts[0] as string | number | Expr, parts[1] as Expr[], parts[2] as Record<string, Expr>);
      case "part":
        return this.compilePart(parts);
      case "spread": {
        const whole = this.compile(parts[0] as Expr);
        const attr = parts[1] as string;
        return (ctx) => {
          const g = whole(ctx) as Ref | null;
          return g === null ? null : this.spread(g.id, attr, ctx.frame);
        };
      }
      case "rec": {
        const attrs = Object.entries(parts[1] as Record<string, Attribute>).map(([k, p]) => {
          const v = p.bound ? this.compileFor(p.type, p.bound) : () => this.held(p);
          return [k, v, p.bound !== undefined] as const;
        });
        const types = Object.fromEntries(Object.entries(parts[1] as Record<string, Attribute>).map(([k, p]) => [k, p.type]));
        return (ctx) =>
          new Rec(
            parts[0] as string[],
            Object.fromEntries(
              attrs.map(([k, f, bound]) => {
                if (bound) return [k, () => f(ctx)];
                const v = f(ctx);
                return [k, () => v];
              }),
            ),
            types,
          );
      }
      case "if": {
        const c = this.compile(parts[0] as Expr);
        const [a, b] = (parts.slice(1) as Expr[]).map((p) => this.compileFor(t, p)) as [Compiled, Compiled];
        return (ctx) => (c(ctx) ? a(ctx) : b(ctx));
      }
      case "or?": {
        const [x, d] = (parts as Expr[]).map((p) => this.compileFor(t, p)) as [Compiled, Compiled];
        return (ctx) => x(ctx) ?? d(ctx);
      }
      case "let":
        for (const [n, x] of parts[0] as [string, Expr][]) this.localTypes.set(n, x[1]);
        return this.compileLet(parts, this.compileFor(t, parts[1] as Expr));
      case "random":
        return this.compileRandom(parts);
      case "move":
      case "with-lag":
        return (ctx) => new Movement(form, parts[0] as MoveParts, ctx.locals);
      default:
        throw new Error(`unknown expression ${form}`);
    }
  }

  /** A random value (docs/spec/evaluation.md, rule random-values). */
  private compileRandom(parts: unknown[]): Compiled {
    const [name, written, [id, attr], exprs, around] = parts as [string, number, Target, Expr[], Expr[]];
    const args = exprs.map((p) => this.compileKept(p));
    const parameters = around.map((p) => [this.compileKept(p), p[1]] as const);
    return (ctx) => {
      const seed = this.value(id, attr) as number | bigint;
      const vs = args.map((f) => f(ctx));
      if (vs.includes(null)) return null;
      let site = written;
      if (parameters.length > 0) {
        const numbers: number[] = [];
        for (const [f, t] of parameters) this.addNumbers(f(ctx), t, numbers);
        site = siteFor(written, numbers);
      }
      if (name === "shuffled") return shuffle(vs[0] as unknown[], seed, site);
      if (name === "choice") {
        const xs = vs[0] as unknown[];
        return xs.length > 0 ? xs[Number(part(xs.length, seed, site))] : null;
      }
      const [lo, hi] = vs.length > 0 ? vs : [0, 1];
      if (name === "rand-int") {
        const [a, b] = [BigInt(lo as number | bigint), BigInt(hi as number | bigint)];
        return a > b ? null : exact.int(a + part(b - a + 1n, seed, site));
      }
      const [a, b] = [toReal(lo) as number, toReal(hi) as number];
      return a > b ? null : within(a, b, seed, site);
    };
  }

  /** Adds the whole numbers that stand for a value of a type in the hash of a random call
   * (docs/spec/evaluation.md, rule random-argument-numbers). */
  private addNumbers(v: unknown, t: Type, out: number[]): void {
    const c = this.core(t);
    if (v === null) out.push(0);
    else if (v instanceof Tagged) {
      const member = typeof c === "object" && "tagged" in c ? this.memberOfKind(c, v.kind) : undefined;
      this.addNumbers(v.value, member ?? v.kind, out);
    } else if (typeof v === "boolean") out.push(1, v ? 1 : 0);
    else if (typeof v === "number" || isBig(v)) {
      out.push(2);
      addBits(toReal(v) as number, out);
    } else if (v instanceof Complex) {
      out.push(v.im === 0 ? 2 : 3);
      addBits(v.re, out);
      if (v.im !== 0) addBits(v.im, out);
    } else if (typeof v === "string") {
      // A value of an interface may be a color, which its text tells.
      if (c === "color" || (c !== "string" && isColorText(v))) {
        out.push(6);
        for (const x of [...channels(light(v)), ...channels(dark(v))]) addBits(x, out);
      } else {
        const text = [...v];
        out.push(4, text.length);
        for (const x of text) out.push(x.codePointAt(0)!);
      }
    } else if (Array.isArray(v)) {
      // A point is the list of its x and its y.
      const item: Type = typeof c === "object" && "list" in c ? c.list : "real";
      out.push(5, v.length);
      for (const x of v) this.addNumbers(x, item, out);
    } else {
      const font = this.fontsRead(v);
      if (font instanceof FontParts) {
        out.push(7);
        for (const x of font.parts) this.addNumbers(x, "string", out);
      } else if (v instanceof Ref) out.push(8, v.id);
      else if (v instanceof Rec) {
        const attrs = Object.entries(v.read);
        out.push(9, attrs.length);
        for (const [name, read] of attrs) {
          this.addNumbers(name, "string", out);
          this.addNumbers(read(), v.types[name]!, out);
        }
      } else throw new Error("a random call depends on a value that has no numbers");
    }
  }

  private compileCall(t: Type, f: string | number | Expr, exprs: Expr[], named: Record<string, Expr>): Compiled {
    if (typeof f === "string") return this.compileNamed(t, f, exprs, named);
    if (typeof f === "number") {
      const params = this.doc.functions[f]!.params;
      const args = exprs.map((p, i) => this.compileFor(params[i]!.type, p));
      return (ctx) => this.call(f, args.map((a) => a(ctx)), ctx.frame);
    }
    const called = this.compile(f);
    const type = this.core(f[1]);
    const params = typeof type === "object" && "func" in type ? type.func : [];
    const args = exprs.map((p, i) => this.compileFor(params[i] ?? p[1], p));
    return (ctx) => (called(ctx) as FnValue)(args.map((a) => a(ctx)), ctx.frame);
  }

  /** A call of a built-in function, with its named arguments after the others. */
  private compileNamed(t: Type, name: string, exprs: Expr[], named: Record<string, Expr>): Compiled {
    if (BOX_POINTS.has(name)) {
      const shape = this.compile(exprs[0]!);
      const gap = exprs[1] ? this.compile(exprs[1]) : () => 0;
      return (ctx) => {
        const [ref, by] = [shape(ctx) as Ref | null, gap(ctx) as number | null];
        return ref === null || by === null ? null : this.boxPoint(ref.id, name, by, ctx.frame);
      };
    }
    if (name === "fmt") {
      const spec = exprs[1] ? this.compile(exprs[1]) : () => "";
      const v = this.compileKept(exprs[0]!);
      const vt = exprs[0]![1];
      return (ctx) => {
        const [x, s] = [v(ctx), spec(ctx) as string | null];
        if (x === null || s === null) return null;
        return s ? show(x, this.core(vt), s) : literal(x, vt, (c) => this.core(c));
      };
    }
    if (name === "concat") {
      const args = exprs.map((x) => this.compile(x));
      return (ctx) => {
        const vs = args.map((a) => untag(a(ctx)));
        return vs.includes(null) ? null : vs.join("");
      };
    }
    if (name === "steps") {
      const count = this.compile(exprs[0]!);
      const at = named.at ? this.compileKept(named.at) : () => 1;
      return (ctx) => stepsEase(count(ctx) as number, at(ctx) as Exact);
    }
    if (name === "range") {
      const by = "num" in named ? "num" : "gap";
      const step: Expr = named[by] ?? ["value", "int", 1];
      return this.compileBuiltin(t, [name, exprs[0]!, exprs[1]!, ["value", "string", by], step]);
    }
    if (named.key) return this.compileBuiltin(t, [name === "distinct" ? name : `${name}-by`, ...exprs, named.key]);
    return this.compileBuiltin(t, [name, ...exprs, ...Object.values(named)]);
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
      if (w === null || i === null) return null;
      if (typeof i === "string") return this.partOf(w, i, ctx.frame);
      const items = w instanceof Ref ? this.membersOf(w.id) : (w as unknown[]);
      return items.at(i as number) ?? null;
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
        return op === "wrap" || holds(op, v, x);
      }) &&
      (typeof c !== "object" || !("list" in c) || (v as unknown[]).every((x) => this.meetsConditions(c.list, x)))
    );
  }

  /** (is X T) worked out while drawing: whether a value of an expression of the type from is in the
   * type t (docs/spec/types.md, rule membership). */
  private isIn(v: unknown, from: Type, t: Type): boolean {
    if (v === null) return this.mayBeNone(t);
    const c = this.core(t);
    if (typeof c === "object" && "tagged" in c) return c.tagged.some((m) => m !== "none" && this.isIn(v, from, m));
    if (!this.isKind(v, from, c)) return false;
    if (typeof c === "object" && "list" in c) {
      const items = (v instanceof Tagged ? v.value : v) as unknown[];
      const f = this.core(from);
      const lists = typeof f === "object" ? ("list" in f ? [f.list] : "tagged" in f ? f.tagged.flatMap((m) => this.listItem(m)) : []) : [];
      const item: Type = lists.length === 1 ? lists[0]! : { tagged: lists };
      if (!items.every((x) => this.isIn(x, item, c.list))) return false;
    }
    return this.meetsConditions(t, v);
  }

  private listItem(t: Type): Type[] {
    const c = this.core(t);
    return typeof c === "object" && "list" in c ? [c.list] : [];
  }

  /** Whether a value is of the kind that a type without conditions holds. */
  private isKind(v: unknown, from: Type, c: Type): boolean {
    // A string, a color, a point or a list in a union is held as a Tagged value, with its kind, and
    // one of any other type has the kind of that type.
    const kind = v instanceof Tagged ? v.kind : this.kindOf(from);
    const x = v instanceof Tagged ? v.value : v;
    if (typeof c === "object") {
      if ("list" in c) return Array.isArray(x) && kind !== "point";
      if ("func" in c) return typeof x === "function";
      if (!("object" in c)) return false;
      if (x instanceof Ref) return this.objects[x.id]!.classes.includes(c.object);
      return (x instanceof Rec && x.classes.includes(c.object)) || (x instanceof Movement && x.parts.classes.includes(c.object));
    }
    const number = typeof x === "number" || isBig(x);
    switch (c) {
      case "bool":
        return typeof x === "boolean";
      case "int":
        return Number.isInteger(x) || typeof x === "bigint";
      case "ratio":
        // Each binary64 number is a fraction, so every real is in ratio, as the compiler has it.
        return number;
      case "real":
        return number;
      case "complex":
        return number || x instanceof Complex;
      case "string":
        return typeof x === "string" && kind !== "color";
      case "color":
        return typeof x === "string" && kind === "color";
      case "point":
        return isPoint(x) && kind !== "list";
      default:
        return false;
    }
  }

  private compileBuiltin(t: Type, parts: unknown[]): Compiled {
    const name = parts[0] as string;
    const exprs = parts.slice(1) as Expr[];
    const areExact = exprs.map((x) => this.isExact(x[1]));
    const numbers = exprs.every((x) => NUMBERS.has(this.core(x[1]) as string));
    // Two ints or ratios are compared exactly, and so are an int or a ratio and a real, but for = and !=,
    // which first convert it to a real (docs/spec/builtins.md, rule operators, and docs/spec/evaluation.md,
    // rule equality-by-content).
    if (name in COMPARE && exprs.length === 2 && (areExact.every(Boolean) || (numbers && areExact.some(Boolean) && name !== "=" && name !== "!="))) {
      const [fa, fb] = exprs.map((x) => this.compileKept(x)) as [Compiled, Compiled];
      const holds = COMPARE[name]!;
      return (ctx) => {
        const [a, b] = [fa(ctx), fb(ctx)] as [Exact | null, Exact | null];
        if (a === null || b === null) return name === "=" ? a === b : name === "!=" ? a !== b : null;
        return holds(exact.compare(a, b));
      };
    }
    const special = this.compileExactCall(name, t, exprs);
    if (special) return special;
    const args = this.compileArgs(name, t, exprs);
    // Fonts are compared by their parts, which the runtime reads.
    const objects = exprs.some((x) => this.holdsObject(x[1]));
    const same = objects ? (a: unknown, b: unknown) => equal(this.fontsRead(a), this.fontsRead(b)) : equal;
    if (objects && (name === "=" || name === "!=")) {
      const [fa, fb] = args as [Compiled, Compiled];
      return (ctx) => same(fa(ctx), fb(ctx)) === (name === "=");
    }
    if (COLLECTIONS.has(name) || name === "somes" || LISTS.has(name)) {
      const f = LISTS.has(name) ? this.compileList(name, args, same) : this.compileCollection(name, args, same);
      // A list of reals joined with one of ints, say, has items of both, each held as a real.
      const mixed = this.holdsReals(t) && exprs.some((p) => this.isExactList(p[1]));
      // The sum of no complex numbers is a complex too.
      if (name === "sum" && this.core(t) === "complex") return (ctx) => asComplex(f(ctx));
      return mixed ? (ctx) => asReals(f(ctx)) : f;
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
    const plain = numbers;
    if (plain && exprs.length > 2 && (name === "+" || name === "-" || name === "*")) {
      // More than two plain numbers: the exact result, rounded once and clamped once, as the
      // compiler folds it (docs/spec/evaluation.md, rule correctly-rounded-reals).
      return (ctx) => {
        const vs = args.map((f) => f(ctx) as number | null);
        if (vs.includes(null)) return null;
        const w = limit(exactly(name, vs as number[]));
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

  /** A call whose arguments are all ints and ratios, or lists of them, and whose result is no int and no
   * ratio, worked out from their exact values. null for any other call. */
  private compileExactCall(name: string, t: Type, exprs: Expr[]): Compiled | null {
    // The step of a range is its last argument, after the name gap or num.
    const given = name === "range" ? [exprs[0]!, exprs[1]!, exprs[3]!] : exprs;
    if (!given.every((x) => this.allExact(x[1]))) return null;
    const args = given.map((x) => this.compileKept(x));
    const call = (f: (vs: unknown[]) => unknown): Compiled => {
      return (ctx) => {
        const vs = args.map((a) => a(ctx));
        return vs.includes(null) ? null : f(vs);
      };
    };
    if (name === "^") {
      return call(([a, b]) => {
        const [x, y] = [exact.parts(a as Exact), exact.parts(b as Exact)];
        const v = powerOfFractions(x, y);
        return v === null ? null : limit(v);
      });
    }
    const each: Record<string, (xs: Exact[]) => Exact> = { "+": exact.add, "-": exact.subtract, "*": exact.multiply };
    const item = each[name];
    if (item && given.some((x) => this.isExactList(x[1]))) {
      return call((vs) => {
        const list = vs.find((v) => Array.isArray(v)) as unknown[];
        return list.map((_, i) => item(vs.map((v) => (Array.isArray(v) ? v[i] : v) as Exact)));
      });
    }
    if (name === "range" && given.every((x) => this.core(x[1]) === "int")) {
      const held = this.holdsReals(t) ? asReals : (v: unknown) => v;
      if (exprs[2]![2] === "gap") {
        return call(([lo, hi, gap]) => (gap === 0 ? null : held(exact.range(lo as Exact, hi as Exact, gap as Exact, RANGE_LIMIT))));
      }
      return call(([lo, hi, n]) => {
        const [count, from] = [toReal(n) as number, lo as Exact];
        if (count < 0 || count > RANGE_LIMIT) return null;
        if (count === 1) return held([from]);
        const whole = exact.subtract([hi as Exact, from]);
        return held(Array.from({ length: count }, (_, k) => exact.add([from, exact.divide(exact.multiply([whole, k]), count - 1)])));
      });
    }
    return null;
  }

  /**
   * An argument of a built-in, as the function takes it. = and the functions that compare with an item of
   * a list keep ints and ratios exact, unless a real or a complex is among what they compare, and an int
   * or a ratio is then a real (docs/spec/evaluation.md, rule equality-by-content). A function that gives an
   * argument back keeps it exact too, and every other one takes reals.
   */
  private compileArg(name: string, exprs: Expr[], p: Expr): Compiled {
    if (name === "repeated") return this.compileKept(p);
    const compares = name === "=" || name === "!=" || name === "has?" || name === "index";
    if (compares && !exprs.some((x) => this.holdsNumber(x[1], "real") || this.holdsNumber(x[1], "complex"))) return this.compileKept(p);
    const f = this.compile(p);
    const reals = compares || ["+", "-", "*", "min", "max", "lerp"].includes(name);
    return reals && this.isExactList(p[1]) ? (ctx) => asReals(f(ctx)) : f;
  }

  /**
   * The arguments of a built-in, where one of them or the result holds Tagged values. = and !=
   * compare a value of a tagged union with the kind of each side, so a string is never equal to a
   * color. A list function keeps the kinds of the items that it gives back. Every other built-in
   * takes its arguments without their kinds.
   */
  private compileArgs(name: string, t: Type, exprs: Expr[]): Compiled[] {
    const tagged = exprs.find((x) => this.holdsTags(x[1]));
    const functions = exprs.some((x) => this.functionType(x[1])?.func.some((p) => this.holdsTags(p)));
    if (tagged === undefined && !functions && !this.holdsTags(t)) return exprs.map((p) => this.compileArg(name, exprs, p));
    const lists = COLLECTIONS.has(name) || name === "somes" || LISTS.has(name);
    return exprs.map((p, i) => {
      const f = this.compileArg(name, exprs, p);
      let fit: ((v: unknown) => unknown) | null = null;
      if ((name === "=" || name === "!=") && tagged !== undefined) fit = this.fitter(tagged[1], p[1]);
      else if (this.functionType(p[1])) fit = this.functionFitter(name, exprs, p[1]);
      else if (lists) {
        const to = this.listArgument(name, t, exprs, i);
        fit = to === null ? null : this.fitter(to, p[1]);
      } else if (this.holdsTags(p[1])) fit = untag;
      return fit ? (ctx: Ctx) => fit(f(ctx)) : f;
    });
  }

  private functionType(t: Type): { func: Type[]; result: Type } | null {
    const c = this.core(t);
    return typeof c === "object" && "func" in c ? c : null;
  }

  /** The type whose kinds the values of an argument of a list function have, or null for those of the
   * argument itself. */
  private listArgument(name: string, t: Type, exprs: Expr[], i: number): Type | null {
    if (name === "has?" || name === "index") {
      // The items and what is looked for are compared with the kinds of the one that is a union.
      const item = this.itemType(exprs[0]![1]);
      const one = this.holdsTags(item) ? item : exprs[1]![1];
      return i === 0 ? { list: one } : one;
    }
    if (name === "repeated") return i === 0 ? this.itemType(t) : null;
    if (name === "flattened") return { list: t };
    if (name === "reduce") return i === 1 ? t : null;
    // One of the items is the value.
    if (name === "first" || name === "min-by" || name === "max-by") return this.holdsTags(t) ? { list: t } : null;
    // The value is a list of items, but for map and the functions that count or test the items.
    return name !== "map" && this.itemType(t) !== t ? t : null;
  }

  /** A function that a list function calls takes each item with the kinds of its own parameter. */
  private functionFitter(name: string, exprs: Expr[], type: Type): ((f: unknown) => unknown) | null {
    const item = this.itemType(exprs[0]![1]);
    const given = name === "reduce" ? [exprs[1]![1], item] : [item];
    const fits = this.functionType(type)!.func.map((p, k) => (given[k] === undefined ? null : this.fitter(p, given[k]!)));
    if (!fits.some(Boolean)) return null;
    return (f) => (args: unknown[], frame: Place) => (f as FnValue)(args.map((x, k) => (fits[k] ? fits[k]!(x) : x)), frame);
  }

  /** The list functions of docs/spec/builtins.md whose arguments are not all functions. */
  private compileList(name: string, args: Compiled[], same: typeof equal): Compiled {
    return (ctx) => {
      const vs = args.map((f) => f(ctx));
      // Rule none-propagates (docs/spec/evaluation.md).
      if (vs.includes(null)) return null;
      switch (name) {
        case "first": {
          const f = vs[1] as FnValue;
          return this.items(vs[0]).find((x) => f([x], ctx.frame)) ?? null;
        }
        case "index": {
          const k = this.items(vs[0]).findIndex((x) => same(x, vs[1]));
          return k < 0 ? null : k;
        }
        case "has?":
          return this.items(vs[0]).some((x) => same(x, vs[1]));
        case "joined":
          return vs.flatMap((xs) => this.items(xs));
        case "flattened":
          return this.items(vs[0]).flatMap((xs) => (xs === null ? [] : this.items(xs)));
        case "slice": {
          const items = this.items(vs[0]);
          // A negative index counts back from the end, and an index past an end is that end.
          const at = (i: number) => Math.max(0, Math.min(items.length, i < 0 ? i + items.length : i));
          return items.slice(at(vs[1] as number), Math.max(at(vs[1] as number), at(vs[2] as number)));
        }
        case "repeated":
          return Array.from({ length: vs[1] as number }, () => vs[0]);
        default:
          throw new Error(`unknown list function ${name}`);
      }
    };
  }

  private compileCollection(name: string, args: Compiled[], same: typeof equal): Compiled {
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
        case "sorted": {
          const keys = items.map((x) => call(x) as Exact);
          return items.map((x, i) => [x, keys[i]!] as const).sort((a, b) => exact.compare(a[1], b[1])).map(([x]) => x);
        }
        case "reversed":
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
          let bestKey: Exact = 0;
          for (const x of items) {
            const k = call(x) as Exact;
            if (best === null || exact.compare(k, bestKey) === (name === "min-by" ? -1 : 1)) [best, bestKey] = [x, k];
          }
          return best;
        }
        case "distinct": {
          // Each item whose key equals no key of an item before it, in order.
          const keys: unknown[] = [];
          const out: unknown[] = [];
          for (const x of items) {
            const k = vs.length === 1 ? x : call(x);
            if (keys.some((y) => same(y, k))) continue;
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
    if (v instanceof Ref) return this.membersOf(v.id);
    return v as unknown[];
  }

  // Functions ---------------------------------------------------------------------------

  private functionValue(fid: number): FnValue {
    return (this.fnValues[fid] ??= (args, frame) => this.call(fid, args, frame));
  }

  /** A built-in function as a value of a function type: a call of it with the arguments. */
  private builtinValue(name: string, t: Type): FnValue {
    let byName = this.builtinValues.get(t);
    if (!byName) this.builtinValues.set(t, (byName = new Map()));
    let f = byName.get(name);
    if (!f) {
      const type = this.core(t) as { func: Type[]; result: Type };
      const params = type.func.map((p, i) => ({ name: `arg${i}`, type: p }));
      const run = this.compileCall(type.result, name, params.map((p): Expr => ["local", p.type, p.name]), {});
      f = (args, frame) => this.enter(params, args, { locals: {}, frame }, (ctx) => run(ctx));
      byName.set(name, f);
    }
    return f;
  }

  /** Runs a body with its parameters. A parameter that does not accept none makes the call none
   * (docs/spec/evaluation.md, rule none-propagates). */
  private enter(params: Param[], args: unknown[], ctx: Ctx, body: Compiled): unknown {
    const locals: Record<string, unknown> = { ...ctx.locals };
    for (let i = 0; i < params.length; i++) {
      const p = params[i]!;
      if (args[i] === null && !this.mayBeNone(p.type)) return null;
      locals[p.name] = args[i];
    }
    return body({ locals, frame: ctx.frame });
  }

  // A function whose value follows only from its arguments is called once for each list of them.
  private call(fid: number, args: unknown[], frame: Place): unknown {
    const run = () => this.enter(this.doc.functions[fid]!.params, args, { locals: {}, frame }, this.functions[fid]!);
    const k = this.pureFns()[fid] ? argsKey(args) : null;
    if (k === null) return this.callsItself(fid) ? this.callOnce(fid, args, frame, run) : run();
    let memo = this.memos[fid];
    if (!memo) memo = this.memos[fid] = new Map();
    if (memo.has(k)) return memo.get(k);
    const v = run();
    if (memo.size >= MEMO_SIZE) memo.clear();
    memo.set(k, v);
    return v;
  }

  /**
   * The value of a call of a function that calls itself, kept with what it read until the outermost such
   * call ends. Without this, a function that calls itself twice in each step needs a time, and a list
   * of what it read, that double with each step. Nothing is written while an expression is evaluated,
   * so a kept value is never old.
   */
  private callOnce(fid: number, args: unknown[], frame: Place, run: () => unknown): unknown {
    const given = this.given;
    if (given === null) {
      this.given = new Given();
      try {
        return run();
      } finally {
        this.given = null;
      }
    }
    if (given.started < CALLS_BEFORE_KEEPING) {
      given.started++;
      return run();
    }
    let k = `${fid} ${frame} `;
    for (const a of args) k += given.part(a);
    const known = given.calls.has(k);
    if (!known && given.calls.size >= CALLS_KEPT) given.calls.clear();
    const v = this.keep(given.calls, k, () => {
      const out = run();
      // Two calls in one step read the same containers, so in a long list each is counted once.
      const reads = this.reading!;
      if (reads.length > LONG_READS) {
        const once = new Set(reads);
        reads.length = 0;
        for (const s of once) reads.push(s);
      }
      return out;
    });
    if (!known && holdsNewObject(v)) given.calls.delete(k);
    return v;
  }

  /** Whether a function is named in its body, or in that of a function named there, at any depth. */
  private callsItself(fid: number): boolean {
    let found = this.recursive[fid];
    if (found === undefined) {
      const seen = new Set<number>();
      const left = [fid];
      while (left.length > 0) {
        for (const f of functionsIn(this.doc.functions[left.pop()!]!.body)) {
          if (!seen.has(f)) left.push(f);
          seen.add(f);
        }
      }
      found = this.recursive[fid] = seen.has(fid);
    }
    return found;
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
    const [form, t, ...parts] = e;
    const all = (xs: unknown[]) => xs.every((x) => this.pureExpr(x as Expr, calls));
    switch (form) {
      case "value": {
        // A value that holds an object is compared by the identity of the object, which is kept.
        return t !== undefined;
      }
      case "local":
        return true;
      case "function":
        if (typeof parts[0] === "number") calls.push(parts[0]);
        return true;
      case "list":
      case "point":
      case "if":
      case "or?":
        return all(parts);
      case "call":
        if (Array.isArray(parts[0]) || BOX_POINTS.has(parts[0] as string)) return false;
        if (typeof parts[0] === "number") calls.push(parts[0]);
        return all(parts[1] as unknown[]) && all(Object.values(parts[2] as object));
      case "text":
        return (parts[0] as unknown[]).every((p) => typeof p === "string" || this.pureExpr((p as [Expr, string])[0], calls));
      case "wrap":
      case "check":
        return this.pureExpr(parts[0] as Expr, calls);
      case "fn":
        return this.pureExpr(parts[1] as Expr, calls);
      case "let":
        return (parts[0] as [string, Expr][]).every(([, x]) => this.pureExpr(x, calls)) && this.pureExpr(parts[1] as Expr, calls);
      case "part": {
        // A part of a point, a list, a string or a color is the value's own; of a shape, the
        // model's.
        const whole = parts[0] as Expr;
        const c = this.core(whole[1]);
        const own = typeof c === "string" ? ["point", "complex", "string", "color"].includes(c) : "list" in c;
        return own && this.pureExpr(whole, calls) && (typeof parts[1] === "string" || this.pureExpr(parts[1] as Expr, calls));
      }
      case "read": {
        const [id, attr] = parts as [number, string | null];
        const p = attr === null ? this.objects[id]!.value : undefined;
        return p !== undefined && "const" in p && !this.isPlaced(p.type) && !this.mayVanish(id);
      }
      default:
        return false;
    }
  }

  // Reads and frames --------------------------------------------------------------------

  /** Where an attribute of an entry, or the value of a variable, is written (see Place). An
   * attribute of the frame of a shape is written in the coordinates of what holds the shape, and so
   * are the x and the y of a shape declared with a motif but for its frame. Whether a shape exists is
   * worked out before its frame, which only a shape that exists has. */
  private placeOf(id: number, attr: string | null): Place {
    const { kind, parent } = this.objects[id]!;
    if (attr === null || FRAME.has(attr) || attr === "shift" || attr === "exists") return parent === null ? null : -1 - parent;
    if (kind === "motif" && !["x", "y", "pos"].includes(attr)) return -1 - id;
    return id;
  }

  /** The point, or the list of points, that a container is or is a coordinate of. */
  pointOf(id: number, attr: string | null): { whole: string | null; axis: 0 | 1 | null } | null {
    const { kind } = this.objects[id]!;
    if (kind === "canvas" || attr === "shift" || (attr !== null && FRAME.has(attr))) return null;
    if (attr === "pos") return { whole: "pos", axis: null };
    if (attr === "x" || attr === "y") return this.takes(id, "pos") && !GROUPS.has(kind) ? { whole: "pos", axis: attr === "x" ? 0 : 1 } : null;
    const item = itemOf(attr);
    const t = this.typeOf(id, attr);
    if (t !== undefined && this.isPlaced(t)) return { whole: attr, axis: null };
    if (item === null) return null;
    const [held, keys] = item;
    const last = keys.at(-1);
    const whole = withIndices(held, keys.slice(0, -1));
    const point = this.typeOf(id, whole);
    if (typeof last !== "number" || point === undefined || this.core(point) !== "point") return null;
    return { whole, axis: ((last + 2) % 2) as 0 | 1 };
  }

  /** How a writer writes a container, or null when it writes the value as it is. */
  placing(id: number, attr: string | null): Placing | null {
    const point = this.pointOf(id, attr);
    if (point === null) return null;
    const steps = this.steps(this.placeOf(id, itemOf(point.whole)?.[0] ?? point.whole), false);
    // One pixel has no size outside a fixed-size group, so a write there is in the units of the group.
    if (steps.some(([name]) => name.startsWith("pixels"))) return null;
    const around = steps.flatMap(([, step]) => step());
    const out = partsOf(around);
    if (out.length === 0) return null;
    const lost = around.some((s) => s.scale[0] === 0 || s.scale[1] === 0);
    const back = lost ? null : partsOf(around.reverse().map((s) => ({ ...s, undone: true })));
    return { ...point, turned: out.some((p) => p.by === "turn"), out, back };
  }

  /** The value of a container as a writer reads it. */
  outside(id: number, attr: string | null, p = this.placing(id, attr)): unknown {
    if (p === null) return this.value(id, attr);
    if (p.axis === null) return movedBy(p.out, this.value(id, attr));
    const point = untag(this.value(id, p.whole));
    return isPoint(point) ? movedBy(p.out, point as unknown as number[])[p.axis]! : null;
  }

  /** What a write of a value by a writer stores: each target with the value for it. Nothing when a
   * frame with a scale of 0 cannot be undone. */
  inside(id: number, attr: string | null, v: unknown, p = this.placing(id, attr)): [Target, unknown][] {
    if (p === null || v === null) return [[[id, attr], v]];
    if (p.back === null) return [];
    if (p.axis === null) return [[[id, attr], movedBy(p.back, v)]];
    const at = toReal(v as Exact);
    if (typeof at !== "number") return [[[id, attr], v]];
    if (!p.turned) return [[[id, attr], movedBy(p.back, p.axis === 0 ? [at, 0] : [0, at])[p.axis]!]];
    // The other coordinate, as the writer reads it, stays as it is.
    const now = untag(this.value(id, p.whole));
    if (!isPoint(now)) return [];
    const next = movedBy(p.out, now as unknown as number[]);
    next[p.axis] = at;
    return [[[id, p.whole], movedBy(p.back, next)]];
  }

  /** A write by a writer, of a value in the coordinates in which the writer reads the container. */
  writeOutside(id: number, attr: string | null, v: unknown, p?: Placing | null): void {
    for (const h of p === undefined ? this.holders(id, attr) : [id]) {
      for (const [target, w] of this.inside(h, attr, v, p)) this.write(...target, w);
    }
  }

  /** The runtime with other values in some containers, by "id:attr", to work out what a writer would
   * store if they held them. */
  holding(values: Map<string, unknown>): Runtime {
    const seen = Object.create(this) as Runtime;
    seen.moves = new Map();
    seen.boxes = new Map();
    seen.exactBoxes = new Map();
    seen.places = new Map();
    seen.value = (id: number, attr: string | null = null) => {
      const k = `${id}:${attr ?? ""}`;
      return values.has(k) ? values.get(k) : Runtime.prototype.value.call(seen, id, attr);
    };
    return seen;
  }

  /** The frames around a place, from the nearest out, each with a name of its own. inRows is whether
   * the place that a row or a column gives a member counts. */
  private steps(at: Place, inRows = true): [string, () => Step[]][] {
    const out: [string, () => Step[]][] = [];
    const moved = (shift: number[]): Step[] => [{ scale: [1, 1], turn: 0, shift: shift as [number, number], undone: false }];
    let inside = at !== null && at < 0;
    for (let j = at === null ? null : at < 0 ? -1 - at : at; j !== null; j = this.parent(j), inside = true) {
      const id = j;
      const { kind } = this.objects[id]!;
      if (!this.slots[id]!.has("shift-x") || kind === "scene" || kind === "canvas") continue;
      if (inside && kind === "motif") out.push([`origin ${id}`, () => moved(this.origin(id).slice(4))]);
      // From outside a fixed-size group, each of its members is at its shift.
      if (inside && this.isFixedSize(id)) out.push([`pixels ${id}`, () => [{ scale: [0, 0], turn: 0, shift: [0, 0], undone: false }]]);
      out.push([`frame ${id}`, () => [this.frameStep(id), ...(inRows ? moved(this.placeInRow(id)) : [])]]);
    }
    return out;
  }

  /**
   * What converts a point from one place to another (docs/spec/evaluation.md, rule point-reads): the
   * frames around the container that are not around the expression, from the nearest out, and then
   * those around the expression that are not around the container undone, from the outermost in. null
   * when there is nothing to convert.
   */
  private between(from: Place, to: Place): Parts | null {
    if (from === to) return null;
    const make = () => {
      const [a, b] = [this.steps(from), this.steps(to)];
      while (a.length > 0 && b.length > 0 && a.at(-1)![0] === b.at(-1)![0]) {
        a.pop();
        b.pop();
      }
      // One pixel has no size in the scene until a canvas draws it, so what a fixed-size group
      // holds reads a point from outside as if its units were those of the scene.
      const back = b.filter(([name]) => !name.startsWith("pixels")).flatMap(([, step]) => step());
      // A frame with a scale of 0 cannot be undone.
      if (back.some((s) => s.scale[0] === 0 || s.scale[1] === 0)) return null;
      const parts = partsOf([...a.flatMap(([, step]) => step()), ...back.reverse().map((s) => ({ ...s, undone: true }))]);
      return parts.length === 0 ? null : parts;
    };
    // While a row is measured its members are not at their places, so nothing is kept then.
    return this.unplaced.size > 0 ? make() : this.keep(this.moves, `${from} ${to}`, make);
  }

  /** Whether a type holds points: a point, or a list of points. */
  private isPlaced(t: Type): boolean {
    const c = this.core(t);
    return c === "point" || (typeof c === "object" && "list" in c && this.core(c.list) === "point");
  }

  /** A variable's or an attribute's value as an expression at a place reads it. */
  read(id: number, attr: string | null, to: Place): unknown {
    const o = this.objects[id]!;
    if (attr !== null && !this.slots[id]!.has(attr)) return this.attrOf(id, attr, to);
    const v = this.value(id, attr);
    if (v === null) return null;
    // Read at its own place, a coordinate needs no conversion, and so reads nothing else.
    const elsewhere = this.placeOf(id, attr) !== to;
    if ((attr === "x" || attr === "y") && elsewhere && o.kind !== "canvas" && this.has(id, "x") && this.has(id, "y")) {
      const p = this.converted(this.value(id, "pos"), this.placeOf(id, attr), to) as number[] | null;
      return p === null ? null : p[attr === "x" ? 0 : 1];
    }
    return this.isPlaced(this.slots[id]!.get(attr)!.type) ? this.converted(v, this.placeOf(id, attr), to) : v;
  }

  private converted(v: unknown, from: Place, to: Place): unknown {
    if (v === null) return null;
    const m = this.between(from, to);
    if (m === null) return v;
    if (v instanceof Tagged) return new Tagged(v.kind, this.converted(v.value, from, to));
    const one = (p: unknown) => (isPoint(p) ? withinLimit(moved(m, p as [number, number])) : p);
    return isPoint(v) ? one(v) : (v as unknown[]).map(one);
  }

  /** An attribute of an entry that has no container of its own, or that is found while drawing. */
  private attrOf(id: number, attr: string, to: Place): unknown {
    const o = this.objects[id]!;
    if (attr === "name") return o.name;
    if (!this.exists(id)) return null;
    if (this.slots[id]!.has(attr)) return this.read(id, attr, to);
    if (o.kind === "movement" && attr === "duration") return this.duration(this.movementOf(id)!);
    if (attr === "members") return this.membersOf(id);
    if (attr === "length" && o.members) return o.members.length;
    if (attr === "clip") return typeof o.clip === "number" ? new Ref(o.clip) : null;
    const child = (o.members ?? o.terms ?? []).find((m) => this.objects[m]!.name === attr);
    if (child !== undefined) return this.exists(child) ? new Ref(child) : null;
    if (attr === "shift") return this.value(id, "shift");
    if (GROUPS.has(o.kind) || (o.kind === "motif" && SPREAD.has(attr))) return this.spread(id, attr, to);
    // The position of a member of a fixed-size group, from outside it, is the shift of the group,
    // which the steps of the group make of every point.
    if (attr === "pos") return this.converted(this.value(id, "pos"), id, to);
    if (attr === "x" || attr === "y") {
      const p = this.converted(this.value(id, "pos"), id, to) as number[] | null;
      return p === null ? null : p[attr === "x" ? 0 : 1];
    }
    return null;
  }

  /** A spread: the attribute of each member, with none for one that has no such attribute
   * (docs/spec/scene.md, rule spreads). */
  private spread(id: number, attr: string, to: Place): unknown[] {
    return (this.objects[id]!.members ?? []).map((m) => (this.takes(m, attr) ? this.attrOf(m, attr, to) : null));
  }

  private membersOf(id: number): (Ref | null)[] {
    return (this.objects[id]!.members ?? []).map((m) => (this.exists(m) ? new Ref(m) : null));
  }

  /** The mean of a line's ends, a triangle's corners or a polyline's points: its position. */
  private mean(id: number): number[] | null {
    const kind = this.objects[id]!.kind;
    const parts = (PLACED_BY[kind] ?? []).map((c) => this.value(id, c));
    const points = parts.flatMap((v, i) => (LISTS_OF_POINTS.has(PLACED_BY[kind]![i]!) ? ((v as unknown[] | null) ?? [null]) : [v]));
    return points.includes(null) ? null : pointsMean(points as number[][]);
  }

  private partOf(w: unknown, k: string, to: Place): unknown {
    if (w === null) return null;
    if (w instanceof Ref) return this.attrOf(w.id, k, to);
    if (w instanceof Rec) return w.read[k]?.() ?? null;
    if (w instanceof Movement) return k === "duration" ? this.duration(w) : null;
    return ownPart(w, k);
  }

  // Boxes -------------------------------------------------------------------------------

  /** The box of a shape (docs/spec/scene.md, rule shape-box), [left, bottom, right, top] in the
   * coordinates of what holds it, or null when it has none: it does not exist, or holds nothing. */
  box(id: number): Bounds | null {
    const make = () => this.bounds(id, [1, 0, 0, 1, 0, 0]);
    return this.unplaced.size > 0 ? make() : this.keep(this.boxes, id, make);
  }

  /** The box of a shape with exact sides, which only a call that reads a box needs. The sides of a
   * curve, an arc, a ring and a shape turned by another angle than a multiple of 90 degrees are those of
   * box, which are rounded. */
  private exactBox(id: number): ExactBounds | null {
    const make = (): ExactBounds | null => {
      if (!this.exists(id)) return null;
      const o = this.objects[id]!;
      if (CURVED.has(o.kind) || (o.kind !== "scene" && this.frameStep(id).turn % 90 !== 0)) {
        return (this.box(id)?.map((n) => frac(withinLimit(n) as number)) as ExactBounds | undefined) ?? null;
      }
      let own: ExactBounds | null;
      if (this.isFixedSize(id)) own = [frac(0), frac(0), frac(0), frac(0)];
      else if (this.holdsShapes(id)) {
        own = exactUnion((o.members ?? []).map((m) => this.exactBox(m)));
        const clip = typeof o.clip === "number" ? this.exactBox(o.clip) : null;
        if (own !== null && clip !== null) own = exactCutTo(own, clip);
      } else own = exactBoundsOf(this.geometry(id));
      if (own === null) return null;
      const steps = this.steps(-1 - id).filter(([name]) => name.endsWith(` ${id}`));
      return exactlyMoved(own, partsOf(steps.flatMap(([, step]) => step())));
    };
    return this.unplaced.size > 0 ? make() : this.keep(this.exactBoxes, id, make);
  }

  /** The bounds of a shape after its frame and then the transform m. text gives the box that the
   * letters of a text take up in the scene, when it is drawn. */
  private bounds(id: number, m: number[], text?: (id: number) => Bounds | null): Bounds | null {
    if (!this.exists(id)) return null;
    const o = this.objects[id]!;
    if (o.kind === "scene") return this.around(o.members ?? [], m, text);
    if (this.isFixedSize(id)) {
      const [x, y] = apply(compose(this.local(id), m), [0, 0]) as [number, number];
      return [x, y, x, y];
    }
    if (this.holdsShapes(id)) {
      const inside = compose(this.local(id, true), m);
      const around = this.around(o.members ?? [], inside, text);
      const clip = typeof o.clip === "number" ? this.bounds(o.clip, inside) : null;
      return around === null || clip === null ? around : cutTo(around, clip);
    }
    const drawn = o.kind === "text" ? text?.(id) : null;
    if (drawn) return drawn;
    return boundsOf(this.geometry(id), compose(this.local(id), m));
  }

  private around(ids: number[], m: number[], text?: (id: number) => Bounds | null): Bounds | null {
    return union(ids.map((i) => this.bounds(i, m, text)));
  }

  /** The attributes that the geometry of a shape is made of. */
  private geometry(id: number): Geometry {
    const o = this.objects[id]!;
    const kind = o.kind;
    if (PLACED_BY[kind]) return { kind, points: Object.fromEntries(PLACED_BY[kind].map((c) => [c, this.value(id, c)])) as NonNullable<Geometry["points"]> };
    const sizes = Object.fromEntries(
      ["x", "y", "r", "rx", "ry", "width", "height", "from", "to"].filter((a) => this.has(id, a)).map((a) => [a, this.value(id, a)]),
    ) as Record<string, number>;
    return { kind, sizes };
  }

  /**
   * The box in the coordinates of the scene around the shapes given that exist, or null when there
   * is none: what a canvas with no view box of its own shows (docs/spec/page-interface.md, rule
   * canvas-fit-shapes). A text counts by text(id), its box as drawn, or by its position when that is
   * null.
   */
  shownBox(ids: number[], text: (id: number) => Bounds | null): Bounds | null {
    return union(
      ids.map((id) => {
        if (this.objects[id]!.kind === "scene") return this.bounds(id, [1, 0, 0, 1, 0, 0], text);
        return this.bounds(id, this.toScene(this.parent(id)), text);
      }),
    );
  }

  /** A point on the box of a shape, moved out by gap past each side in the name, as an expression at
   * a place reads it (docs/spec/builtins.md, rule box-points). */
  private boxPoint(id: number, side: string, gap: number, to: Place): unknown {
    if (!this.exists(id)) return null;
    // A shape with no points and a group with no members have a box of no size at their place.
    const place = () => this.value(id, this.objects[id]!.kind === "group" ? "shift" : "pos") as number[];
    const [l, b, r, t] = this.exactBox(id) ?? ([...place(), ...place()].map(frac) as ExactBounds);
    const by = frac(toReal(gap) as number);
    const middle = (lo: Frac, hi: Frac) => half(addFractions(lo, hi));
    const x = side.includes("left") ? subtractFractions(l, by) : side.includes("right") ? addFractions(r, by) : middle(l, r);
    const y = side.startsWith("top") ? addFractions(t, by) : side.startsWith("bottom") ? subtractFractions(b, by) : middle(b, t);
    const parent = this.parent(id);
    return withinLimit(movedFrom(this.between(parent === null ? null : -1 - parent, to) ?? [], [x, y]));
  }

  // Movements ---------------------------------------------------------------------------

  /** The movement that an expression evaluates to now, or null for none. */
  movement(e: Expr, locals: Record<string, unknown> = {}): Movement | null {
    return this.asMovement(this.evaluate(e, locals));
  }

  asMovement(v: unknown): Movement | null {
    return v instanceof Ref ? this.movementOf(v.id) : (v as Movement | null);
  }

  private movementOf(id: number): Movement | null {
    return this.movement(this.objects[id]!.movementValue!);
  }

  /** The attribute duration of a movement: the seconds that it lasts, or null when it never ends
   * (docs/spec/time.md, rule movement-duration). */
  duration(m: Movement): number | null {
    if (m.form === "move") return (m.parts as MoveParts).duration ?? 0;
    const g = m.parts as GroupParts;
    let end = 0;
    let start = 0;
    let last: number | null = 0;
    g.members.forEach((e, k) => {
      const member = this.asMovement(this.evaluate(e, m.locals));
      const own = member?.form === "move" ? (member.parts as MoveParts).duration : undefined;
      const lasts = member === null ? 0 : own === null ? (g.defaults.duration ?? 0) : this.duration(member);
      const lag = member?.parts.lag ?? g.defaults.lag ?? 0.5;
      if (k > 0) start += last === null ? (lag === 0 ? 0 : Number.POSITIVE_INFINITY) : lag * last;
      if (start !== Number.POSITIVE_INFINITY) end = Math.max(end, start + (lasts ?? Number.POSITIVE_INFINITY));
      last = lasts;
    });
    if (g.rounds === null || end === Number.POSITIVE_INFINITY) return null;
    return end * g.rounds;
  }
}

/** The ease of (steps N (at P)): how many of the N times P / N, (1 + P) / N, … are at t or before
 * it, divided by N (docs/spec/builtins.md, rule steps-ease). */
function stepsEase(n: number, p: Exact): FnValue {
  return ([t]) => {
    if (t === null) return null;
    // The times at t or before it are those with k at most n × t - p, compared exactly.
    const whole = exact.floor(exact.subtract([exact.multiply([n, t as Exact]), p]));
    return Math.min(n, Math.max(0, Number(whole) + 1)) / n;
  };
}

/** A part of a value that is not an object: a coordinate, a channel, a length, a modulus. */
function ownPart(w: unknown, k: string): unknown {
  if (w instanceof Complex || (Array.isArray(w) && (k === "mod" || k === "arg"))) {
    const [re, im] = w instanceof Complex ? [w.re, w.im] : [w[0] as number, w[1] as number];
    if (k === "re") return re;
    if (k === "im") return im;
    return k === "mod" ? withinLimit(hypot(re, im)) : arg(re, im);
  }
  if (Array.isArray(w)) return k === "length" ? w.length : w[k === "x" ? 0 : 1];
  if (typeof w === "string") {
    if (k === "length") return [...w].length;
    // The model does not know which mode a page is in, so a channel is that of the light value
    // (docs/spec/builtins.md, rule color-channels).
    return channels(light(w))["rgba".indexOf(k)];
  }
  return null;
}

// A function's results kept, at most, before they are forgotten all at once.
const MEMO_SIZE = 20000;

// Keeping a value takes longer than a short call. A function that calls itself once in each step makes
// at most 256 calls (docs/spec/evaluation.md, rule call-depth-limit) and gains nothing from it, and
// neither does one that makes some hundreds of calls that all differ.
const CALLS_BEFORE_KEEPING = 1000;
// The calls kept, at most, before they are forgotten all at once.
const CALLS_KEPT = 200_000;
// A shorter list of what a kept call read may hold a container more than once.
const LONG_READS = 32;

/** The calls of functions that call themselves, within the outermost of them, by their arguments. */
class Given {
  readonly calls = new Map<string, Known<unknown>>();
  /** How many calls ran before the first that is kept. */
  started = 0;
  // A number for each list, by its items, and for each function, record and movement, by identity.
  private numbers = new Map<unknown, number>();

  /** An argument as a part of a key. Two arguments that a function can tell apart have different
   * parts. */
  part(a: unknown): string {
    if (typeof a === "number" && a !== 0) return `${a},`;
    if (a instanceof Ref) return `#${a.id},`;
    if (a instanceof Tagged) return `${a.kind}:${this.part(a.value)}`;
    if (a instanceof Complex) return `i${this.part(a.re)}${this.part(a.im)}`;
    const k = keyOf(a, 0);
    if (k !== null) return k;
    let n = this.numbers.get(a);
    if (n === undefined) {
      // A list has the number of an equal list, so that a list made in each of two calls is one argument.
      const same = Array.isArray(a) ? a.map((x) => this.part(x)).join("") : a;
      n = this.numbers.get(same) ?? this.numbers.size;
      this.numbers.set(same, n).set(a, n);
    }
    return `@${n},`;
  }
}

/** Whether a value holds an object that its evaluation made, which no other evaluation makes again
 * (docs/spec/data-model.md, rule identity). */
function holdsNewObject(v: unknown): boolean {
  if (Array.isArray(v)) return v.some(holdsNewObject);
  if (v instanceof Tagged) return holdsNewObject(v.value);
  return typeof v === "function" || v instanceof Rec || v instanceof Movement;
}

/** The functions of the file that an expression, or a part of one, names. */
function functionsIn(e: unknown, out = new Set<number>()): Set<number> {
  if (typeof e !== "object" || e === null) return out;
  if (Array.isArray(e) && (e[0] === "call" || e[0] === "function") && typeof e[2] === "number") out.add(e[2]);
  for (const x of Object.values(e)) functionsIn(x, out);
  return out;
}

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

/** Whether a text has the form in which the runtime holds a color (see colors.ts). */
const isColorText = (text: string): boolean => /^(#[0-9a-f]{8}$|color\(srgb |light-dark\()/.test(text);

/** The first smallest or the first largest of several ints and ratios, and none for none. */
function extremeOf(name: string, xs: Exact[]): Exact | null {
  if (xs.length === 0) return null;
  let best = xs[0]!;
  for (const x of xs) if (exact.compare(x, best) === (name === "min" ? -1 : 1)) best = x;
  return best;
}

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

/** A value shown in a string: by its format spec, or as Python shows it with none. */
export function show(v: unknown, t: Type, spec: string): string {
  v = untag(v);
  const kind = typeof t === "string" ? t : "real";
  // A ratio, and an int beyond 2^53, is shown with every digit, as the compiler shows it, unless a
  // format spec rounds it.
  if (spec) return format(v, spec, kind === "string" || typeof v === "string" ? "str" : kind);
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

