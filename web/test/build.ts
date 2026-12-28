// Builds a .mtpc of a few entries for a test, with each type written once in types, where the test
// writes it in place (docs/spec/compiled-format.md).
import type { Attribute, Type } from "../src/doc.ts";
import type { File } from "./file-runtime.ts";

type Json = unknown;
type Ref = [number, string | null];

/** An entry as a test writes it: its types in place, and only the members that matter to it. */
export type Entry = { kind: string; name: string | null; [member: string]: Json };

class Builder {
  types: Json[] = [];
  private ids = new Map<string, number>();

  type(t: Type): number {
    let written: Json = t;
    if (typeof t === "object") {
      if ("list" in t) written = ["list", this.type(t.list)];
      else if ("union" in t) written = ["union", this.type(t.union[0]), this.type("none")];
      else if ("tagged" in t) written = ["union", ...t.tagged.map((m) => this.type(m))];
      else if ("func" in t) written = ["function", t.func.map((p) => this.type(p)), this.type(t.result)];
      else if ("object" in t) written = ["object", t.object];
      else {
        const base = this.type(t.refine);
        const [first] = t.constraints;
        written = first?.[0] === "wrap" ? ["modular", base, first[1], first[2]] : ["where", base, t.constraints];
      }
    }
    const key = JSON.stringify(written);
    let id = this.ids.get(key);
    if (id === undefined) {
      id = this.types.length;
      this.ids.set(key, id);
      this.types.push(written);
    }
    return id;
  }

  container(c: Attribute): Json {
    const out: Record<string, Json> = { ...c, type: this.type(c.type) };
    for (const form of ["bound", "free-from", "const-from"]) if (out[form]) out[form] = this.expr(out[form] as Json[]);
    return out;
  }

  /** An expression whose types are in place. */
  expr(e: Json[]): Json[] {
    const [form, t, ...parts] = e;
    const type = this.type(t as Type);
    if (form === "value" || form === "read" || form === "object" || form === "local") return [form, type, ...parts];
    if (form === "call") return [form, type, parts[0], (parts[1] as Json[][]).map((x) => this.expr(x)), {}];
    if (form === "move") {
      const m = parts[0] as Record<string, Json>;
      return [form, type, { classes: ["movement"], ease: null, path: null, lag: null, ...m, to: m.to ? this.expr(m.to as Json[]) : null }];
    }
    return [form, type, ...parts.map((x) => this.expr(x as Json[]))];
  }

  containers(cs: Record<string, Attribute>): Record<string, Json> {
    return Object.fromEntries(Object.entries(cs).map(([k, c]) => [k, this.container(c)]));
  }

  entry(o: Entry): Json {
    const out: Record<string, Json> = { "full-name": o.name, classes: [], parent: null, ...o };
    out.attrs = this.containers((o.attrs ?? {}) as Record<string, Attribute>);
    if (o.value) out.value = this.container(o.value as Attribute);
    for (const k of ["effect", "movement", "formula"]) if (o[k]) out[k] = this.expr(o[k] as Json[]);
    if (o.items) out.items = (o.items as Json[][]).map((e) => this.expr(e));
    if (o.guards) out.guards = (o.guards as { limit: Json[] }[]).map((g) => ({ ...g, limit: this.expr(g.limit) }));
    if (o.options) {
      out.options = (o.options as { value: Attribute; label?: Attribute }[]).map((p) => ({
        value: this.container(p.value),
        label: p.label ? this.container(p.label) : null,
      }));
    }
    return out;
  }
}

/** A free value. */
export const free = (type: Type, value: unknown): Attribute => ({ type, free: value });
export const str = (value: string): Attribute => free("string", value);
export const num = (value: number): Attribute => free("real", value);
export const bool = (value: boolean): Attribute => free("bool", value);
export const none = (): Attribute => free({ union: ["real", "none"] }, null);
export const maybe = (value: number): Attribute => free({ union: ["real", "none"] }, value);

/** A variable at the top level. */
export function variable(name: string, type: Type, value: unknown): Entry {
  return { kind: "variable", name, value: free(type, value) };
}

/** A control, with the members that every control has. A target is written as one container. */
export function control(kind: string, name: string, keys: Record<string, unknown>): Entry {
  const { active, views, attrs, ...rest } = keys as { active?: Attribute; views?: number[]; attrs?: object };
  const own = rest as Record<string, unknown>;
  for (const k of ["target", "low", "high"]) if (own[k]) own[k] = [own[k]];
  return { kind, name, priority: null, guards: [], views: views ?? [], canvases: [], ...own, attrs: { active: active ?? bool(true), ...attrs } };
}

/** A listener of a view, with the members that it has. */
export function onView(kind: string, view: number): Entry {
  return { kind, name: null, parent: view, priority: null, guards: [], attrs: { active: bool(true) }, movement: move(null, null, 0) };
}

/** A guard of a writer. */
export function guard(container: Ref, op: ">=" | ">" | "<=" | "<", limit: number): object {
  return { container, op, limit: ["value", "real", limit] };
}

/** The expression of a movement of one container to a number. */
export function move(target: Ref | null, to: number | null, duration: number): Json[] {
  return ["move", { object: "movement" }, { target: target && [target], to: to === null ? null : ["value", "real", to], duration }];
}

const FRAME = { "shift-x": num(0), "shift-y": num(0), rotate: num(0), "scale-x": num(1), "scale-y": num(1) };

/** An empty scene. */
export function scene(name: string): Entry {
  return { kind: "scene", name, classes: ["scene"], members: [], attrs: { ...FRAME, background: free({ union: ["color", "none"] }, null) } };
}

/** A canvas that draws an entry of the scene. */
export function canvas(name: string, shown: number): Entry {
  return { kind: "canvas", name, zoom: [1, 1], items: [["object", { object: "scene" }, shown]], attrs: { ...FRAME, pan: bool(false) } };
}

/** A .mtpc of the given entries, each at its position. */
export function mtpc(...objects: Entry[]): File {
  const b = new Builder();
  const written = objects.map((o) => b.entry(o));
  return { mtpc: 1, types: b.types, defaults: {}, functions: [], objects: written };
}
