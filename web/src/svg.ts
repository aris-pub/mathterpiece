// Draws a canvas as SVG. The scene has y pointing up and SVG has y pointing down, so the whole
// scene is flipped once at the top, and text is flipped back so its letters stay upright. Each
// group and instance is a <g> with its own frame (docs/reference.md, "Coordinates").
import { arcPath, ringPath } from "./arc.ts";
import { Ref, apply, compose, invert } from "./builtins.ts";
import { curvePath } from "./curve.ts";
import { drawnPart, outlineOf, outlinePath } from "./outline.ts";
import type { Bounds } from "./bounds.ts";
import { Rec, type Runtime, cssVariable } from "./runtime.ts";

const NS = "http://www.w3.org/2000/svg";
const FLIP = [1, 0, 0, -1, 0, 0];

function matrix(m: number[]): string {
  return `matrix(${m.join(" ")})`;
}

/**
 * The SVG's view box, and the transform from scene coordinates to the SVG's own. fitted is the
 * box [x, y, width, height] that a copy of a canvas with no view box of its own shows; without
 * it, such a canvas shows the box of its shapes with each text at its position.
 */
export function viewOf(rt: Runtime, canvas: number, fitted?: number[]): { box: number[]; toUser: number[] } {
  const v = (a: string) => rt.value(canvas, a) as number;
  // The box is in the coordinates of the scene, before its frame, so what is shown is the box around
  // its corners after the frame.
  const own = sceneFrame(rt);
  const [x0, y0, w0, h0] = (fits(rt, canvas) ? (fitted ?? fitBox(rt, canvas)) : [v("x"), v("y"), v("width"), v("height")]) as [
    number,
    number,
    number,
    number,
  ];
  const corners = [
    [x0, y0],
    [x0 + w0, y0],
    [x0, y0 + h0],
    [x0 + w0, y0 + h0],
  ].map((c) => apply(own, c) as number[]);
  const x = Math.min(...corners.map((c) => c[0]!));
  const y = Math.min(...corners.map((c) => c[1]!));
  const width = Math.max(...corners.map((c) => c[0]!)) - x;
  const height = Math.max(...corners.map((c) => c[1]!)) - y;
  // The frame of the canvas applies after that of the scene, as the frame of a group that held the
  // scene would, and does not change the box (docs/spec/page-interface.md, rule canvas-frame).
  return { box: [x, -(y + height), width, height], toUser: compose(own, rt.frameOf(canvas), FLIP) };
}

/** Whether a canvas has no box of its own, and shows that of its shapes (rule canvas-fit). */
export function fits(rt: Runtime, canvas: number): boolean {
  return !rt.has(canvas, "width");
}

// The margin around the box of a canvas's shapes, on each side, as a share of the box's larger
// side, so that a line along an axis gets one across it too.
const MARGIN = 0.05;
// The square that a canvas shows around shapes of no size, and around none at all: as large as
// the view box from -10 to 10.
const EMPTY = 20;

/**
 * The box [x, y, width, height], in the scene's own coordinates, that a copy of a canvas with no
 * view box of its own shows: the box around the shapes that its items give now, with a margin.
 * svg is the copy drawn with the box that this gives without svg. A text's size on
 * screen is fixed, so its size in the scene follows the box: the box is the smallest that holds
 * each text as the copy draws it with that box. Without svg, or when no box holds them, as when a
 * text is wider than the copy, each text counts by its position.
 */
export function fitBox(rt: Runtime, canvas: number, svg?: SVGSVGElement): number[] {
  const ids = rt.objects[canvas]!.items!.flatMap((e) => shapesOf(rt.evaluate(e)));
  const texts = svg ? drawnTexts(svg) : new Map<number, TextDrawn>();
  // The box with each text grown about its position by a share of its size as drawn.
  const grown = (by: number) =>
    framed(
      rt.shownBox(ids, (id) => {
        const t = texts.get(id);
        return t ? (t.box.map((n, j) => t.at[j % 2]! + (n - t.at[j % 2]!) * by) as Bounds) : null;
      }),
    );
  const positions = grown(0);
  if (!svg || texts.size === 0) return positions;
  const viewBox = (box: number[]) => viewOf(rt, canvas, box).box;
  const laidOut = (box: number[]): Size => {
    svg.setAttribute("viewBox", viewBox(box).join(" "));
    return layoutSize(svg);
  };
  const first = laidOut(positions);
  const drawn = unitsIn(viewBox(positions), first);
  // The smallest box that holds the texts in an SVG of a size, if there is one: each round draws the
  // texts at the scale of the last box, which can only grow the box.
  const holding = (size: Size): number[] | null => {
    let by = 0;
    let box = positions;
    for (let round = 0; round < 200; round++) {
      const next = unitsIn(viewBox(box), size) / drawn;
      if (Math.abs(next - by) <= 1e-9 * next) return box;
      by = next;
      box = grown(by);
    }
    return null;
  };
  // The CSS of the page can make a side of the SVG follow the shape of the view box. A side that
  // changes with another box is such a side, and does not limit the box.
  const second = laidOut(grown(1));
  const follows = first.map((n, k) => Math.abs(n - second[k]!) > 0.1);
  let size = follows[0] && follows[1] ? second : (first.map((n, k) => (follows[k] ? Infinity : n)) as Size);
  for (let round = 0; round < 4; round++) {
    const box = holding(size);
    if (!box) return positions;
    // A side can follow the view box up to a limit, such as a max-height, so the box is tried.
    const got = laidOut(box);
    if (Math.abs(unitsIn(viewBox(box), got) / unitsIn(viewBox(box), size) - 1) < 1e-3) return box;
    size = got;
  }
  return positions;
}

// A text as drawn: its box [left, bottom, right, top] and its position, in the scene's own
// coordinates.
interface TextDrawn {
  box: number[];
  at: number[];
}

// The texts a copy draws, by id, measured on the page. A text inside a fixed-size group counts
// with its group, and a stand-in is not the shape.
function drawnTexts(svg: SVGSVGElement): Map<number, TextDrawn> {
  const out = new Map<number, TextDrawn>();
  const top = svg.querySelector(":scope > g") as SVGGElement | null;
  // Not getScreenCTM, which in Safari 26 on iOS leaves out the CSS transforms around the SVG
  // (mtp-fuy1, WebKit bug 308970). The map from the SVG to the screen would apply to the group
  // and to each text alike and cancel, so the maps to the SVG's own coordinates give the same.
  const toSvg = top?.getCTM?.();
  if (!top || !toSvg) return out;
  const back = invert([toSvg.a, toSvg.b, toSvg.c, toSvg.d, toSvg.e, toSvg.f]);
  for (const el of top.querySelectorAll<SVGTextElement>("text[data-mtp-id]")) {
    if (el.closest("[data-mtp-fixed-size]") || el.hasAttribute("data-mtp-stand-in")) continue;
    const b = el.getBBox?.();
    const m = el.getCTM?.();
    if (!b || !m || (b.width === 0 && b.height === 0)) continue;
    const to = compose([m.a, m.b, m.c, m.d, m.e, m.f], back);
    const corners = [
      [b.x, b.y],
      [b.x + b.width, b.y],
      [b.x, b.y + b.height],
      [b.x + b.width, b.y + b.height],
    ].map((c) => apply(to, c) as number[]);
    const xs = corners.map((c) => c[0]!);
    const ys = corners.map((c) => c[1]!);
    const box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    out.set(Number(el.getAttribute("data-mtp-id")), { box, at: apply(to, [0, 0]) as number[] });
  }
  return out;
}

// A box [left, bottom, right, top], or none, as a view box [x, y, width, height] with its margin.
function framed(box: number[] | null): number[] {
  if (box === null) return [-EMPTY / 2, -EMPTY / 2, EMPTY, EMPTY];
  const [l, b, r, t] = box as [number, number, number, number];
  const [w, h] = [r - l, t - b];
  if (w === 0 && h === 0) return [l - EMPTY / 2, b - EMPTY / 2, EMPTY, EMPTY];
  const m = MARGIN * Math.max(w, h);
  return [l - m, b - m, w + 2 * m, h + 2 * m];
}

function sceneFrame(rt: Runtime): number[] {
  const scene = rt.objects.findIndex((o) => o.kind === "scene");
  return scene >= 0 ? rt.frameOf(scene) : [1, 0, 0, 1, 0, 0];
}

/**
 * How far the reader has zoomed (scale) and panned (dx, dy, in the SVG's own units) a canvas:
 * the canvas's own state, which writes nothing in the model.
 */
export interface Look {
  scale: number;
  dx: number;
  dy: number;
}

/** The view box the reader sees: the author's, zoomed about its center and moved. */
export function lookBox(box: number[], look?: Look): number[] {
  if (!look) return box;
  const [x, y, w, h] = box as [number, number, number, number];
  const [width, height] = [w / look.scale, h / look.scale];
  return [x + w / 2 + look.dx - width / 2, y + h / 2 + look.dy - height / 2, width, height];
}

/**
 * An element as drawing wants it: its tag, attributes, style, text and children. A canvas is
 * drawn as these first, and the SVG on the page is then changed only where they differ from what
 * it shows, so a change to one shape does not make the browser lay out every other one again.
 */
interface Drawn {
  tag: string;
  attrs: Record<string, string>;
  style: Record<string, string>;
  children: Drawn[];
  text: string | null;
}

function node(tag: string, attrs: Record<string, unknown> = {}): Drawn {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(attrs)) out[k] = String(v);
  return { tag, attrs: out, style: {}, children: [], text: null };
}

/**
 * What a canvas keeps between drawings: each shape's elements, with the runtime's clock when
 * they were drawn. A shape is drawn again only once something it is drawn from has changed
 * since (Runtime.touchedAt), or the canvas's units a pixel have.
 */
export class DrawMemo {
  shapes = new Map<number, { at: number; drawn: Drawn[] }>();
  units = Number.NaN;
  /** The SVG's size (layoutSize), when its canvas follows it as it changes: asking the page for it
   * while drawing would make the browser lay the page out first. */
  size: Size | null = null;
  /** The width over the height of the canvas's box when the size was measured. A box of another shape
   * can change the size. */
  aspect = Number.NaN;
}

/**
 * How a canvas draws the shapes that have an on-show or on-hide in it (mtp-7i3j): rt is what it
 * draws from, the scene with each stand-in in place of its shape. Such a shape is drawn as its
 * stand-in or its original, or not at all while hidden.
 */
export interface Showing {
  rt: Runtime;
  /** Whether the shape is one of them, or a container holding one. */
  around(id: number): boolean;
  governs(id: number): boolean;
  hidden(id: number): boolean;
  standIn(id: number): boolean;
  /** Runs work that draws a shape, with the scene as its stand-in sees it, if it has one. */
  drawing<T>(id: number, work: () => T): T;
  /** What a stand-in is moved by, after its own frame, by a move of the frame of a container around it. */
  carried(id: number, pixel: number): number[] | null;
  /** Whether the clip of a container cuts off stand-ins in it at another place than the scene has it. */
  parted(container: number): boolean;
  /** Whether the shape of the clip of a container is another one for a stand-in than in the scene. */
  recut(id: number, container: number): boolean;
  /** The frames around a shape inside a container, as they are for its stand-in. */
  within(id: number, container: number, pixel: number): number[];
}

interface Pass {
  rt: Runtime;
  showing: Showing | null;
  // Each drawing's marker and clip ids start with its SVG's own number.
  prefix: number;
  memo: DrawMemo | null;
  // How many scene units one screen pixel is, outside every fixed-size group.
  unitsPerPx: number;
  // The containers whose clip cuts off each shape in them by itself, with the units a pixel inside.
  parted: Map<number, number>;
}

// What each element on the page was last drawn as.
const DRAWN = new WeakMap<Element, Drawn>();
const prefixes = new WeakMap<SVGSVGElement, number>();
let svgs = 0;

/**
 * Draws a canvas: what it shows, and the shapes each of its items gives. shownBy gives the k-th
 * item's shapes and whether each is shown. A shape is not shown when the item no longer gives it
 * but its stand-in still hides. By default, shownBy gives the shapes that the item gives now, each
 * shown. memo keeps what is drawn for the next drawing of the same SVG. fitted is the box that the
 * copy shows, for a canvas with no view box of its own (fitBox).
 */
export function draw(
  rt: Runtime,
  canvas: number,
  svg?: SVGSVGElement,
  shownBy?: (k: number) => [number, boolean][],
  look?: Look,
  memo?: DrawMemo,
  showing?: Showing,
  fitted?: number[],
): SVGSVGElement {
  const out = svg ?? (document.createElementNS(NS, "svg") as SVGSVGElement);
  if (!prefixes.has(out)) prefixes.set(out, ++svgs);
  const { box: authors, toUser } = viewOf(rt, canvas, fitted);
  const box = lookBox(authors, look);
  setIfNew(out, "viewBox", box.join(" "));
  const shapes = rt.objects[canvas]!.items!.map((e, k): [number, boolean][] =>
    shownBy ? shownBy(k) : shapesOf(rt.evaluate(e)).map((id) => [id, true]),
  );
  background(rt, shapes.flatMap((ids) => ids.map(([id]) => id)), out);
  const top = node("g", { transform: matrix(toUser) });
  const aspect = authors[2]! / authors[3]!;
  if (memo?.size && memo.aspect !== aspect) Object.assign(memo, { size: layoutSize(out), aspect });
  const unitsPerPx = unitsPerPxOf(out, box, memo?.size ?? undefined);
  if (memo && memo.units !== unitsPerPx) {
    memo.shapes.clear();
    memo.units = unitsPerPx;
  }
  const pass: Pass = { rt: showing?.rt ?? rt, showing: showing ?? null, prefix: prefixes.get(out)!, memo: memo ?? null, unitsPerPx, parted: new Map() };
  const holders = new Set<Drawn>();
  for (const [id, shown] of shapes.flat()) {
    // A shape that holds one with an on-show or on-hide is drawn while that one's stand-in
    // hides, so that the stand-in is on the page.
    const around = showing?.around(id) ?? false;
    if (!around && !shown) continue;
    const [into, units] = holderOf(pass, id, top, unitsPerPx, holders);
    drawObject(pass, id, into.children, units, around ? shown : true);
  }
  placed = new Set();
  patchChildren(out, [top]);
  placed = new Set();
  return out;
}

function setIfNew(el: Element, attr: string, value: string): void {
  if (el.getAttribute(attr) !== value) el.setAttribute(attr, value);
}

/** The ids of the shapes a canvas item gives: one shape, none, or a list of them. */
export function shapesOf(v: unknown): number[] {
  if (v instanceof Ref) return [v.id];
  if (Array.isArray(v)) return v.flatMap(shapesOf);
  return [];
}

/** How many units of a view box one pixel is in an SVG of a size. The browser draws the whole view box
 * inside the SVG, so the side with less room for it decides. Until the SVG is on the page it has no
 * size; a canvas redraws once it has one. */
export function unitsIn(box: number[], [width, height]: Size): number {
  if (width === 0 || height === 0) return box[2]! / 640;
  const across = box[2]! / width;
  // A browser rounds a height that follows the width, to a 60th of a pixel or finer.
  return box[3]! / (height + 1 / 32) > across ? box[3]! / height : across;
}

// A CSS length on a shape inside the SVG is in the view box's units, so a style sized in screen
// pixels multiplies by --mtp-unit, the units a pixel.
function unitsPerPxOf(svg: SVGSVGElement, box: number[], size?: Size): number {
  const units = unitsIn(box, size ?? layoutSize(svg));
  if (svg.style.getPropertyValue("--mtp-unit") !== String(units)) svg.style.setProperty("--mtp-unit", String(units));
  return units;
}

/** A width and a height. */
export type Size = [number, number];

/**
 * The size of an SVG as the page lays it out: that of its content box, in CSS pixels before the
 * transforms and the zoom that the page puts on it, so that a page that scales a canvas scales
 * everything in it (docs/spec/scene.md, rule coordinates). [0, 0] while the page does not show the SVG.
 */
export function layoutSize(svg: SVGSVGElement): Size {
  // The computed size of a hidden SVG is the one that its style asks for. The width of its client box
  // is 0 then, but is otherwise rounded, and holds the padding.
  if (!svg.clientWidth) return [0, 0];
  const css = getComputedStyle(svg);
  const inner = (size: string, ...edges: string[]) =>
    Number.parseFloat(size) - (css.boxSizing === "border-box" ? edges.reduce((sum, edge) => sum + Number.parseFloat(edge), 0) : 0);
  return [
    inner(css.width, css.borderLeftWidth, css.borderRightWidth, css.paddingLeft, css.paddingRight),
    inner(css.height, css.borderTopWidth, css.borderBottomWidth, css.paddingTop, css.paddingBottom),
  ];
}

// The page's SVG made to show what is wanted, keeping each element that is still wanted: an
// element drawn with a data-mtp-id is kept for the same shape, one with an id for the same id, since
// Safari goes on drawing with a clip path whose id has changed, and any other for the next one of its
// tag.
// spare finds an element kept elsewhere for a shape, by tag and id.
type Spare = (key: string) => Element | undefined;
const keyOf = (d: Drawn): string | undefined => d.attrs["data-mtp-id"] ?? d.attrs.id;

function patchChildren(parent: Element, want: Drawn[], spare?: Spare): void {
  // Most often the elements are the ones wanted, in the same order: those are changed in place.
  const children = parent.children;
  let start = 0;
  for (; start < want.length && start < children.length; start++) {
    const el = children[start]!;
    const was = DRAWN.get(el);
    const d = want[start]!;
    if (!was || was.tag !== d.tag || keyOf(was) !== keyOf(d)) break;
    patch(el, d);
  }
  if (start === want.length && start === children.length) return;
  const keyed = new Map<string, Element[]>();
  const loose = new Map<string, Element[]>();
  // A shape that is partly drawn is inside a <g> (data-mtp-drawn), so the shapes inside those
  // are kept as well.
  const inner = new Map<string, Element[]>();
  const add = (pool: Map<string, Element[]>, k: string, el: Element) => {
    const list = pool.get(k);
    if (list) list.push(el);
    else pool.set(k, [el]);
  };
  for (const el of Array.from(children).slice(start)) {
    const was = DRAWN.get(el);
    if (!was) continue;
    const id = keyOf(was);
    if (id === undefined) add(loose, was.tag, el);
    else add(keyed, `${was.tag}#${id}`, el);
    if (was.attrs["data-mtp-drawn"] === undefined) continue;
    for (const c of Array.from(el.children)) {
      const w = DRAWN.get(c);
      const cid = w?.attrs["data-mtp-id"];
      if (cid !== undefined) add(inner, `${w!.tag}#${cid}`, c);
    }
  }
  const find: Spare = (k) => take(keyed.get(k)) ?? take(inner.get(k)) ?? spare?.(k);
  want.forEach((d, i) => {
    if (i < start) return;
    const id = keyOf(d);
    let el = id === undefined ? take(loose.get(d.tag)) : find(`${d.tag}#${id}`);
    if (el) patch(el, d, find);
    else el = create(d, find);
    const at = parent.children[i];
    if (at !== el) parent.insertBefore(el, at ?? null);
  });
  while (parent.children.length > want.length) parent.lastElementChild!.remove();
}

// The elements drawing has already given a place this time, which no other place may take.
let placed = new Set<Element>();

function take(pool: Element[] | undefined): Element | undefined {
  while (pool?.length) {
    const el = pool.shift()!;
    if (!placed.has(el)) return el;
  }
  return undefined;
}

// Whether an element's children are already drawn as wanted, as when every shape in a group of
// thousands is kept.
function showing(el: Element, want: Drawn[]): boolean {
  const children = el.children;
  if (children.length !== want.length) return false;
  for (let i = 0; i < want.length; i++) if (DRAWN.get(children[i]!) !== want[i]) return false;
  return true;
}

let made = 0;

/** How many elements drawing has made: none new means each one drawn before is still there. */
export function elementsMade(): number {
  return made;
}

function create(d: Drawn, spare?: Spare): Element {
  made++;
  const el = document.createElementNS(NS, d.tag);
  placed.add(el);
  for (const [k, v] of Object.entries(d.attrs)) setAttr(el, k, v);
  const style = (el as SVGElement).style;
  for (const [k, v] of Object.entries(d.style)) style.setProperty(k, v);
  if (d.text !== null) el.textContent = d.text;
  for (const c of d.children) {
    const id = c.attrs["data-mtp-id"];
    const kept = id === undefined ? undefined : spare?.(`${c.tag}#${id}`);
    if (kept) patch(kept, c);
    el.appendChild(kept ?? create(c, spare));
  }
  DRAWN.set(el, d);
  return el;
}

function patch(el: Element, d: Drawn, spare?: Spare): void {
  placed.add(el);
  const was = DRAWN.get(el)!;
  if (was === d) return;
  for (const k in d.attrs) if (was.attrs[k] !== d.attrs[k]) setAttr(el, k, d.attrs[k]!);
  for (const k in was.attrs) if (!(k in d.attrs)) removeAttr(el, k);
  const style = (el as SVGElement).style;
  for (const k in d.style) if (was.style[k] !== d.style[k]) style.setProperty(k, d.style[k]!);
  for (const k in was.style) if (!(k in d.style)) style.removeProperty(k);
  if (d.text !== was.text) el.textContent = d.text ?? "";
  if ((d.children.length > 0 || was.children.length > 0) && !showing(el, d.children)) patchChildren(el, d.children, spare);
  DRAWN.set(el, d);
}

const XML_NS = "http://www.w3.org/XML/1998/namespace";

function setAttr(el: Element, k: string, v: string): void {
  if (k === "xml:space") el.setAttributeNS(XML_NS, k, v);
  else el.setAttribute(k, v);
}

function removeAttr(el: Element, k: string): void {
  if (k === "xml:space") el.removeAttributeNS(XML_NS, "space");
  else el.removeAttribute(k);
}

// Zoom changes what is sized in screen pixels on the page itself, and what each element was
// last drawn as with it, so the next drawing compares against what the page shows.
function setZoomed(el: Element, attr: string, value: string): void {
  el.setAttribute(attr, value);
  const was = DRAWN.get(el);
  if (was) DRAWN.set(el, { ...was, attrs: { ...was.attrs, [attr]: value } });
}

/**
 * Zooms a drawn canvas to a new look, as draw would draw it, without drawing its shapes again:
 * only the view box and what is sized in screen pixels change. Strokes need nothing, since SVG
 * keeps their widths on screen itself.
 */
export function zoom(rt: Runtime, canvas: number, svg: SVGSVGElement, look: Look, fitted?: number[]): void {
  const box = lookBox(viewOf(rt, canvas, fitted).box, look);
  svg.setAttribute("viewBox", box.join(" "));
  const unitsPerPx = unitsPerPxOf(svg, box);
  // What is inside a fixed-size group is already in pixels: only the group's scale changes.
  const fixed = (el: Element) => el.closest("[data-mtp-fixed-size]") !== null;
  for (const g of svg.querySelectorAll("g[data-mtp-fixed-size]")) {
    setZoomed(g, "transform", matrix(rt.local(Number(g.getAttribute("data-mtp-id")), true, unitsPerPx)));
  }
  for (const el of svg.querySelectorAll("text[data-mtp-id]")) {
    if (fixed(el)) continue;
    setZoomed(el, "font-size", fontSize(rt, Number(el.getAttribute("data-mtp-id")), unitsPerPx));
  }
  for (const m of svg.querySelectorAll("marker[data-mtp-head-px]")) {
    if (fixed(m)) continue;
    const size = String(Number(m.getAttribute("data-mtp-head-px")) * unitsPerPx);
    setZoomed(m, "markerWidth", size);
    setZoomed(m, "markerHeight", size);
  }
}

// Font sizes are in screen pixels, whatever the view box. A size of none is the size of the text
// around the canvas, which an em of the SVG element is.
function fontSize(rt: Runtime, i: number, unitsPerPx: number): string {
  const size = fontOf(rt, i)!.part("size") as number | null;
  return size === null ? `${unitsPerPx}em` : String(size * unitsPerPx);
}

// SVG has no background of its own, so the scene's background is the SVG element's.
function background(rt: Runtime, shown: number[], svg: SVGSVGElement): void {
  let root: number | undefined = shown[0];
  while (root !== undefined && rt.parent(root) !== null) root = rt.parent(root)!;
  const bg = root === undefined || rt.objects[root]!.kind !== "scene" ? null : rt.value(root, "background");
  if (bg === null) svg.style.removeProperty("background-color");
  else {
    const css = String(bg);
    if (svg.style.getPropertyValue("background-color") !== css) svg.style.setProperty("background-color", css);
  }
}

/** The element in which the members of a container are drawn, with its frame and its clip, and the
 * units a pixel in it. */
function holder(pass: Pass, i: number, unitsPerPx: number): [Drawn, number] {
  const rt = pass.rt;
  const g = node("g", { transform: matrix(rt.local(i, true, unitsPerPx)), "data-mtp-id": i });
  // Inside a fixed-size group one unit is one screen pixel, so what is sized in pixels inside
  // it needs no converting.
  const fixed = rt.isFixedSize(i);
  const inside = fixed ? 1 : unitsPerPx;
  if (fixed) g.attrs["data-mtp-fixed-size"] = "";
  const clip = rt.objects[i]!.clip;
  if (typeof clip === "number") clipTo(pass, i, clip, g, inside);
  return [g, inside];
}

/**
 * The element in which an item of a canvas is drawn, and the units a pixel in it. A shape in a
 * container is drawn with the frame and the clip of each container around it, also when the canvas
 * draws no other member of these (docs/spec/scene.md, rules frames and clips). holders has the
 * elements made for this: items of one container that follow each other share its element.
 */
function holderOf(pass: Pass, id: number, top: Drawn, unitsPerPx: number, holders: Set<Drawn>): [Drawn, number] {
  const rt = pass.rt;
  const around: number[] = [];
  for (let j = rt.parent(id); j !== null && rt.objects[j]!.kind !== "scene"; j = rt.parent(j)) around.unshift(j);
  let [into, units] = [top, unitsPerPx];
  for (const j of around) {
    const last = into.children.at(-1);
    if (last && holders.has(last) && last.attrs["data-mtp-id"] === String(j)) {
      into = last;
      if (rt.isFixedSize(j)) units = 1;
      continue;
    }
    const [g, inside] = holder(pass, j, units);
    holders.add(g);
    into.children.push(g);
    [into, units] = [g, inside];
  }
  return [into, units];
}

function drawObject(pass: Pass, i: number, into: Drawn[], unitsPerPx: number, shown = true): void {
  const rt = pass.rt;
  const o = rt.objects[i]!;
  if (o.kind === "scene") {
    for (const m of o.members ?? []) drawObject(pass, m, into, unitsPerPx, shown);
    return;
  }
  if (rt.holdsShapes(i)) {
    if (absent(rt, i)) return;
    const [g, inside] = holder(pass, i, unitsPerPx);
    for (const m of o.members ?? []) drawObject(pass, m, g.children, inside, shown);
    into.push(g);
    return;
  }
  const showing = pass.showing;
  if (showing?.governs(i)) {
    if (showing.hidden(i)) return;
    if (showing.standIn(i)) {
      // A stand-in changes with the clock, not with the scene, so it is never kept.
      const drawn = showing.drawing(i, () => (absent(rt, i) ? [] : shapeDrawn(pass, i, unitsPerPx)));
      for (const d of drawn) d.attrs["data-mtp-stand-in"] = "";
      into.push(...drawn);
      return;
    }
  } else if (!shown) {
    return;
  }
  // A shape cut off by itself is drawn as the stand-ins beside it are, with the clock.
  const memo = pass.memo && keepable(rt, i) && partedAround(pass, i).length === 0 ? pass.memo : null;
  const kept = memo?.shapes.get(i);
  if (kept && rt.touchedAt(i) <= kept.at) {
    into.push(...kept.drawn);
    return;
  }
  const drawn = absent(rt, i) ? [] : shapeDrawn(pass, i, unitsPerPx);
  memo?.shapes.set(i, { at: rt.clock, drawn });
  into.push(...drawn);
}

// Whether what a shape is drawn as follows only its own attributes, so can be kept until one of
// them changes: not in a row or a column, whose places follow the other members, and not a text,
// whose font is an entry of its own.
function keepable(rt: Runtime, i: number): boolean {
  const up = rt.parent(i);
  const placed = up !== null && ["row", "column"].includes(rt.objects[up]!.kind);
  return !placed && rt.objects[i]!.kind !== "text";
}

// A shape's heads, then the shape.
function shapeDrawn(pass: Pass, i: number, unitsPerPx: number): Drawn[] {
  const rt = pass.rt;
  const o = rt.objects[i]!;
  const out: Drawn[] = [];
  const el = shapeElement(rt, i, unitsPerPx);
  el.attrs["data-mtp-id"] = String(i);
  let own = rt.local(i);
  if (o.kind === "text") {
    const [x, y] = rt.value(i, "pos") as number[];
    // Text is placed at its anchor and flipped back upright there.
    own = compose(FLIP, [1, 0, 0, 1, x!, y!], own);
  }
  const carried = pass.showing?.carried(i, pass.unitsPerPx) ?? null;
  const at = carried === null ? own : compose(own, carried);
  if (o.kind === "text" || !isIdentity(at)) el.attrs.transform = matrix(at);
  const cut = cutOff(pass, i, own, out);
  if (cut !== null) el.attrs["clip-path"] = cut;
  paint(rt, i, el);
  const share = o.kind === "text" ? 1 : (rt.value(i, "drawn") as number);
  if (share >= 1) {
    heads(pass, i, el, out, unitsPerPx);
    out.push(el);
    return out;
  }
  const stroked = el.style.stroke !== "none";
  el.style.stroke = "none";
  if (share <= 0 || !stroked) {
    out.push(el);
    return out;
  }
  const line = outlineElement(rt, i, el, share);
  heads(pass, i, line, out, unitsPerPx);
  // The fill and the outline are faded together, as one shape, so the fill does not show
  // through the outline where they overlap.
  const g = node("g", { "data-mtp-drawn": "", opacity: el.attrs.opacity });
  delete el.attrs.opacity;
  delete line.attrs.opacity;
  g.children.push(el, line);
  out.push(g);
  return out;
}

/**
 * The part of a shape's outline drawn so far (mtp-ggsb), as a path of its own in the shape's
 * stroke, with the shape's dashes. It is not the whole outline cut short by a dash pattern with
 * pathLength, since with vector-effect a dash pattern is measured in screen pixels, and since the
 * shape's own dashes must stay. Its heads, markers on it, ride at its ends.
 */
function outlineElement(rt: Runtime, i: number, el: Drawn, share: number): Drawn {
  const kind = rt.objects[i]!.kind;
  const d = outlinePath(drawnPart(outlineOf(kind, (attr) => rt.value(i, attr)), share));
  const line = node("path", { d, "data-mtp-id": i, "data-mtp-outline": "" });
  for (const [k, v] of Object.entries(el.attrs)) {
    if (k.startsWith("stroke") || ["opacity", "transform", "clip-path", "vector-effect", "pointer-events"].includes(k)) line.attrs[k] = v;
  }
  line.style.fill = "none";
  line.style.stroke = paintCss(rt, i, "stroke");
  return line;
}

// A head is this many stroke widths long (mtp-brs), times the shape's head-size.
const HEAD_LENGTH = 5;

// Each kind, drawn in a 10 by 10 box with the line coming in from the left along y = 5. refX is
// the point put at the line's end: a little short of the tip, so the head covers the line's end.
const HEAD_SHAPES: Record<string, { refX: number; tag: string; attrs: Record<string, string>; stroked: boolean }> = {
  dart: { refX: 7.5, tag: "path", attrs: { d: "M0,0 L10,5 L0,10 L3,5 Z" }, stroked: false },
  curved: { refX: 7.5, tag: "path", attrs: { d: "M0,0 Q6,4.3 10,5 Q6,5.7 0,10 L2.5,5 Z" }, stroked: false },
  open: { refX: 9, tag: "path", attrs: { d: "M1,1 L9,5 L1,9" }, stroked: true },
  bar: { refX: 5, tag: "path", attrs: { d: "M5,0 L5,10" }, stroked: true },
  dot: { refX: 5, tag: "circle", attrs: { cx: "5", cy: "5", r: "3.5" }, stroked: false },
};

/**
 * The heads at a line's, a polyline's, a curve's or an arc's ends, as SVG markers in its stroke (mtp-brs).
 * Its stroke width is in screen pixels, which a marker does not follow, so each head is sized in
 * the view's units from its length in pixels, and zoom sizes it again. Several canvases may draw
 * the same shape on one page, so each head's id names its SVG as well as its shape.
 */
function heads(pass: Pass, i: number, el: Drawn, into: Drawn[], unitsPerPx: number): void {
  const rt = pass.rt;
  if (!["line", "polyline", "bezier", "arc"].includes(rt.objects[i]!.kind)) return;
  const stroke = paintCss(rt, i, "stroke");
  if (stroke === "none") return;
  const px = HEAD_LENGTH * (rt.value(i, "stroke-width") as number) * (rt.value(i, "head-size") as number);
  for (const end of ["start", "end"] as const) {
    const kind = rt.value(i, `head-${end}`) as string | null;
    const shape = kind === null ? undefined : HEAD_SHAPES[kind];
    if (!shape) continue;
    const id = `mtp-head-${pass.prefix}-${i}-${end}`;
    const marker = node("marker", {
      id,
      viewBox: "0 0 10 10",
      markerUnits: "userSpaceOnUse",
      markerWidth: px * unitsPerPx,
      markerHeight: px * unitsPerPx,
      refX: shape.refX,
      refY: "5",
      // The start's head points back, away from the line, as the end's points forward.
      orient: end === "start" ? "auto-start-reverse" : "auto",
      "data-mtp-head-px": px,
    });
    const mark = node(shape.tag, shape.attrs);
    mark.style.fill = shape.stroked ? "none" : stroke;
    mark.style.stroke = shape.stroked ? stroke : "none";
    if (shape.stroked) {
      // As wide as the line itself: the box is a tenth of the head's length on each side.
      mark.attrs["stroke-width"] = String(10 / HEAD_LENGTH);
      mark.attrs["stroke-linecap"] = "round";
      mark.attrs["stroke-linejoin"] = "round";
    }
    const opacity = String(rt.value(i, "stroke-opacity"));
    mark.attrs[shape.stroked ? "stroke-opacity" : "fill-opacity"] = opacity;
    marker.children.push(mark);
    into.push(marker);
    el.attrs[`marker-${end}`] = `url(#${id})`;
  }
}

// A shape declared T|none is not drawn when it is absent: while its exists-when does not hold, or
// when an attribute it needs is none. Fill, stroke and the heads may be none without it.
const MAY_BE_NONE = new Set(["fill", "stroke", "head-start", "head-end"]);

// Each kind of object's attributes that must not be none, found once.
const needed = new WeakMap<object, string[]>();

function absent(rt: Runtime, i: number): boolean {
  if (!rt.exists(i)) return true;
  const o = rt.objects[i]!;
  let attrs = needed.get(o);
  if (!attrs) {
    // An attribute whose type holds none, such as a parameter of a motif declared color|none,
    // may be none while the shape is drawn.
    attrs = Object.entries(o.attrs).flatMap(([attr, p]) =>
      !MAY_BE_NONE.has(attr) && !rt.mayBeNone(p.type) ? [attr] : [],
    );
    needed.set(o, attrs);
  }
  return attrs.some((attr) => rt.value(i, attr) === null);
}

/**
 * Clips a container's <g> to its clip shape (mtp-un2f). The clip path sits inside the <g>, in its
 * frame; SVG then also keeps the pointer from what it cuts off. Its id names its SVG and its
 * container, so several canvases may draw the same container on one page. While a move moves the
 * frame of the container for its stand-ins, each shape in it is cut off by itself (cutOff).
 */
function clipTo(pass: Pass, container: number, clip: number, g: Drawn, unitsPerPx: number): void {
  const id = `mtp-clip-${pass.prefix}-${container}`;
  g.children.push(clipPath(pass, clip, id, unitsPerPx));
  if (pass.showing?.parted(container)) pass.parted.set(container, unitsPerPx);
  else g.attrs["clip-path"] = `url(#${id})`;
}

function clipPath(pass: Pass, clip: number, id: string, unitsPerPx: number, back?: number[]): Drawn {
  const path = node("clipPath", { id });
  const el = shapeElement(pass.rt, clip, unitsPerPx);
  const own = pass.rt.local(clip);
  const at = back ? compose(own, back) : own;
  if (!isIdentity(at)) el.attrs.transform = matrix(at);
  path.children.push(el);
  return path;
}

/** The containers around a shape whose clip cuts off each shape in them by itself, from the outermost in. */
function partedAround(pass: Pass, i: number): number[] {
  const out: number[] = [];
  if (pass.parted.size === 0) return out;
  for (let j = pass.rt.parent(i); j !== null; j = pass.rt.parent(j)) if (pass.parted.has(j)) out.unshift(j);
  return out;
}

/**
 * The clip-path of a shape that is cut off by itself, or null for none. own is the transform of the
 * shape without what its stand-in is carried by. The clips are in the coordinates of the shape, which
 * a stand-in takes along, so each one is where the frame of its container is for the stand-in. The clip
 * path of a container also has that of the next container out as its own, and so the shape is drawn only
 * inside them all.
 */
function cutOff(pass: Pass, i: number, own: number[], into: Drawn[]): string | null {
  let outer: string | null = null;
  for (const j of partedAround(pass, i)) {
    const inside = compose(own, pass.showing!.within(i, j, pass.unitsPerPx));
    // With a scale of 0, nothing is drawn to cut off.
    if (inside[0]! * inside[3]! === inside[1]! * inside[2]!) return null;
    let id = `mtp-clip-${pass.prefix}-${j}`;
    if (outer !== null || !isIdentity(inside) || pass.showing!.recut(i, j)) {
      id += `-${i}`;
      const path = clipPath(pass, pass.rt.objects[j]!.clip!, id, pass.parted.get(j)!, invert(inside));
      if (outer !== null) path.attrs["clip-path"] = outer;
      into.push(path);
    }
    outer = `url(#${id})`;
  }
  return outer;
}

const isIdentity = (t: number[]): boolean => t.every((v, k) => v === [1, 0, 0, 1, 0, 0][k]);

// A list of points as SVG writes it. A long one, such as a path through thousands of points, is
// the same list until it is written, so its text is kept with it.
const pointTexts = new WeakMap<object, string>();
function pointsText(points: number[][]): string {
  let s = pointTexts.get(points);
  if (s === undefined) {
    s = points.map((p) => p.join(",")).join(" ");
    pointTexts.set(points, s);
  }
  return s;
}

function shapeElement(rt: Runtime, i: number, unitsPerPx: number): Drawn {
  const v = (attr: string) => rt.value(i, attr) as number;
  const o = rt.objects[i]!;
  switch (o.kind) {
    case "circle":
      return node("circle", { cx: v("x"), cy: v("y"), r: v("r") });
    case "rect":
      // A rect's position is its center.
      return node("rect", {
        x: v("x") - v("width") / 2,
        y: v("y") - v("height") / 2,
        width: v("width"),
        height: v("height"),
        rx: v("rx"),
        ry: v("ry"),
      });
    case "ellipse":
      return node("ellipse", { cx: v("x"), cy: v("y"), rx: v("rx"), ry: v("ry") });
    case "line": {
      const [x1, y1] = rt.value(i, "from") as number[];
      const [x2, y2] = rt.value(i, "to") as number[];
      return node("line", { x1, y1, x2, y2 });
    }
    case "triangle": {
      const corners = ["a", "b", "c"].map((c) => (rt.value(i, c) as number[]).join(","));
      return node("polygon", { points: corners.join(" ") });
    }
    case "polyline":
    case "polygon":
      return node(o.kind, { points: pointsText(rt.value(i, "points") as number[][]) });
    case "bezier": {
      const [from, to] = ["from", "to"].map((e) => rt.value(i, e) as number[]);
      return node("path", { d: curvePath(from!, rt.value(i, "controls") as number[][], to!) });
    }
    case "arc":
      return node("path", { d: arcPath(v("x"), v("y"), v("r"), v("from"), v("to")) });
    case "ring":
      return node("path", { d: ringPath(v("x"), v("y"), v("r"), v("width"), v("from"), v("to")) });
    case "text":
      return text(rt, i, unitsPerPx);
    default:
      throw new Error(`cannot draw a ${o.kind}`);
  }
}

function text(rt: Runtime, i: number, unitsPerPx: number): Drawn {
  const el = node("text");
  el.text = String(rt.value(i, "value"));
  // SVG would otherwise drop leading spaces and run spaces together; this keeps each one, and
  // shows a tab or a newline as a space.
  el.attrs["xml:space"] = "preserve";
  const anchor = rt.value(i, "halign");
  if (anchor === "middle" || anchor === "end") el.attrs["text-anchor"] = anchor as string;
  const baseline = { top: "hanging", middle: "central", bottom: "text-after-edge" }[rt.value(i, "valign") as string];
  if (baseline) el.attrs["dominant-baseline"] = baseline;
  el.attrs["font-size"] = fontSize(rt, i, unitsPerPx);
  for (const [part, css] of Object.entries(fontCss(rt, i))) el.style[`font-${part}`] = css;
  return el;
}

// Fill, stroke and their opacities mirror SVG: a color's alpha, fill-opacity and stroke-opacity
// multiply, and opacity fades the drawn shape as a whole.
function paint(rt: Runtime, i: number, el: Drawn): void {
  // A line, a polyline, a curve and an arc are paths with no inside, so their fill is never drawn.
  const open = ["line", "polyline", "bezier", "arc"].includes(rt.objects[i]!.kind);
  el.style.fill = open ? "none" : paintCss(rt, i, "fill");
  el.style.stroke = paintCss(rt, i, "stroke");
  const a = el.attrs;
  a["fill-opacity"] = String(rt.value(i, "fill-opacity"));
  a["stroke-opacity"] = String(rt.value(i, "stroke-opacity"));
  a.opacity = String(rt.value(i, "opacity"));
  a["stroke-width"] = String(rt.value(i, "stroke-width"));
  const dash = rt.value(i, "dash") as number[];
  a["stroke-dasharray"] = dash.length ? dash.join(" ") : "none";
  a["stroke-dashoffset"] = String(rt.value(i, "dash-offset"));
  a["stroke-linecap"] = String(rt.value(i, "line-cap"));
  a["stroke-linejoin"] = String(rt.value(i, "line-join"));
  // Stroke widths and dashes are in screen pixels, whatever the view box.
  a["vector-effect"] = "non-scaling-stroke";
  // A group's pointer-events reached its members when compiling, so only shapes carry it.
  if (rt.value(i, "pointer-events") === false) a["pointer-events"] = "none";
}

/** A paint as CSS: a color, or none. */
export function paintCss(rt: Runtime, i: number, attr: string): string {
  const v = rt.value(i, attr);
  return v === null ? "none" : String(v);
}

/** The font of a text or a readout, if it has one: an entry, or a font that an expression makes,
 * which has no name. */
function fontOf(rt: Runtime, i: number): { name: string | null; part: (label: string) => unknown } | null {
  const v = rt.value(i, rt.objects[i]!.kind === "text" ? "face" : "font") as Ref | Rec | null;
  if (v === null) return null;
  if (v instanceof Rec) return { name: null, part: (label) => v.read[label]!() };
  return { name: rt.objects[v.id]!["full-name"], part: (label) => rt.value(v.id, label) };
}

/** The size of the font of a readout, in pixels, or null for that of the text around it. */
export function readoutSize(rt: Runtime, i: number): number | null {
  const font = fontOf(rt, i);
  return font === null ? null : (font.part("size") as number | null);
}

/** The family, the style and the weight of the font of a text or a readout, each as CSS, when it
 * has one. The page may set each part of a font with a name through a custom property
 * (docs/spec/page-interface.md, rule page-custom-properties). */
export function fontCss(rt: Runtime, i: number): Record<string, string> {
  const font = fontOf(rt, i);
  const out: Record<string, string> = {};
  if (font === null) return out;
  const { name } = font;
  for (const part of ["family", "style", "weight"]) {
    const held = font.part(part);
    if (name !== null) out[part] = `var(${cssVariable(name)}-${part}${held === null ? "" : `, ${String(held)}`})`;
    else if (held !== null) out[part] = String(held);
  }
  return out;
}
