// The .mtpc (docs/spec/compiled-format.md) as the compiler writes it, and as the runtime holds it:
// load turns the one into the other when a file arrives. The runtime holds each type in its place,
// where the file writes its index, each entry with every attribute of its kind, and each target
// as the pairs [id, attribute] that its parts read and write.

/** A type as the runtime holds it. A union of none and one other type is a union, and the values of
 * a union of several others are told apart by their member, so that union is tagged. */
export type Type =
  | string
  | { list: Type }
  | { func: Type[]; result: Type }
  | { union: [Type, "none"] }
  | { tagged: Type[] }
  | { refine: Type; constraints: Constraint[] }
  | { object: string };

/** A condition, with its values as the file writes them, or ["wrap", lo, hi] for a modular type. */
export type Constraint = [string, ...unknown[]];

/** An expression: the name of its form, its type, and its parts. */
export type Expr = [string, Type, ...unknown[]];

export interface Attribute {
  type: Type;
  free?: unknown;
  const?: unknown;
  "free-from"?: Expr;
  "const-from"?: Expr;
  bound?: Expr;
  doc?: string;
}

/** A container that a writer writes to: an entry and an attribute, null for a variable. The keys of
 * a part of its value follow the attribute, as in "from[0]" or "[arg]". */
export type Target = [number, string | null];

export interface Guard {
  container: Target;
  op: ">=" | ">" | "<=" | "<";
  limit: Expr;
  exists?: Attribute;
}

export interface Option {
  value: Attribute;
  label: Attribute | null;
  exists?: Attribute;
}

/** The parts of a move, as Rule mtpc-movements lists them. */
export interface MoveParts {
  classes: string[];
  target: Target[] | null;
  to: Expr | null;
  duration: number | null;
  ease: Expr | null;
  path: Expr | null;
  lag: number | null;
}

/** The parts of a with-lag. */
export interface GroupParts {
  classes: string[];
  lag: number | null;
  rounds: number | null;
  defaults: { duration: number | null; ease: Expr | null; lag: number | null };
  members: Expr[];
}

/** An entry of the file, with the members of its kind (Rules mtpc-entries and mtpc-kinds). */
export interface Obj {
  kind: string;
  name: string | null;
  "full-name": string | null;
  classes: string[];
  parent: number | null;
  attrs: Record<string, Attribute>;
  exists?: Attribute;
  doc?: string;
  // A variable's container, and a declared movement's expression.
  value?: Attribute;
  movementValue?: Expr;
  members?: number[];
  clip?: number | null;
  terms?: number[];
  replaces?: boolean;
  // A canvas: what it draws, in order, and how far the reader may zoom it.
  items?: Expr[];
  zoom?: [number, number];
  // A display.
  formula?: Expr;
  // Writers.
  priority?: number | null;
  guards?: Guard[];
  views?: number[];
  canvases?: number[];
  target?: Target[];
  low?: Target[];
  high?: Target[];
  options?: Option[];
  effect?: Expr;
  labels?: string[];
  movement?: Expr;
  source?: number | null;
  as?: string | null;
}

export interface Param {
  name: string;
  type: Type;
}

export interface Fn {
  name: string;
  params: Param[];
  result: Type;
  body: Expr;
  doc?: string;
}

/** A file as the runtime holds it. */
export interface Doc {
  mtpc: number;
  objects: Obj[];
  functions: Fn[];
  /** The types of the file, by the index that a value of an interface names. */
  types: Type[];
}

/** The parts of a file that load reads. Its schema has been checked. */
interface File {
  mtpc: number;
  types: unknown[];
  defaults: Record<string, Record<string, Attribute>>;
  functions: { name: string; params: [string, number][]; result: number; body: unknown; doc?: string }[];
  objects: Record<string, unknown>[];
}

export const SPEC_VERSION = 1;

/** Whether a container rejects every write: it is const or bound. */
export function isFixed(p: Attribute): boolean {
  return !("free" in p || "free-from" in p);
}

/** Each type of the file, in its order, in the form that the runtime holds. */
function typesOf(written: unknown[]): Type[] {
  const out: Type[] = [];
  const at = (i: unknown) => out[i as number]!;
  for (const t of written) {
    if (typeof t === "string") {
      out.push(t);
      continue;
    }
    const [form, ...parts] = t as [string, ...unknown[]];
    if (form === "list") out.push({ list: at(parts[0]) });
    else if (form === "modular") out.push({ refine: at(parts[0]), constraints: [["wrap", parts[1], parts[2]]] });
    else if (form === "where") out.push({ refine: at(parts[0]), constraints: parts[1] as Constraint[] });
    else if (form === "function") out.push({ func: (parts[0] as number[]).map(at), result: at(parts[1]) });
    else if (form === "object") out.push({ object: parts[0] as string });
    else {
      const members = parts.map(at);
      const others = members.filter((m) => m !== "none");
      const inner: Type = others.length === 1 ? others[0]! : { tagged: members };
      out.push(others.length < members.length ? { union: [inner, "none"] } : inner);
    }
  }
  return out;
}

/** A written container reference as a pair. x and y are the items 0 and 1 of a point. */
export function targetOf(ref: unknown): Target {
  const [id, attr, ...keys] = ref as [number, string | null, ...(string | number)[]];
  const index = (k: string | number) => (k === "x" ? 0 : k === "y" ? 1 : k);
  return [id, keys.length === 0 ? attr : `${attr ?? ""}${keys.map((k) => `[${index(k)}]`).join("")}`];
}

class Loader {
  private types: Type[];

  constructor(private file: File) {
    this.types = typesOf(file.types);
  }

  load(): Doc {
    return {
      mtpc: this.file.mtpc,
      types: this.types,
      objects: this.file.objects.map((o) => this.entry(o)),
      functions: this.file.functions.map((f) => ({
        ...f,
        params: f.params.map(([name, t]) => ({ name, type: this.types[t]! })),
        result: this.types[f.result]!,
        body: this.expr(f.body),
      })),
    };
  }

  private container(c: unknown): Attribute {
    const out = { ...(c as Attribute) };
    out.type = this.types[(c as { type: number }).type]!;
    for (const form of ["free-from", "const-from", "bound"] as const) if (out[form]) out[form] = this.expr(out[form]);
    return out;
  }

  private containers(cs: unknown): Record<string, Attribute> {
    return Object.fromEntries(Object.entries(cs as object).map(([k, c]) => [k, this.container(c)]));
  }

  /** An expression with the type itself in place of each index of a type. */
  private expr(e: unknown): Expr {
    const [form, t, ...parts] = e as [string, number, ...unknown[]];
    const type = this.types[t]!;
    const x = (part: unknown) => this.expr(part);
    const all = (xs: unknown) => (xs as unknown[]).map(x);
    const maybe = (part: unknown) => (part === null ? null : x(part));
    switch (form) {
      case "value":
      case "read":
      case "object":
      case "local":
      case "function":
        return [form, type, ...parts];
      case "let":
        return [form, type, (parts[0] as [string, unknown][]).map(([n, v]) => [n, x(v)]), x(parts[1])];
      case "text":
        return [form, type, (parts[0] as unknown[]).map((p) => (typeof p === "string" ? p : [x((p as unknown[])[0]), (p as unknown[])[1]]))];
      case "rec":
        return [form, type, parts[0], this.containers(parts[1])];
      case "part":
        return [form, type, x(parts[0]), typeof parts[1] === "string" ? parts[1] : x(parts[1])];
      case "spread":
        return [form, type, x(parts[0]), parts[1]];
      case "is":
        return [form, type, x(parts[0]), this.types[parts[1] as number]];
      case "fn":
        return [form, type, (parts[0] as [string, number][]).map(([name, p]) => ({ name, type: this.types[p]! })), x(parts[1])];
      case "call": {
        const named = Object.fromEntries(Object.entries(parts[2] as object).map(([k, v]) => [k, x(v)]));
        return [form, type, Array.isArray(parts[0]) ? x(parts[0]) : parts[0], all(parts[1]), named];
      }
      case "random":
        return [form, type, parts[0], parts[1], targetOf(parts[2]), all(parts[3]), all(parts[4] ?? [])];
      case "move": {
        const m = parts[0] as Record<string, unknown>;
        const target = m.target === null ? null : (m.target as unknown[]).map(targetOf);
        return [form, type, { ...m, target, to: maybe(m.to), ease: maybe(m.ease), path: maybe(m.path) }];
      }
      case "with-lag": {
        const g = parts[0] as Record<string, unknown>;
        const d = g.defaults as Record<string, unknown>;
        return [form, type, { ...g, defaults: { ...d, ease: maybe(d.ease) }, members: all(g.members) }];
      }
      default:
        return [form, type, ...all(parts)];
    }
  }

  private entry(o: Record<string, unknown>): Obj {
    const kind = o.kind as string;
    const shared = this.file.defaults[kind] ?? {};
    const attrs = this.containers({ ...shared, ...(o.attrs as object) });
    const out = { ...o, attrs } as unknown as Obj;
    if (o.exists) out.exists = this.container(o.exists);
    if (kind === "movement") {
      out.movementValue = this.expr(o.value);
      delete out.value;
    } else if (o.value) out.value = this.container(o.value);
    for (const k of ["target", "low", "high"] as const) if (o[k]) out[k] = (o[k] as unknown[]).map(targetOf);
    for (const k of ["formula", "effect", "movement"] as const) if (o[k]) out[k] = this.expr(o[k]);
    if (o.items) out.items = (o.items as unknown[]).map((i) => this.expr(i));
    if (o.guards) {
      out.guards = (o.guards as Record<string, unknown>[]).map((g) => ({
        container: targetOf(g.container),
        op: g.op as Guard["op"],
        limit: this.expr(g.limit),
        ...(g.exists ? { exists: this.container(g.exists) } : {}),
      }));
    }
    if (o.options) {
      out.options = (o.options as Record<string, unknown>[]).map((p) => ({
        value: this.container(p.value),
        label: p.label === null ? null : this.container(p.label),
        ...(p.exists ? { exists: this.container(p.exists) } : {}),
      }));
    }
    return out;
  }
}

/** A file whose schema has been checked, as the runtime holds it. */
export function load(file: unknown): Doc {
  return new Loader(file as File).load();
}
