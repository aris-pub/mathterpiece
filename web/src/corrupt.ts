// The checks of a .mtpc that matches the schema of its version, for the rules of the spec that a
// JSON schema cannot express (docs/spec/compiler-runtime.md, rules corrupt-mtpc and
// runtime-loads-mtpc). The runtime refuses a file that fails one and runs no part of it.
//
// The checks read the file as it is written: a type may be a position in the type table, and a
// shape may have attributes in shared. They change nothing, since the runtime expands the file
// only once it is known to be sound.
import type { Attribute, Doc, Expr, Obj, Step, Type } from "./doc.ts";
import { compare, readInt, readRatio, type Exact } from "./exact.ts";

const SHAPES = new Set([
  "circle", "rect", "ellipse", "line", "triangle", "polyline", "polygon", "curve", "arc", "ring", "text", "group", "instance",
]);
// The shapes whose x and y are worked out from their points, ends, corners or controls, so are not written.
const FROM_POINTS = new Set(["line", "triangle", "polyline", "polygon", "curve"]);
const CORNERS: Record<string, string[]> = { line: ["from", "to"], triangle: ["a", "b", "c"] };
const PLACED_BY: Record<string, string[]> = { ...CORNERS, polyline: ["points"], polygon: ["points"], curve: ["from", "to", "controls"] };
const VIEWS = new Set(["canvas", "readout", "display"]);
// The listeners whose animation may read the position of the pointer when their source is a shape.
// The animation of an on-drag or an on-pointermove may always read it.
const POINTED = new Set(["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]);
const FRAMES = new Set(["group", "instance"]);
const RANDOM = new Set(["rand", "rand-int", "pick", "shuffle"]);
// The expressions whose value is known when compiling when every part of them is.
// An obj is an entry known when compiling, and a part is known when it is a part of a value and
// not an attribute or a member of an entry.
const PURE = new Set(["lit", "list", "format", "builtin", "builtinfunc", "if", "cond", "and", "or", "let", "wrap", "check", "is", "obj", "part"]);
// The types whose values have parts that are not attributes or members of an entry.
const VALUE_PARTS = new Set(["point", "complex", "string", "color", "transform"]);
const COLOR = /^(#[0-9a-fA-F]{8}|light-dark\(#[0-9a-fA-F]{8}, #[0-9a-fA-F]{8}\))$/;

class Corrupt extends Error {}

/** Why a .mtpc that matches the schema breaks the spec, in plain words, or null when no check
 * finds a problem. */
export function corruptProblem(doc: Doc): string | null {
  try {
    new Checks(doc).run();
    return null;
  } catch (err) {
    if (err instanceof Corrupt) return `the .mtpc is corrupt: ${err.message}`;
    throw err;
  }
}

function fail(where: string, what: string): never {
  throw new Corrupt(`at ${where}, ${what}`);
}

/** A number as it is written: a number, an int as a string of digits, or a ratio as [n, d]. */
function exactNumber(v: unknown): Exact | null {
  if (Array.isArray(v)) return readRatio(v);
  return typeof v === "number" || typeof v === "string" ? readInt(v) : null;
}

const keyOf = (id: number, attr: string | null) => `${id}:${attr ?? ""}`;

/** The frame that every read of an expression has: an id, null for the top level, "caller" in the
 * body of a function, and undefined where the checks cannot tell it. */
type Frame = number | null | "caller" | undefined;
// The attributes of a shape declared with a motif that place it in its collection, which are read
// in the frame around it, as its arguments are.
const PLACING = new Set(["x", "y", "translate", "transform", "rotate", "scale-x", "scale-y", "shift-x", "shift-y", "exists"]);
const COMPONENTS = new Set([
  "canvas", "readout", "display", "slider", "range-slider", "dial", "number-field", "text-field", "toggle", "select",
  "multi-select", "button", "play", "stepper", "on-drag", "on-pointermove", "on-click", "on-release", "on-dragstart",
  "on-dragend", "on-enter", "on-leave", "on-show", "on-hide", "on-view", "on-ready", "on-live", "on-quiet",
]);

/** A container of the file, with the entry that holds it and where it is written. */
interface Container {
  id: number;
  attr: string | null;
  p: Attribute;
  where: string;
  // The names that its expression may read without binding them: pointer, in the map of an on-drag or
  // an on-pointermove and in the animation of a listener that the pointer triggers on a shape.
  names: string[];
}

/** What one expression reads: variables and attributes, and the functions that it calls or makes. */
interface Reads {
  reads: [number, string | null][];
  fns: Set<number>;
}

class Checks {
  private readonly objects: Obj[];
  private readonly table: Type[];
  private readonly attrs: Record<string, Attribute>[];
  private readonly parents: (number | null)[];
  private readonly containers: Container[] = [];
  private readonly declared = new Map<string, { kind: string; type?: Type }>();
  // The names that each function reads from around it, from every expression that makes it.
  private readonly captured: Set<string>[];
  private readonly fnReads: Reads[] = [];
  // The animations of on-show and on-hide, whose moves write to stand-ins and not to the model.
  private readonly standIns = new Set<number>();
  // The animations of the listeners that the pointer triggers on a shape, and their transitions,
  // unless another entry plays them too: they may read the name pointer.
  private readonly pointing = new Set<number>();
  // The views that have an on-live.
  private readonly live = new Set<number>();

  constructor(private readonly doc: Doc) {
    this.objects = doc.objects;
    this.table = doc["type-table"] ?? [];
    this.attrs = this.objects.map((o) => {
      const own = o.attrs ?? {};
      const shared = o.attrs && this.doc.shared?.[o.kind === "instance" ? `instance:${o.of}` : o.kind];
      return shared ? { ...shared, ...own } : own;
    });
    this.parents = this.objects.map(() => null);
    this.captured = doc.functions.map(() => new Set());
    for (const o of this.objects) {
      if (o.kind === "on-show" || o.kind === "on-hide") this.standIns.add(o.animation!);
      if (o.kind === "on-live") this.live.add(o.view!);
    }
    this.findPointing();
  }

  private findPointing(): void {
    const others = new Set<number>();
    const add = (found: Set<number>, s: Step): void => {
      if (s[0] === "move") found.add(s[2]);
      else if (s[0] === "loop") add(found, s[2]);
      else if (s[0] === "if") {
        add(found, s[2]);
        add(found, s[3]);
      } else if (s[0] !== "wait") for (const x of s.slice(1) as Step[]) add(found, x);
    };
    for (const o of this.objects) {
      const steps = typeof o.animation === "number" ? this.objects[o.animation]?.steps : undefined;
      if (!steps) continue;
      const onShape = typeof o.shape === "number" && this.objects[o.shape]?.kind !== "term";
      const gesture = o.kind === "on-drag" || o.kind === "on-pointermove";
      const found = gesture || (onShape && POINTED.has(o.kind)) ? this.pointing : others;
      found.add(o.animation!);
      add(found, steps);
    }
    for (const i of others) this.pointing.delete(i);
  }

  run(): void {
    this.declaredNames();
    this.typeTable();
    this.declaredTypes();
    this.names();
    this.tree();
    this.objects.forEach((o, i) => this.entry(o, i));
    this.findCaptures();
    this.doc.functions.forEach((f, i) => this.fn(i));
    for (const c of this.containers) this.container(c);
    this.cycles();
  }

  // Types -------------------------------------------------------------------------------

  private typeTable(): void {
    this.table.forEach((t, i) => this.typeIn(t, `/type-table/${i}`));
  }

  /** A type as written where it may be a position in the type table, given in full. */
  private type(t: Type | number, where: string): Type {
    if (typeof t !== "number") {
      this.typeIn(t, where);
      return t;
    }
    const found = this.table[t];
    if (found === undefined) fail(where, `the type is position ${t} of the type table, which holds ${this.table.length} types`);
    return found;
  }

  private typeIn(t: Type, where: string): void {
    if (typeof t !== "object") return;
    if ("named" in t && !this.declared.has(t.named)) fail(`${where}/named`, `the type ${t.named} is not a type of the file`);
    const inner = (u: Type, at: string) => this.typeIn(u, at);
    if ("list" in t) inner(t.list, `${where}/list`);
    if ("func" in t) {
      t.func.forEach((u, i) => inner(u, `${where}/func/${i}`));
      inner(t.result, `${where}/result`);
    }
    if ("union" in t) inner(t.union[0], `${where}/union/0`);
    if ("refine" in t) {
      inner(t.refine, `${where}/refine`);
      t.constraints.forEach((c, i) => {
        if (c[0] === "wrap" && !((c[1] as number) < (c[2] as number)))
          fail(`${where}/constraints/${i}`, `the interval of a wrap runs from ${String(c[1])} up to ${String(c[2])}, and its low end must be below its high end`);
      });
    }
    if ("interface" in t && t.of !== undefined) inner(t.of, `${where}/of`);
  }

  private get declaredList() {
    return this.doc.types as { name: string; kind: string; type?: Type | number; params?: { type: Type }[]; base?: Type }[];
  }

  /** The names of the declared types, before any type that names one is checked. */
  private declaredNames(): void {
    this.declaredList.forEach((d, i) => {
      const where = `/types/${i}`;
      if (this.declared.has(d.name)) fail(where, `the type ${d.name} is declared twice`);
      const t = typeof d.type === "number" ? this.table[d.type] : d.type;
      this.declared.set(d.name, t === undefined ? { kind: d.kind } : { kind: d.kind, type: t });
    });
  }

  private declaredTypes(): void {
    this.declaredList.forEach((d, i) => {
      const where = `/types/${i}`;
      if (d.type !== undefined) {
        const t = this.type(d.type, `${where}/type`);
        if (typeof t === "object" && "named" in t && t.named === d.name) fail(`${where}/type`, `the type ${d.name} is declared as itself`);
      }
      d.params?.forEach((p, j) => this.type(p.type, `${where}/params/${j}/type`));
      if (d.base !== undefined) this.type(d.base, `${where}/base`);
    });
  }

  // Entries -----------------------------------------------------------------------------

  private id(id: unknown, where: string, kinds?: Set<string> | string[], what?: string): number {
    const i = id as number;
    if (i >= this.objects.length) fail(where, `the id ${i} names no entry: the file has ${this.objects.length} entries`);
    const kind = this.objects[i]!.kind;
    if (kinds && !(kinds instanceof Set ? kinds.has(kind) : kinds.includes(kind)))
      fail(where, `the entry ${i} is ${a(kind)}, where ${what ?? [...kinds].map(a).join(" or ")} must be`);
    return i;
  }

  private names(): void {
    for (const [name, id] of Object.entries(this.doc.names)) {
      const where = `/names/${name.replaceAll("~", "~0").replaceAll("/", "~1")}`;
      this.id(id, where);
      const own = this.objects[id]!.name;
      if (own === null) fail(where, `the name ${name} is given to the entry ${id}, which has no name`);
      if (name !== own && !name.endsWith(`.${own}`)) fail(where, `the name ${name} is given to the entry ${id}, whose name is ${own}`);
    }
  }

  /** The members and clips: each entry is in at most one collection, after it. */
  private tree(): void {
    this.objects.forEach((o, i) => {
      const parts: [number, string][] = (o.members ?? []).map((m, j) => [m, `/objects/${i}/members/${j}`]);
      if (o.clip !== undefined) parts.push([o.clip, `/objects/${i}/clip`]);
      for (const [m, where] of parts) {
        this.id(m, where);
        if (m <= i) fail(where, `the entry ${m} is a member of the entry ${i}, and must come after it`);
        if (this.parents[m] !== null) fail(where, `the entry ${m} is a member of both the entry ${this.parents[m]} and the entry ${i}`);
        this.parents[m] = i;
      }
      const memberKinds: Record<string, Set<string> | string[]> = {
        scene: SHAPES,
        group: SHAPES,
        instance: SHAPES,
        namespace: ["variable", "namespace"],
        formula: ["term"],
      };
      const kinds = memberKinds[o.kind];
      if (kinds) (o.members ?? []).forEach((m, j) => this.id(m, `/objects/${i}/members/${j}`, kinds));
      if (o.clip !== undefined) this.id(o.clip, `/objects/${i}/clip`, SHAPES, "a shape");
    });
  }

  private entry(o: Obj, i: number): void {
    const at = `/objects/${i}`;
    this.type(o.type, `${at}/type`);
    const add = (attr: string | null, p: Attribute | null | undefined, where: string, names: string[] = []) => {
      if (p) this.containers.push({ id: i, attr, p, where, names });
    };
    add(null, o.value, `${at}/value`);
    for (const [attr, p] of Object.entries(this.attrs[i]!)) {
      const own = o.attrs && Object.hasOwn(o.attrs, attr);
      const where = own ? `${at}/attrs/${attr}` : `/shared/${o.kind === "instance" ? `instance:${o.of}` : o.kind}/${attr}`;
      add(attr, p, where);
    }
    add(null, o.map, `${at}/map`, ["pointer"]);
    add(null, o.active, `${at}/active`);
    add(null, o["stop-propagation"], `${at}/stop-propagation`);
    const pointer = this.pointing.has(i) ? ["pointer"] : [];
    add(null, o.from, `${at}/from`, pointer);
    add(null, o.to, `${at}/to`, pointer);
    if (o.layout) {
      add(null, o.layout.gap, `${at}/layout/gap`);
      add(null, o.layout.align, `${at}/layout/align`);
    }
    o.options?.forEach((opt, j) => {
      add(null, opt.value, `${at}/options/${j}/value`);
      add(null, opt.label, `${at}/options/${j}/label`);
      add(null, opt["copy-exists"], `${at}/options/${j}/copy-exists`);
    });
    o.conditions?.forEach((c, j) => {
      add(null, c.limit, `${at}/conditions/${j}/limit`);
      add(null, c["copy-exists"], `${at}/conditions/${j}/copy-exists`);
      this.target(c.target, `${at}/conditions/${j}/target`);
    });
    o.shows?.forEach((s, j) => {
      if (typeof s === "number") this.id(s, `${at}/shows/${j}`, new Set([...SHAPES, "scene"]), "a shape or a scene");
      else add(null, s, `${at}/shows/${j}`);
    });
    for (const [part, f] of Object.entries(o.links ?? {})) this.id(f, `${at}/links/${part}`, ["variable"]);

    if (o.kind === "instance" || (o.of !== undefined && SHAPES.has(o.kind))) {
      const d = this.declared.get(o.of!);
      if (!d) fail(`${at}/of`, `the shape is declared with ${o.of}, which is not a type of the file`);
      if (o.kind !== "instance" && d.kind !== "variant") fail(`${at}/of`, `the shape is declared with ${o.of}, which is not a variant`);
    }
    if (o.kind === "term") {
      const f = this.id(o.formula, `${at}/formula`, ["formula"]);
      if (this.parents[i] !== f) fail(`${at}/formula`, `the term is not a member of its formula ${f}`);
    }
    if (o.kind === "display") this.id(o.formula, `${at}/formula`, ["formula"]);
    if (o.kind === "canvas") {
      if (o.transition !== null && o.transition !== undefined) this.id(o.transition, `${at}/transition`, ["transition"]);
      const box = ["x", "y", "width", "height"].filter((a) => a in this.attrs[i]!);
      if (o.fit && box.length > 0) fail(`${at}/fit`, `a canvas that fits its shapes has no ${box[0]}`);
      if (!o.fit && box.length < 4) fail(at, "a canvas that does not fit its shapes has an x, a y, a width and a height");
    }
    if (typeof o.animation === "number") this.id(o.animation, `${at}/animation`, ["animation"]);
    if (typeof o.shape === "number") {
      const onTerm = ["on-click", "on-enter", "on-leave"].includes(o.kind);
      this.id(o.shape, `${at}/shape`, onTerm ? new Set([...SHAPES, "term"]) : SHAPES, onTerm ? "a shape or a term" : "a shape");
    }
    if (typeof o.view === "number") {
      const any = o.kind === "on-live" || o.kind === "on-quiet";
      this.id(o.view, `${at}/view`, any ? VIEWS : ["canvas"], any ? "a view" : "a canvas");
    }
    if (o.kind === "on-quiet" && !this.live.has(o.view!))
      fail(`${at}/view`, `the view ${o.view} has an on-quiet and no on-live`);
    o.in?.forEach((v, j) => this.id(v, `${at}/in/${j}`, VIEWS, "a view"));
    o.canvases?.forEach((v, j) => this.id(v, `${at}/canvases/${j}`, ["canvas"]));
    for (const key of ["target", "low", "high"] as const) {
      const t = o[key];
      if (Array.isArray(t)) this.target(t, `${at}/${key}`);
    }
    if (o.kind === "transition") {
      for (const key of ["ease", "path"] as const) {
        this.held(o[key], `${at}/${key}`, i);
      }
    }
    if (o.kind === "animation") this.step(o.steps!, `${at}/steps`, i);
  }

  /** A function given as an ease or a path: an entry of functions, or a container. */
  private held(v: unknown, where: string, id: number): void {
    if (v === null || typeof v !== "object" || Array.isArray(v)) return;
    if ("func" in v) this.fnId(v.func, `${where}/func`);
    else this.containers.push({ id, attr: null, p: v as Attribute, where, names: this.pointing.has(id) ? ["pointer"] : [] });
  }

  private step(s: Step, where: string, animation: number): void {
    switch (s[0]) {
      case "move": {
        if (!this.standIns.has(animation)) this.target(s[1], `${where}/1`);
        else this.id(s[1][0], `${where}/1/0`);
        this.id(s[2], `${where}/2`, ["transition"]);
        this.held(s[4], `${where}/4`, animation);
        return;
      }
      case "loop":
        return this.step(s[2], `${where}/2`, animation);
      case "if": {
        const names = this.pointing.has(animation) ? ["pointer"] : [];
        this.containers.push({ id: animation, attr: null, p: s[1], where: `${where}/1`, names });
        this.step(s[2], `${where}/2`, animation);
        return this.step(s[3], `${where}/3`, animation);
      }
      case "at-once":
      case "in-order":
        for (let j = 1; j < s.length; j++) this.step(s[j] as Step, `${where}/${j}`, animation);
    }
  }

  private fnId(f: unknown, where: string): number {
    const i = f as number;
    if (i >= this.doc.functions.length)
      fail(where, `the function ${i} is not in the file, which has ${this.doc.functions.length} functions`);
    return i;
  }

  // Containers and writes ---------------------------------------------------------------

  private slot(id: number, attr: string | null): Attribute | undefined {
    if (attr === null) return this.objects[id]!.value;
    return Object.hasOwn(this.attrs[id]!, attr) ? this.attrs[id]![attr] : undefined;
  }

  /** Whether a read of an attribute finds a value: one written, or a position worked out. */
  private readable(id: number, attr: string): boolean {
    const o = this.objects[id]!;
    if (this.slot(id, attr)) return true;
    if (!SHAPES.has(o.kind)) return false;
    return attr === "pos" || (FROM_POINTS.has(o.kind) && (attr === "x" || attr === "y"));
  }

  /** Whether a member of a spread has the attribute, or holds a shape that has it, at any depth. */
  private takes(id: number, attr: string): boolean {
    const o = this.objects[id]!;
    if (this.slot(id, attr) !== undefined) return true;
    if ((o.kind === "group" || o.kind === "instance") && (attr !== "pos" || o.kind === "group"))
      return (o.members ?? []).some((m) => this.takes(m, attr));
    if (FROM_POINTS.has(o.kind)) return attr === "x" || attr === "y" || attr === "pos";
    return attr === "pos" && SHAPES.has(o.kind);
  }

  /** The containers that a write to a target writes, as the runtime works them out. */
  private written(id: number, attr: string | null, where: string): Attribute[] {
    const o = this.objects[id]!;
    if (attr === null) {
      if (o.kind !== "variable") fail(where, `the target is the entry ${id}, ${a(o.kind)}, and not a variable`);
      return [o.value!];
    }
    const has = this.slot(id, attr) !== undefined;
    if (!has && attr === "shift" && this.slot(id, "shift-x") !== undefined)
      return ["shift-x", "shift-y"].map((part) => this.slot(id, part) ?? fail(where, `the target is the shift of the entry ${id}, which has no ${part}`));
    if (!has && (o.kind === "group" || o.kind === "instance") && (attr !== "pos" || o.kind === "group"))
      return (o.members ?? []).filter((m) => this.takes(m, attr)).flatMap((m) => this.written(m, attr, where));
    if (!has && FROM_POINTS.has(o.kind) && (attr === "x" || attr === "y")) return this.written(id, "pos", where);
    if (!has && attr === "pos" && SHAPES.has(o.kind)) {
      const parts = PLACED_BY[o.kind] ?? ["x", "y"];
      return parts.map((part) => this.slot(id, part) ?? fail(where, `the target is the pos of the entry ${id}, which has no ${part}`));
    }
    const s = this.slot(id, attr);
    if (!s) fail(where, `the target is ${attr} of the entry ${id}, ${a(o.kind)}, which has no such attribute`);
    return [s];
  }

  private target(t: [number, string | null], where: string): void {
    const [id, attr] = t;
    this.id(id, `${where}/0`);
    const written = this.written(id, attr, where);
    if (!written.length) fail(where, `the target is ${attr} of the entry ${id}, and no shape in it has that attribute`);
    for (const s of written) {
      const what = `the target ${attr === null ? `variable ${id}` : `${attr} of the entry ${id}`}`;
      if ("bound" in s) fail(where, `${what} is bound, so nothing may write to it`);
      if (s.fixed) fail(where, `${what} is fixed by its variant, so nothing may write to it`);
      if (this.isConst(this.type(s.type, where))) fail(where, `${what} is const, so nothing may write to it`);
    }
    if (attr === null && this.objects[id]!.token) fail(where, `the target variable ${id} is a token, so nothing may write to it`);
  }

  private isConst(t: Type): boolean {
    return this.constraints(t).some(([c]) => c === "const");
  }

  /** The conditions of a type, through the types that it refines, a union with none, and names. */
  private constraints(t: Type): [string, ...unknown[]][] {
    const found: [string, ...unknown[]][] = [];
    for (let at: Type | undefined = t, n = 0; at !== undefined && n < 100; n++) {
      if (typeof at === "number") at = this.table[at];
      else if (typeof at === "string") break;
      else if ("refine" in at) {
        found.push(...at.constraints);
        at = at.refine;
      } else if ("union" in at) at = at.union[0];
      else if ("named" in at) at = this.declared.get(at.named)?.type;
      else break;
    }
    return found;
  }

  /** Whether none is a value of a type: a union with none, or none itself, through names and
   * conditions. */
  private holdsNone(t: Type): boolean {
    for (let at: Type | undefined = t, n = 0; at !== undefined && n < 100; n++) {
      if (typeof at === "number") at = this.table[at];
      else if (typeof at === "string") return at === "none";
      else if ("union" in at) return true;
      else if ("refine" in at) at = at.refine;
      else if ("named" in at) at = this.declared.get(at.named)?.type;
      else return false;
    }
    return false;
  }

  /** A type with its names, its conditions and a union with none taken off, or null when a name
   * is not one of the file. */
  private core(t: Type): Type | null {
    for (let at: Type | undefined = t, n = 0; at !== undefined && n < 100; n++) {
      if (typeof at === "number") at = this.table[at];
      else if (typeof at === "string") return at;
      else if ("refine" in at) at = at.refine;
      else if ("union" in at) at = at.union[0];
      else if ("named" in at) at = this.declared.get(at.named)?.type;
      else return at;
    }
    return null;
  }

  /** A value written with its type: of the kind of the type, and inside its conditions. */
  private value(t: Type, v: unknown, where: string): void {
    if (v === null) {
      if (!this.holdsNone(t)) fail(where, "the value is none, and its type does not hold none");
      return;
    }
    this.refs(v, where);
    const core = this.core(t);
    const is: Record<string, (x: unknown) => boolean> = {
      bool: (x) => typeof x === "boolean",
      string: (x) => typeof x === "string",
      color: (x) => typeof x === "string" && COLOR.test(x),
      point: (x) => Array.isArray(x) && x.length === 2,
      complex: (x) => Array.isArray(x) && x.length === 2,
      transform: (x) => Array.isArray(x) && x.length === 6,
      none: () => false,
    };
    if (typeof core === "string" && is[core] && !is[core](v)) fail(where, `the value ${shown(v)} is not ${a(core)}`);
    if (core !== null && typeof core === "object" && "list" in core && !Array.isArray(v)) fail(where, `the value ${shown(v)} is not a list`);
    for (const c of this.constraints(t)) {
      const [op, lo, hi] = c;
      const n = v as number;
      const x = op === ">=" || op === ">" || op === "<=" || op === "<" ? exactNumber(v) : null;
      const order = x === null ? 0 : compare(x, exactNumber(lo)!);
      const broken =
        (x !== null &&
          ((op === ">=" && order < 0) || (op === ">" && order <= 0) || (op === "<=" && order > 0) || (op === "<" && order >= 0))) ||
        (typeof v === "number" && op === "wrap" && !(n >= (lo as number) && n < (hi as number)));
      if (broken) fail(where, `the value ${shown(v)} breaks the condition ${shown(c)} of its type`);
      if (op === "one-of" && !(lo as unknown[]).some((w) => JSON.stringify(w) === JSON.stringify(v)))
        fail(where, `the value ${shown(v)} is not one of ${shown(lo)}`);
      if (op === "length" && Array.isArray(v) && v.length !== lo) fail(where, `the list ${shown(v)} does not have the length ${String(lo)}`);
      if (op === "length" && typeof v === "string" && [...v].length !== lo)
        fail(where, `the string ${shown(v)} does not have the length ${String(lo)}`);
    }
  }

  /** The references to entries and functions inside a value. */
  private refs(v: unknown, where: string): void {
    if (Array.isArray(v)) v.forEach((x, i) => this.refs(x, `${where}/${i}`));
    else if (v && typeof v === "object") {
      const o = v as Record<string, unknown>;
      if (typeof o["ref"] === "number") this.id(o["ref"], `${where}/ref`);
      if (typeof o["func"] === "number") this.fnId(o["func"], `${where}/func`);
    }
  }

  private container(c: Container): void {
    const { p, where } = c;
    const t = this.type(p.type, `${where}/type`);
    if ("free" in p) {
      this.value(t, p.free, `${where}/free`);
      return;
    }
    const bound = "bound" in p;
    const e = bound ? p.bound : p.start;
    const at = `${where}/${bound ? "bound" : "start"}`;
    const found: Reads = { reads: [], fns: new Set() };
    this.expr(e, at, new Set(c.names), this.frameOf(c), new Set(), found);
    p.deps.forEach(([id, attr], j) => {
      this.id(id, `${where}/deps/${j}/0`);
      if (attr === null) this.id(id, `${where}/deps/${j}/0`, ["variable"]);
      else if (!this.readable(id, attr)) fail(`${where}/deps/${j}/1`, `the deps hold ${attr} of the entry ${id}, ${a(this.objects[id]!.kind)}, which has no such attribute`);
    });
    if ((bound || this.isConst(t)) && this.known(e, new Set())) fail(at, "the expression is known when compiling, so the container must hold its value");
    const deps = new Set(p.deps.map(([id, attr]) => keyOf(id, attr)));
    const depIds = new Set(p.deps.map(([id]) => id));
    for (const [id, attr] of this.allReads(found)) {
      // A fixed-size group stores no position: a read of it reads the attributes that place it.
      if (attr === "pos" && this.objects[id]!["fixed-size"]) {
        if (!depIds.has(id)) fail(`${where}/deps`, `the expression reads pos of the entry ${id}, and the deps hold nothing of that entry`);
      } else if (!deps.has(keyOf(id, attr)))
        fail(`${where}/deps`, `the expression reads ${attr === null ? `the variable ${id}` : `${attr} of the entry ${id}`}, which the deps do not hold`);
    }
  }

  /** The reads of an expression, with those of every function that it calls or makes, and every
   * function that those call or make. */
  private allReads(found: Reads): [number, string | null][] {
    const out = [...found.reads];
    const seen = new Set<number>();
    const todo = [...found.fns];
    while (todo.length > 0) {
      const f = todo.pop()!;
      if (seen.has(f)) continue;
      seen.add(f);
      const r = this.fnReads[f]!;
      out.push(...r.reads);
      todo.push(...r.fns);
    }
    return out;
  }

  /** Whether an expression is known when compiling: it reads nothing, calls no function, and
   * draws no random number. */
  private known(e: Expr, lets: Set<string>): boolean {
    const [op] = e;
    if (op === "local") return lets.has(e[2] as string);
    if (!PURE.has(op)) return false;
    if (op === "let") {
      const inner = new Set(lets);
      for (const [name, x] of e[2] as [string, Expr][]) {
        if (!this.known(x, inner)) return false;
        inner.add(name);
      }
      return this.known(e[3] as Expr, inner);
    }
    if (op === "part") {
      const whole = this.core(this.type((e[2] as Expr)[1], ""));
      if (whole === null || (typeof whole === "string" ? !VALUE_PARTS.has(whole) : !("list" in whole))) return false;
    }
    return subexprs(e).every((x) => this.known(x, lets));
  }

  // Expressions -------------------------------------------------------------------------

  private findCaptures(): void {
    const look = (e: Expr): void => {
      // A function that the file does not hold is reported where the expression is checked.
      if (e[0] === "func") for (const n of e[3] as string[]) this.captured[e[2] as number]?.add(n);
      for (const x of subexprs(e)) look(x);
    };
    for (const c of this.containers) {
      if ("bound" in c.p) look(c.p.bound);
      if ("start" in c.p) look(c.p.start);
    }
    this.doc.functions.forEach((f) => look(f.body));
  }

  private fn(i: number): void {
    const f = this.doc.functions[i]!;
    const where = `/functions/${i}`;
    f.params.forEach((p, j) => this.type(p.type, `${where}/params/${j}/type`));
    this.type(f.result, `${where}/result`);
    const names = new Set([...f.params.map((p) => p.name), ...this.captured[i]!]);
    const found: Reads = { reads: [], fns: new Set() };
    this.expr(f.body, `${where}/body`, names, "caller", new Set(), found);
    this.fnReads[i] = found;
  }

  private frame(frame: unknown, where: string, want: Frame): void {
    if (frame === "caller") {
      if (want !== "caller") fail(where, `the frame is "caller" outside the body of a function`);
      return;
    }
    if (want === "caller") fail(where, `the frame is ${String(frame)} in the body of a function, where it is "caller"`);
    if (frame !== null) this.id(frame, where, FRAMES, "a group or a shape declared with a motif");
    if (want !== undefined && frame !== want)
      fail(where, `the frame is ${String(frame)}, and the innermost collection that holds the expression is ${String(want)}`);
  }

  /** The innermost group or shape declared with a motif that holds an entry, or null. */
  private around(id: number): number | null {
    for (let p = this.parents[id]; p !== null && p !== undefined; p = this.parents[p]!)
      if (FRAMES.has(this.objects[p]!.kind)) return p;
    return null;
  }

  /** The frame of the reads of a container's expression (Rule mtpc-frames). */
  private frameOf(c: Container): Frame {
    const o = this.objects[c.id]!;
    if (COMPONENTS.has(o.kind)) return null;
    if (c.attr === null || !SHAPES.has(o.kind)) return undefined;
    // A variable of the body of a motif is held by the shape declared with it.
    if (o.kind === "instance" && !PLACING.has(c.attr) && !this.params(o.of!).has(c.attr)) return c.id;
    return this.around(c.id);
  }

  /** The names of the parameters of a motif or a variant, with those of what it refines. */
  private params(name: string): Set<string> {
    const out = new Set<string>();
    for (let at: string | undefined = name, n = 0; at !== undefined && n < 100; n++) {
      const d = this.declaredList.find((t) => t.name === at) as { params?: { name: string }[]; base?: Type } | undefined;
      d?.params?.forEach((p) => out.add(p.name));
      const base = d?.base;
      at = base !== undefined && typeof base === "object" && "named" in base ? base.named : undefined;
    }
    return out;
  }

  private expr(e: Expr, where: string, names: Set<string>, inFn: Frame, lets: Set<string>, found: Reads): void {
    const [op, t] = e;
    const type = this.type(t, `${where}/1`);
    const sub = (x: Expr, at: string | number) => this.expr(x, `${where}/${at}`, names, inFn, lets, found);
    switch (op) {
      case "lit":
        this.value(type, e[2], `${where}/2`);
        return;
      case "read": {
        const [id, attr, frame] = [e[2] as number, e[3] as string | null, e[4]];
        this.id(id, `${where}/2`);
        if (attr === null) this.id(id, `${where}/2`, ["variable"]);
        else if (!this.readable(id, attr)) fail(`${where}/3`, `the entry ${id}, ${a(this.objects[id]!.kind)}, has no attribute ${attr}`);
        this.frame(frame, `${where}/4`, inFn);
        found.reads.push([id, attr]);
        return;
      }
      case "anchor":
        this.frame(e[5], `${where}/5`, inFn);
        break;
      case "wrap":
        if (!((e[3] as number) < (e[4] as number)))
          fail(where, `the interval of a wrap runs from ${String(e[3])} up to ${String(e[4])}, and its low end must be below its high end`);
        break;
      case "obj":
        this.id(e[2], `${where}/2`);
        return;
      case "local":
        if (!names.has(e[2] as string)) fail(`${where}/2`, `the name ${String(e[2])} is not bound here`);
        return;
      case "call": {
        const f = this.fnId(e[2], `${where}/2`);
        const want = this.doc.functions[f]!.params.length;
        if (e.length - 3 !== want) fail(where, `the call of the function ${f} has ${e.length - 3} arguments, and the function has ${want} parameters`);
        found.fns.add(f);
        break;
      }
      case "func": {
        const f = this.fnId(e[2], `${where}/2`);
        (e[3] as string[]).forEach((n, j) => {
          if (!names.has(n)) fail(`${where}/3/${j}`, `the name ${n} is not bound here`);
        });
        found.fns.add(f);
        return;
      }
      case "let": {
        const inner = new Set(names);
        (e[2] as [string, Expr][]).forEach(([name, x], j) => {
          this.expr(x, `${where}/2/${j}/1`, inner, inFn, lets, found);
          if (!/#[0-9]+$/.test(name)) fail(`${where}/2/${j}/0`, `the let name ${name} does not end in # and a number`);
          if (lets.has(name)) fail(`${where}/2/${j}/0`, `the let name ${name} is bound twice in one expression`);
          lets.add(name);
          inner.add(name);
        });
        this.expr(e[3] as Expr, `${where}/3`, inner, inFn, lets, found);
        return;
      }
      default:
        if (RANDOM.has(op)) {
          const seed = e[3] as Expr;
          if (seed[0] !== "read" || seed[3] !== null) fail(`${where}/3`, "the seed of a random value is not a read of a variable");
          const v = this.objects[seed[2] as number]?.value;
          if (v && this.core(this.type(v.type, `${where}/3`)) !== "rand-seed")
            fail(`${where}/3`, `the seed of a random value reads the variable ${String(seed[2])}, which is not of type rand-seed`);
        }
    }
    for (const [x, at] of subexprsAt(e)) sub(x, at);
  }

  // Cycles ------------------------------------------------------------------------------

  /** No bound or started container reads itself, through others or functions. The reads are those
   * written in the expressions: the deps also hold each entry that a part known only while drawing
   * may read, and where the compiler cannot tell which, they hold every entry of its type, so a
   * cycle through them alone does not make a file corrupt. */
  private cycles(): void {
    const nodes = new Map<string, { c: Container; next: string[] }>();
    for (const c of this.containers) {
      if (c.attr === null && c.p !== this.objects[c.id]!.value) continue;
      if ("free" in c.p) continue;
      nodes.set(keyOf(c.id, c.attr), { c, next: [] });
    }
    for (const node of nodes.values()) {
      const p = node.c.p as Exclude<Attribute, { free: unknown }>;
      const found: Reads = { reads: [], fns: new Set() };
      collect("bound" in p ? p.bound : p.start, found);
      for (const [id, attr] of this.allReads(found)) {
        const keys = attr === "pos" ? [keyOf(id, "x"), keyOf(id, "y")] : [keyOf(id, attr)];
        for (const k of keys) if (nodes.has(k)) node.next.push(k);
      }
    }
    const state = new Map<string, 1 | 2>();
    for (const start of nodes.keys()) {
      if (state.has(start)) continue;
      const stack: [string, number][] = [[start, 0]];
      state.set(start, 1);
      while (stack.length > 0) {
        const top = stack[stack.length - 1]!;
        const next = nodes.get(top[0])!.next;
        if (top[1] >= next.length) {
          state.set(top[0], 2);
          stack.pop();
          continue;
        }
        const k = next[top[1]++]!;
        if (state.get(k) === 1) {
          const c = nodes.get(k)!.c;
          fail(c.where, `the value reads itself, through ${stack.slice(stack.findIndex(([s]) => s === k)).map(([s]) => nodes.get(s)!.c.where).join(", ")}`);
        }
        if (!state.has(k)) {
          state.set(k, 1);
          stack.push([k, 0]);
        }
      }
    }
  }
}

/** The reads and the function calls of an expression, with no checks. */
function collect(e: Expr, found: Reads): void {
  if (e[0] === "read") found.reads.push([e[2] as number, e[3] as string | null]);
  if (e[0] === "call" || e[0] === "func") found.fns.add(e[2] as number);
  for (const x of subexprs(e)) collect(x, found);
}

function subexprs(e: Expr): Expr[] {
  return subexprsAt(e).map(([x]) => x);
}

/** The expressions directly inside an expression, each with where it is in it. */
function subexprsAt(e: Expr): [Expr, string][] {
  const op = e[0];
  const from = (i: number) => e.slice(i).map((x, j) => [x as Expr, String(i + j)] as [Expr, string]);
  switch (op) {
    case "lit":
    case "read":
    case "obj":
    case "local":
    case "func":
    case "builtinfunc":
      return [];
    case "list":
    case "and":
    case "or":
    case "if":
    case "apply":
      return from(2);
    case "builtin":
    case "call":
      return from(3);
    case "format":
      return e.slice(2).flatMap((p, j) => (typeof p === "string" ? [] : [[(p as [Expr, string])[0], `${2 + j}/0`] as [Expr, string]]));
    case "check":
    case "wrap":
    case "is":
    case "spread":
      return [[e[2] as Expr, "2"]];
    case "part":
      return typeof e[3] === "string" ? [[e[2] as Expr, "2"]] : from(2);
    case "cond":
      return [
        ...(e[2] as [Expr, Expr][]).flatMap(([c, v], j) => [[c, `2/${j}/0`], [v, `2/${j}/1`]] as [Expr, string][]),
        [e[3] as Expr, "3"],
      ];
    case "let":
      return [...(e[2] as [string, Expr][]).map(([, x], j) => [x, `2/${j}/1`] as [Expr, string]), [e[3] as Expr, "3"]];
    case "anchor":
      return [[e[3] as Expr, "3"], [e[4] as Expr, "4"]];
    default:
      // rand, rand-int, pick and shuffle: the site, then the seed and the arguments.
      return from(3);
  }
}

const a = (word: string) => (/^[aeiou]/.test(word) ? `an ${word}` : `a ${word}`);

function shown(value: unknown): string {
  const text = JSON.stringify(value) ?? String(value);
  return text.length > 40 ? `${text.slice(0, 37)}...` : text;
}
