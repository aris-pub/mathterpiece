// The .mtpc the compiler writes (docs/spec/compiled-format.md, checked against
// docs/spec/mtpc.schema.json). Expressions are arrays: their operation, their type, then their parts.

export type Type =
  | string
  | { shape: string }
  | { named: string }
  | { component: string }
  | { interface: string; of?: Type }
  | { list: Type }
  | { func: Type[]; result: Type }
  | { union: [Type, "none"] }
  | { tagged: Type[] }
  | { refine: Type; constraints: Constraint[] };

export type Constraint = [string, ...unknown[]];

export type Expr = [string, Type, ...unknown[]];

export interface FreeAttribute {
  type: Type;
  free: unknown;
  fixed?: true;
  doc?: string;
}

export interface BoundAttribute {
  type: Type;
  bound: Expr;
  deps: [number, string | null][];
  fixed?: true;
  doc?: string;
}

/** free@expr: free, starting at the expression's value when the live model is built. */
export interface StartAttribute {
  type: Type;
  start: Expr;
  deps: [number, string | null][];
  fixed?: true;
  doc?: string;
}

export type Attribute = FreeAttribute | BoundAttribute | StartAttribute;

export interface Clamp {
  target: [number, string | null];
  op: ">=" | ">" | "<=" | "<";
  limit: Attribute;
  // A guard made by a copy of a foreach whose count is known only while drawing: true while the
  // copy exists. While it is false, the guard limits nothing.
  "copy-exists"?: Attribute;
}

export type Step =
  | ["move", [number, string | null], number, number, unknown]
  | ["wait", number]
  | ["at-once" | "in-order", ...Step[]]
  | ["loop", number | null, Step]
  | ["if", Attribute, Step, Step];

export interface Obj {
  kind: string;
  type: Type;
  access: "scene" | "page";
  name: string | null;
  /** The declaration's doc@'text', for the illustrator and the author. */
  doc?: string;
  value?: Attribute;
  token?: boolean;
  /** The let name a variable the compiler made holds the value of, read once per change. */
  let?: string;
  /** Whether the copy of a foreach that declares the object exists now. While it does not, the
   * object is none and takes no writes (docs/mtpc.md, "Objects"). */
  "copy-exists"?: Attribute;
  // A font's parts read from another font: the part, and that font's id.
  links?: Record<string, number>;
  attrs?: Record<string, Attribute>;
  members?: number[];
  /** A container's clip: a shape in its frame, never drawn, that its members are drawn inside. */
  clip?: number;
  /** A group whose members are measured in screen pixels around its position (mtp-ggs). */
  "fixed-size"?: boolean;
  of?: string;
  // transitions
  from?: Attribute | null;
  to?: Attribute | null;
  duration?: number | null;
  ease?: unknown;
  path?: unknown;
  // animations
  steps?: Step;
  // A play's name for each step (docs/mtpc.md, "Objects").
  labels?: string[];
  // The canvases a control belongs to, which must be ready before it takes input.
  canvases?: number[];
  // components
  animation?: number | null;
  conditions?: Clamp[];
  target?: [number, string | null] | null;
  // on-drag and on-pointermove: the move's to, which reads the name pointer (mtp-r6al).
  map?: Attribute;
  shape?: number;
  // A formula's LaTeX; a term's name in it and its formula; the formula a display shows, and
  // whether inside a paragraph or as a block (mtp-bz6h).
  tex?: string;
  term?: string;
  formula?: number;
  // A display: inside a paragraph or as a block.
  as?: "inline" | "block";
  // A range slider's two targets.
  low?: [number, string | null];
  high?: [number, string | null];
  // A select's or a multi-select's options, in the order of the source: each a value, with a
  // label, plain or a TeX string, when it has one. An option made by a copy of a foreach whose
  // count is known only while drawing has "copy-exists", and is not shown while it is false.
  options?: { value: Attribute; label?: Attribute; "copy-exists"?: Attribute }[];
  // on-view, on-ready, on-live, on-quiet: the view it listens to.
  view?: number;
  rest?: number;
  // A listener or a control: the views it belongs to, when its source names them (mtp-2juu.1).
  in?: number[];
  // A row or a column: how it places its members (mtp-50n).
  layout?: { axis: "row" | "column"; gap: Attribute; align: Attribute } | null;
  active?: Attribute | null;
  // A writer's (priority n), from 1 to 1000, when it gives one (docs/concurrency-model.md).
  priority?: number;
  // on-click, on-release, on-dragstart, on-dragend, on-pointermove: whether the event stops at its shape.
  "stop-propagation"?: Attribute | null;
  // canvases: what each shows, in drawing order
  shows?: Shown[];
  transition?: number | null;
  // A canvas that gives no view box: each copy shows the box of its shapes, worked out on the page.
  fit?: true;
}

/** What a canvas shows: a shape's id, or an item that gives a shape, none or a list of them. */
export type Shown = number | Attribute;

/** A canvas's items that give what it shows, in order: the k-th is what shownBy(k) is about. */
export function itemsOf(view: Obj): Attribute[] {
  return (view.shows ?? []).filter((s): s is Attribute => typeof s !== "number");
}

export interface Param {
  name: string;
  type: Type;
  default?: unknown;
}

export interface Fn {
  params: Param[];
  result: Type;
  body: Expr;
}

export interface Doc {
  mtpc: number;
  types: unknown[];
  objects: Obj[];
  functions: Fn[];
  names: Record<string, number>;
  // Attribute values every shape of one kind has, by kind or instance:motif, left out of those
  // shapes (mtpc.md, "Shared attribute values").
  shared?: Record<string, Record<string, Attribute>>;
  // Each structured type, written once; where a type is written, a number is its position here
  // (mtpc.md, "Top level").
  "type-table"?: Type[];
}

export const SPEC_VERSION = 1;

export function isBound(p: Attribute): p is BoundAttribute {
  return "bound" in p;
}

export function isStart(p: Attribute): p is StartAttribute {
  return "start" in p;
}
