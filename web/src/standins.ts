// on-show and on-hide (docs/spec/lifecycle.md, rules stand-ins and stand-in-values). While one plays,
// its canvas draws a stand-in in place of the shape: a copy that canvas alone has, which no other view,
// writer or the scene sees, hears or reads. The movement moves the stand-in and never the scene. Each
// attribute of the stand-in follows the original's as the scene changes it: one that a move moves is
// the original's value plus an offset (for a color, a blend from the move's value to the original's),
// so the stand-in ends where the original is, and drawn is moved as it is. What depends on an attribute
// that a move moves is worked out again from the moved value (Runtime.supposing).
import type { Obj } from "./doc.ts";
import type { Scheduler } from "./animate.ts";
import { compose, invert, pointsMean } from "./builtins.ts";
import { moved } from "./correct.ts";
import { Player, type Stage, type StageMove } from "./player.ts";
import { type Placing, Runtime, type Slot, type Supposed, itemAt, itemOf, withItem } from "./runtime.ts";
import type { Showing } from "./svg.ts";
import { along } from "./transitions.ts";

// A shape is hidden (drawn 0 and opacity 0), shown as the scene gives it, or drawn by a stand-in
// while its on-show or on-hide plays.
type Phase = "shown" | "hidden" | "showing" | "hiding";

// The original's value as it is now, at an end of a blend.
const LIVE = Symbol("live");

// An attribute a stand-in has apart from the original's. For a list of points, an offset is that of each
// of its points.
type Own =
  | { kind: "value"; value: unknown }
  | { kind: "offset"; by: number | number[] }
  | { kind: "blend"; from: unknown; to: unknown; along: number };

type Snapshot = Map<string, unknown>;

// What a move of an attribute starts from: the stand-in's value then and the original's, as a writer
// reads them, whether the stand-in followed the original then, and how a writer writes the attribute.
interface Start {
  now: unknown;
  base: unknown;
  live: boolean;
  placing: Placing | null;
}

// What the moves of a play have made of the attributes of one entry, and the start of the last move of
// each.
interface Held {
  own: Map<string, Own>;
  starts: Map<string, Start>;
}

// What they have made of each container around some stand-ins. Stand-ins that started together share it.
// Others have their own, since another shape of the container may have no stand-in, or one of another
// play.
type Around = Map<number, Held>;

interface StandIn extends Held {
  around: Around;
  // A shape that has stopped existing is drawn as it last was.
  frozen: Last | null;
}

// The last values of a shape, of each container around it and of its clip, and those of the other
// containers from which a value that the on-hide changes was worked out.
interface Last {
  entries: Map<number, Snapshot>;
  others: Map<Slot, unknown>;
}

interface Play {
  listener: Obj;
  show: boolean;
  player: Player | null;
  time: number;
  leaves: Set<number>;
  // What the scene is supposed to hold for the stand-ins that share an Around.
  scenes: Map<Around, Seen>;
}

interface Seen extends Supposed {
  // The keys of the containers that the play moves, and those of them that already were.
  moved: Set<string>;
  // The state of the scene and of the stand-ins at which changed and values were worked out.
  evaluations: number;
  clock: number;
  turn: number;
  // Whether what is around a stand-in in a container is moved, by the container.
  framed: Map<number, boolean>;
}

interface State {
  phase: Phase;
  standIn: StandIn | null;
  play: Play | null;
}

const CORNERS: Record<string, string[]> = { line: ["from", "to"], bezier: ["from", "to"], triangle: ["a", "b", "c"] };
const LISTS: Record<string, string[]> = { polyline: ["points"], polygon: ["points"], bezier: ["controls"] };
// The two frame attributes that each of these stands for.
const PAIRS: Record<string, [string, string]> = { pos: ["x", "y"], shift: ["shift-x", "shift-y"] };
const fromPoints = (kind: string) => kind in CORNERS || kind in LISTS;

function plus(a: unknown, b: number | number[]): unknown {
  if (typeof a === "number" && typeof b === "number") return a + b;
  if (Array.isArray(a) && Array.isArray(b)) return a.map((x, k) => (x as number) + (b[k] ?? 0));
  return a;
}

/** Every point of a list plus an offset, or null for no list. */
const eachPlus = (points: unknown, by: number | number[]): unknown => (points as unknown[] | null)?.map((p) => plus(p, by)) ?? null;

const isPoint = (p: unknown): p is number[] => Array.isArray(p) && p.length === 2 && p.every((x) => typeof x === "number");

function minus(a: unknown, b: unknown): number | number[] {
  if (typeof a === "number" && typeof b === "number") return a - b;
  if (Array.isArray(a) && Array.isArray(b)) return a.map((x, k) => (x as number) - ((b[k] as number) ?? 0));
  return 0;
}

/** The offset, in the coordinates of a shape, of a stand-in that a writer sees at a distance d from the
 * shape. was is the offset that it had: with a frame that turns, a write to one coordinate changes both
 * numbers, and leaves the other coordinate that the writer reads as it was (rule point-writes). null
 * when a scale of 0 cannot be undone. */
function offsetIn(p: Placing, was: number[], d: number | number[]): number[] | null {
  if (p.back === null) return null;
  // The distance between two points does not depend on the shifts.
  const turned = (parts: typeof p.out, by: number[]): number[] => moved(parts.filter((part) => part.by !== "shift"), by as [number, number]);
  if (p.axis === null) return turned(p.back, d as number[]);
  const seen = p.turned ? turned(p.out, was) : [0, 0];
  seen[p.axis] = d as number;
  const by = turned(p.back, seen);
  if (!p.turned) by[1 - p.axis] = was[1 - p.axis]!;
  return by;
}

/** The on-show and on-hide of one canvas, and the stand-ins it draws while they play. */
export class Showings implements Showing {
  /** What the canvas draws from: the scene, with each stand-in in place of its shape. */
  readonly rt: Runtime;
  // The scene, with the last values of each shape that has stopped existing.
  private originals: Runtime;
  private listeners = new Map<number, { show: Obj[]; hide: Obj[] }>();
  // Each shape with an on-show or on-hide, and every container around one.
  private holding = new Set<number>();
  private states = new Map<number, State>();
  private plays = new Set<Play>();
  // The last values of each shown shape that may stop existing, for its frozen stand-in.
  private last = new Map<number, Last>();
  private frozen = new Map<number, Snapshot>();
  // The containers that each on-show and each on-hide moves, and what depends on them.
  private targets = new Map<Obj, string[]>();
  private reached = new Map<Obj, { evaluations: number; slots: Set<Slot> }>();
  // Counts the writes to the stand-ins.
  private turn = 0;
  // Whether the canvas has drawn its shapes once: the first time, they are as the scene gives them.
  private started = false;
  private ticking = false;

  constructor(
    private scene: Runtime,
    private canvas: number,
    private scheduler: Scheduler,
    private redraw: () => void,
  ) {
    this.originals = Object.create(scene) as Runtime;
    this.originals.value = (id: number, attr: string | null = null) => (attr === null ? scene.value(id, attr) : this.original(id, attr));
    const own = new Map<number, { show?: Obj; hide?: Obj }>();
    for (const o of scene.objects) {
      if ((o.kind !== "on-show" && o.kind !== "on-hide") || o.parent !== canvas) continue;
      const e = own.get(o.source!) ?? {};
      e[o.kind === "on-show" ? "show" : "hide"] = o;
      own.set(o.source!, e);
    }
    if (own.size === 0) {
      this.rt = scene;
      return;
    }
    const clips = new Set(scene.objects.flatMap((o) => (typeof o.clip === "number" ? [o.clip] : [])));
    scene.objects.forEach((o, i) => {
      if (scene.holdsShapes(i) || clips.has(i) || !("drawn" in o.attrs)) return;
      // The most specific wins: a shape's own listener, then its nearest container's.
      const show: Obj[] = [];
      const hide: Obj[] = [];
      for (let j: number | null = i; j !== null; j = scene.parent(j)) {
        const e = own.get(j);
        if (e?.show) show.push(e.show);
        if (e?.hide) hide.push(e.hide);
      }
      if (!show.length && !hide.length) return;
      this.listeners.set(i, { show, hide });
      this.states.set(i, { phase: "hidden", standIn: null, play: null });
      for (let j: number | null = i; j !== null; j = scene.parent(j)) this.holding.add(j);
    });
    this.rt = this.overlay();
  }

  // The scene as the canvas draws it: what is read of a shape drawn by a stand-in is the
  // stand-in's, and a frozen one exists still, with its last values.
  private overlay(): Runtime {
    const scene = this.scene;
    const rt = Object.create(scene) as Runtime;
    rt.value = (id: number, attr: string | null = null) => {
      if (attr === null) return scene.value(id, attr);
      const standIn = this.states.get(id)?.standIn;
      if (scene.supposed) return standIn && attr === "pointer-events" ? false : scene.value(id, attr);
      return standIn ? this.valueWith(standIn.own, id, attr) : this.original(id, attr);
    };
    rt.exists = (id: number) => scene.exists(id) || this.frozenAt(id) !== null;
    rt.local = (id: number, members = false, pixel = 0) => {
      if (!scene.supposed && this.frozenAt(id)) return Runtime.prototype.local.call(rt, id, members, pixel);
      return scene.local(id, members, pixel);
    };
    return rt;
  }

  /** Whether the canvas has any on-show or on-hide. */
  get any(): boolean {
    return this.listeners.size > 0;
  }

  around(id: number): boolean {
    return this.holding.has(id);
  }

  governs(id: number): boolean {
    return this.listeners.has(id);
  }

  hidden(id: number): boolean {
    return this.states.get(id)?.phase === "hidden";
  }

  standIn(id: number): boolean {
    return Boolean(this.states.get(id)?.standIn);
  }

  /** Whether an item's shape holds a stand-in still hiding, so the canvas keeps drawing it. */
  holds(id: number): boolean {
    for (const [leaf, s] of this.states) {
      if (s.phase !== "hiding") continue;
      for (let j: number | null = leaf; j !== null; j = this.scene.parent(j)) if (j === id) return true;
    }
    return false;
  }

  /** A shape's attribute as the canvas draws it, or null while the canvas does not draw it. */
  drawnAs(id: number, attr: string): unknown {
    if (this.hidden(id)) return null;
    return this.drawing(id, () => this.rt.value(id, attr));
  }

  /** Runs work that draws a shape, with the scene as its stand-in sees it, if it has one. */
  drawing<T>(id: number, work: () => T): T {
    return this.standIn(id) ? this.scene.supposing(this.seenBy(id), work) : work();
  }

  // The scene as the stand-in of a shape sees it: with what its play has moved.
  private seenBy(leaf: number): Seen {
    const { scene } = this;
    const state = this.states.get(leaf)!;
    const play = state.play!;
    const { around } = state.standIn!;
    let seen = play.scenes.get(around);
    if (!seen) {
      const moved = new Set(this.targetsOf(play.listener).filter((k) => this.leavesOf(play, Number(k.slice(0, k.indexOf(":")))).length > 0));
      const add = (id: number, held: Held) => {
        for (const attr of held.own.keys()) for (const k of scene.slotsOf(id, attr)) moved.add(k);
      };
      const others = new Map<Slot, unknown>();
      const all = new Set<Around>([around]);
      for (const l of play.leaves) {
        const s = this.states.get(l)!.standIn!;
        add(l, s);
        all.add(s.around);
        if (s.around === around) for (const [slot, v] of s.frozen?.others ?? []) others.set(slot, v);
      }
      for (const a of all) a.forEach((held, id) => add(id, held));
      const heldOf = (id: number): Held | undefined => {
        const other = this.states.get(id);
        if (other) return other.play === play ? other.standIn! : undefined;
        for (const a of all) if (a.has(id)) return a.get(id);
        return undefined;
      };
      seen = {
        moved,
        changed: new Set(),
        held: (s, value) => {
          const held = s.attr === null ? undefined : heldOf(s.id);
          return held ? this.moved(held.own, s.id, s.attr!, value) : value;
        },
        last: (s) => {
          const snap = this.frozenAt(s.id);
          return snap?.has(s.attr!) ? snap.get(s.attr!) : others.get(s);
        },
        alive: (id) => this.frozenAt(id) !== null,
        values: new Map(),
        kept: new Map(),
        evaluations: -1,
        clock: -1,
        turn: -1,
        framed: new Map(),
      };
      play.scenes.set(around, seen);
    }
    // What depends on what changes only when the scene works out a value again.
    if (seen.evaluations !== scene.evaluations) {
      seen.changed = scene.following(seen.moved);
      seen.framed.clear();
      seen.evaluations = scene.evaluations;
      seen.turn = -1;
    }
    if (seen.clock !== scene.clock || seen.turn !== this.turn) {
      seen.values.clear();
      seen.kept.clear();
      [seen.clock, seen.turn] = [scene.clock, this.turn];
    }
    return seen;
  }

  // The keys of the containers that the movement of an on-show or an on-hide writes to.
  private targetsOf(listener: Obj): string[] {
    let keys = this.targets.get(listener);
    if (!keys) {
      keys = new Player(this.scene, listener.movement!).targets.flatMap((t) => this.scene.slotsOf(Number(t.slice(0, t.indexOf(":"))), t.slice(t.indexOf(":") + 1)));
      this.targets.set(listener, keys);
    }
    return keys;
  }

  /**
   * Starts an on-show for each shape the canvas starts showing, and an on-hide for each it stops
   * showing, given the shapes its items give now. A shape with no on-show is shown at once, and
   * one with no on-hide hidden at once, as before (mtp-7i3j). Until the canvas is ready, shapes
   * are shown and hidden at once: on-show and on-hide play only after state 0 (the author,
   * 2026-11-14). So are they when a play or a stepper sets a state, and while the reader drags a
   * play's bars, which also ends every on-show and on-hide that plays, where its animation would
   * end.
   */
  follow(given: Set<number>): void {
    if (this.listeners.size === 0) return;
    const atOnce = !this.started || this.scene.unready.has(this.canvas) || this.scene.jumping;
    this.started = true;
    const starting = new Map<Obj, number[]>();
    const add = (l: Obj, leaf: number) => starting.set(l, [...(starting.get(l) ?? []), leaf]);
    for (const [leaf, l] of this.listeners) {
      const state = this.states.get(leaf)!;
      const exists = this.scene.exists(leaf);
      const drawn = state.phase === "shown" || state.phase === "showing";
      const wanted = exists && this.given(leaf, given);
      if (atOnce) {
        if (state.play || wanted !== drawn) this.settle(leaf, wanted ? "shown" : "hidden");
      } else if (wanted && !drawn) {
        const show = this.first(l.show);
        if (show) add(show, leaf);
        else this.settle(leaf, "shown");
      } else if (!wanted && drawn) {
        const hide = this.first(l.hide);
        if (hide) add(hide, leaf);
        else this.settle(leaf, "hidden");
      }
    }
    for (const [listener, leaves] of starting) this.start(listener, leaves);
    for (const [leaf, l] of this.listeners) {
      const phase = this.states.get(leaf)!.phase;
      if (!l.hide.length || (phase !== "shown" && phase !== "showing") || !this.scene.mayVanish(leaf)) continue;
      if (this.scene.exists(leaf)) this.last.set(leaf, this.snapshot(leaf, [...l.show, ...l.hide]));
    }
  }

  // A listener that a copy of a foreach makes triggers nothing while the copy does not exist (Rule
  // mtpc-exists).
  private first(listeners: Obj[]): Obj | undefined {
    return listeners.find((l) => this.scene.exists(this.scene.idOf(l)));
  }

  private given(leaf: number, given: Set<number>): boolean {
    for (let j: number | null = leaf; j !== null; j = this.scene.parent(j)) if (given.has(j)) return true;
    return false;
  }

  private snapshot(leaf: number, listeners: Obj[]): Last {
    const { scene } = this;
    const entries = new Map<number, Snapshot>();
    const others = new Map<Slot, unknown>();
    for (let j: number | null = leaf; j !== null; j = scene.parent(j)) {
      const o = scene.objects[j]!;
      if (o.kind === "scene") break;
      // The clip of a container goes with it, and is read as none once the container does not exist.
      for (const id of typeof o.clip === "number" ? [j, o.clip] : [j]) {
        const held: Snapshot = new Map(Object.keys(scene.objects[id]!.attrs).map((attr) => [attr, scene.value(id, attr)]));
        // The position of a line and the like is worked out from its points.
        if (fromPoints(scene.objects[id]!.kind)) for (const attr of ["pos", "x", "y"]) held.set(attr, scene.value(id, attr));
        entries.set(id, held);
        for (const l of listeners) scene.sources(scene.among(id, this.reachedBy(l)).filter((s) => s.bound), others);
      }
    }
    return { entries, others };
  }

  private reachedBy(listener: Obj): Set<Slot> {
    let known = this.reached.get(listener);
    if (known?.evaluations !== this.scene.evaluations) {
      known = { evaluations: this.scene.evaluations, slots: this.scene.following(this.targetsOf(listener)) };
      this.reached.set(listener, known);
    }
    return known!.slots;
  }

  // A newcomer on a shape cancels what played on its stand-in before, and starts from the
  // stand-in as it is: half drawn, half faded (the author, 2026-11-11).
  private start(listener: Obj, leaves: number[]): void {
    const show = listener.kind === "on-show";
    const play: Play = { listener, show, player: null, time: 0, leaves: new Set(), scenes: new Map() };
    // Stand-ins that shared what is around them, or that start now, go on sharing it. One that has
    // stopped existing sees other values of the scene than one that has not.
    const shared = [new Map<Around | null, Around>(), new Map<Around | null, Around>()] as const;
    const aroundAs = (was: Around | null, gone: boolean): Around => {
      const known = shared[gone ? 1 : 0];
      let around = known.get(was);
      if (!around) {
        around = new Map([...(was ?? [])].map(([id, held]) => [id, { own: new Map(held.own), starts: new Map() }]));
        known.set(was, around);
      }
      return around;
    };
    for (const leaf of leaves) {
      const state = this.states.get(leaf)!;
      this.leave(state, leaf);
      const exists = this.scene.exists(leaf);
      const frozen = exists ? null : (this.last.get(leaf) ?? state.standIn?.frozen ?? null);
      if (!exists && !frozen) {
        this.settle(leaf, "hidden");
        continue;
      }
      // Hidden is drawn 0 and opacity 0.
      const hidden = state.phase === "hidden";
      const around = aroundAs(state.standIn?.around ?? null, frozen !== null);
      state.standIn ??= {
        own: new Map<string, Own>(
          hidden
            ? [
                ["drawn", { kind: "value", value: 0 }],
                ["opacity", { kind: "value", value: 0 }],
              ]
            : [],
        ),
        starts: new Map(),
        around,
        frozen: null,
      };
      state.standIn.around = around;
      state.standIn.starts.clear();
      state.standIn.frozen = frozen;
      state.phase = show ? "showing" : "hiding";
      state.play = play;
      play.leaves.add(leaf);
    }
    this.refreeze();
    if (play.leaves.size === 0) return;
    play.player = new Player(this.scene, listener.movement!, [], 0, this.stage(play));
    this.plays.add(play);
    play.player.seek(0);
    if (play.player.done) this.finish(play);
    else this.tick();
  }

  private leave(state: State, leaf: number): void {
    const play = state.play;
    state.play = null;
    if (!play) return;
    play.leaves.delete(leaf);
    if (play.leaves.size === 0) this.plays.delete(play);
  }

  private settle(leaf: number, phase: "shown" | "hidden"): void {
    const state = this.states.get(leaf)!;
    this.leave(state, leaf);
    state.phase = phase;
    const was = state.standIn?.frozen;
    state.standIn = null;
    if (was) this.refreeze();
  }

  private finish(play: Play): void {
    for (const leaf of [...play.leaves]) this.settle(leaf, play.show ? "shown" : "hidden");
    this.plays.delete(play);
  }

  private refreeze(): void {
    this.frozen.clear();
    for (const s of this.states.values()) for (const [id, snap] of s.standIn?.frozen?.entries ?? []) this.frozen.set(id, snap);
  }

  private frozenAt(id: number): Snapshot | null {
    const snap = this.frozen.get(id);
    return !snap || this.scene.supposing(null, () => this.scene.exists(id)) ? null : snap;
  }

  // On-show and on-hide write only stand-ins, so they meet no writer of the scene: the canvas
  // moves them with the clock itself.
  private tick(): void {
    if (this.ticking || this.plays.size === 0) return;
    this.ticking = true;
    this.scheduler.addTicker((seconds) => {
      for (const play of [...this.plays]) {
        play.time += seconds;
        play.player!.seek(play.time);
        if (play.player!.done) this.finish(play);
      }
      this.redraw();
      this.ticking = this.plays.size > 0;
      return this.ticking;
    });
  }

  // The shapes of a play that an entry is, or is around.
  private leavesOf(play: Play, id: number): number[] {
    if (play.leaves.has(id)) return [id];
    return [...play.leaves].filter((leaf) => {
      for (let j: number | null = leaf; j !== null; j = this.scene.parent(j)) if (j === id) return true;
      return false;
    });
  }

  // What a play has made of an entry: for a container around several stand-ins, once for all that share it.
  private heldBy(play: Play, id: number): Held[] {
    if (play.leaves.has(id)) return [this.states.get(id)!.standIn!];
    return [...new Set(this.leavesOf(play, id).map((leaf) => this.states.get(leaf)!.standIn!.around))].map((around) => {
      let held = around.get(id);
      if (!held) around.set(id, (held = { own: new Map(), starts: new Map() }));
      return held;
    });
  }

  // What a play's moves move: the stand-ins of its shapes. A move of a container's attribute
  // moves each of its shapes in the play, each from its own value.
  private stage(play: Play): Stage {
    // The value of an attribute for a stand-in, as a writer reads it, not yet with what depends on others.
    const now = (held: Held, id: number, attr: string | null, placing: Placing | null) => {
      const scene = Object.create(this.originals) as Runtime;
      scene.value = (i: number, a: string | null = null) => this.valueWith(held.own, i, a!);
      return scene.outside(id, attr, placing);
    };
    return {
      moves: (id) => this.leavesOf(play, id).length > 0,
      value: (id, attr) => now(this.heldBy(play, id)[0]!, id, attr, this.originals.placing(id, attr)),
      rest: (id, attr) => this.originals.outside(id, attr),
      starts: (id, attr) => {
        const placing = this.originals.placing(id, attr);
        const base = this.originals.outside(id, attr, placing);
        for (const held of this.heldBy(play, id)) {
          const live = ![attr!, ...(PAIRS[attr!] ?? [])].some((a) => held.own.has(a));
          held.starts.set(attr!, { now: now(held, id, attr, placing), base, live, placing });
        }
      },
      write: (id, attr, value, move) => {
        this.turn++;
        for (const held of this.heldBy(play, id)) this.put(held, id, attr!, value, move);
      },
    };
  }

  // Whether the frame of a container around a stand-in is another one for it than in the scene.
  private framesMoved(leaf: number): boolean {
    const seen = this.seenBy(leaf);
    const parent = this.scene.parent(leaf);
    if (parent === null) return false;
    let moved = seen.framed.get(parent);
    if (moved === undefined) {
      moved = false;
      for (let j: number | null = parent; j !== null && !moved; j = this.scene.parent(j)) moved = this.scene.framedBy(j, seen.changed);
      seen.framed.set(parent, moved);
    }
    return moved;
  }

  /** What a stand-in is moved by, after its own frame, when the frame of a container around its shape is
   * another one for it than in the scene, and null when none is. The canvas draws the container where the
   * scene has it. pixel is as in Runtime.local. */
  carried(leaf: number, pixel: number): number[] | null {
    if (!this.standIn(leaf) || !this.scene.supposing(null, () => this.framesMoved(leaf))) return null;
    const around: number[] = [];
    for (let j = this.scene.parent(leaf); j !== null && this.scene.objects[j]!.kind !== "scene"; j = this.scene.parent(j)) around.push(j);
    const frames = () => compose(...around.map((j) => this.rt.local(j, true, pixel)));
    const drawn = this.scene.supposing(null, frames);
    // A container with a scale of 0 draws nothing, wherever its stand-ins are.
    if (drawn[0]! * drawn[3]! === drawn[1]! * drawn[2]!) return null;
    return compose(this.drawing(leaf, frames), invert(drawn));
  }

  /** Whether the clip of a container cuts off a stand-in in it at another place than the scene has it.
   * The stand-ins of one container may each be moved by a different amount, so each is then cut off by
   * itself. */
  parted(container: number): boolean {
    for (const [leaf, s] of this.states) {
      if (!s.standIn) continue;
      for (let j = this.scene.parent(leaf); j !== null; j = this.scene.parent(j)) {
        if (j === container) {
          if (this.framesMoved(leaf) || this.recut(leaf, container)) return true;
          break;
        }
      }
    }
    return false;
  }

  /** Whether the shape of the clip of a container is another one for a stand-in than in the scene. */
  recut(leaf: number, container: number): boolean {
    const clip = this.scene.objects[container]!.clip;
    return typeof clip === "number" && this.standIn(leaf) && this.scene.among(clip, this.scene.supposing(null, () => this.seenBy(leaf)).changed).length > 0;
  }

  /** The frames of the containers around a shape that are inside a container, from the nearest out, as
   * they are for the stand-in of the shape. */
  within(leaf: number, container: number, pixel: number): number[] {
    const steps: number[] = [];
    for (let j = this.scene.parent(leaf)!; j !== container; j = this.scene.parent(j)!) steps.push(j);
    return this.drawing(leaf, () => compose(...steps.map((j) => this.rt.local(j, true, pixel))));
  }

  private put(s: Held, leaf: number, attr: string, value: unknown, move: StageMove): void {
    const start = s.starts.get(attr);
    const from = start?.now;
    const to = move.toGiven ? move.to : start?.base;
    // Each shape of a spread moves between its own ends.
    const v = start === undefined ? value : move.between(from, to);
    if (start && start.placing !== null) {
      this.putPlaced(s, leaf, attr, v, start, start.placing, move);
      return;
    }
    const item = itemOf(attr);
    if (item) {
      // A write to the x or the y of a point is held as an offset from the point in the scene, as
      // the other writes to a stand-in are. A write to any other item is held as a new value.
      const held = item[0]!;
      const here = this.original(leaf, held);
      const was = s.own.get(held);
      if (typeof v === "number" && isPoint(here) && (!was || was.kind === "offset")) {
        const by = withItem(was?.by ?? [0, 0], item[1], minus(v, itemAt(here, item[1])));
        if (by !== undefined) s.own.set(held, { kind: "offset", by: by as number[] });
      } else {
        const whole = withItem(this.valueWith(s.own, leaf, held), item[1], v);
        if (whole !== undefined) s.own.set(held, { kind: "value", value: whole });
      }
      return;
    }
    // A move of duration 0 to a number or a point is an offset too, as every other move of one is.
    const jumps = move.moves === "jump" && !(typeof v === "number" || isPoint(v));
    if (jumps && !move.toGiven) {
      s.own.delete(attr);
      return;
    }
    if (attr === "drawn" || jumps || move.moves === "list") {
      s.own.set(attr, { kind: "value", value: v });
      return;
    }
    if (move.moves === "color") {
      const live = start?.live;
      s.own.set(attr, { kind: "blend", from: live ? LIVE : from, to: move.toGiven ? to : LIVE, along: Math.min(Math.max(move.along, 0), 1) });
      return;
    }
    const base = start?.base ?? this.original(leaf, attr);
    const kind = this.scene.objects[leaf]!.kind;
    if (fromPoints(kind) && (attr === "pos" || attr === "x" || attr === "y")) {
      // There is no offset from a position that is none.
      if (base === null) return;
      const d = minus(v, base);
      const was = this.offsetOf(s.own, leaf);
      this.movePoints(s.own, leaf, attr === "pos" ? (d as number[]) : attr === "x" ? [d as number, was[1]!] : [was[0]!, d as number]);
      return;
    }
    if (attr === "pos" || attr === "shift") {
      const d = minus(v, base) as number[];
      const [x, y] = attr === "pos" ? ["x", "y"] : ["shift-x", "shift-y"];
      s.own.set(x!, { kind: "offset", by: d[0]! });
      s.own.set(y!, { kind: "offset", by: d[1]! });
      return;
    }
    s.own.set(attr, { kind: "offset", by: minus(v, base) });
  }

  // A write of a point, a list of points or a coordinate of a point through the frames around it.
  private putPlaced({ own }: Held, leaf: number, attr: string, v: unknown, start: Start, p: Placing, move: StageMove): void {
    const whole = p.whole!;
    if ((typeof v === "number" || isPoint(v)) && itemOf(whole) === null) {
      // There is no offset from a point that is none.
      if (start.base === null) return;
      if (whole === "pos" && fromPoints(this.scene.objects[leaf]!.kind)) {
        const by = offsetIn(p, this.offsetOf(own, leaf), minus(v, start.base));
        if (by !== null) this.movePoints(own, leaf, by);
        return;
      }
      const parts = whole === "pos" ? ["x", "y"] : [whole];
      const offsets = parts.map((a) => own.get(a)).map((o) => (o?.kind === "offset" ? o.by : null));
      const was = parts.length === 2 ? offsets.map((by) => (by as number | null) ?? 0) : ((offsets[0] as number[] | null) ?? [0, 0]);
      const by = offsetIn(p, was, minus(v, start.base));
      if (by === null) return;
      if (parts.length === 2) parts.forEach((a, k) => own.set(a, { kind: "offset", by: by[k]! }));
      else own.set(whole, { kind: "offset", by });
      return;
    }
    if (move.moves === "jump" && !move.toGiven) {
      own.delete(attr);
      return;
    }
    // A list, and an item of one, is held as a new value.
    for (const [[, at], w] of this.rt.inside(leaf, attr, v, p)) {
      const item = itemOf(at);
      const held = item?.[0] ?? at!;
      const value = item ? withItem(this.valueWith(own, leaf, held), item[1], w) : w;
      if (value !== undefined) own.set(held, { kind: "value", value });
    }
  }

  // How far the position of a stand-in of a shape made of points is from the original's.
  private offsetOf(own: Map<string, Own>, id: number): number[] {
    const by = minus(this.valueWith(own, id, "pos"), this.original(id, "pos"));
    return typeof by === "number" ? [0, 0] : by;
  }

  // Puts the position of a stand-in of a shape made of points at an offset from the original's. As a write
  // to the position of the shape does, this moves each of the points from where it is.
  private movePoints(own: Map<string, Own>, id: number, to: number[]): void {
    const { kind } = this.scene.objects[id]!;
    const by = minus(to, this.offsetOf(own, id)) as number[];
    for (const attr of [...(CORNERS[kind] ?? []), ...(LISTS[kind] ?? [])]) {
      const was = own.get(attr);
      if (was?.kind === "value") own.set(attr, { kind: "value", value: eachPlus(was.value, by) });
      else own.set(attr, { kind: "offset", by: plus(was?.kind === "offset" ? was.by : [0, 0], by) as number[] });
    }
  }

  // The original's value: the scene's, or its last one when it has stopped existing.
  private original(id: number, attr: string): unknown {
    const item = itemOf(attr);
    if (item) return itemAt(this.original(id, item[0]!), item[1]);
    const snap = this.frozenAt(id);
    if (!snap) return this.scene.value(id, attr);
    if (snap.has(attr)) return snap.get(attr);
    if (attr === "pos" && snap.has("x")) return [snap.get("x"), snap.get("y")];
    if (attr === "shift" && snap.has("shift-x")) return [snap.get("shift-x"), snap.get("shift-y")];
    return null;
  }

  // The value of an attribute with what moves have made of the attributes of its entry.
  private valueWith(own: Map<string, Own>, id: number, attr: string): unknown {
    const item = itemOf(attr);
    if (item) return itemAt(this.valueWith(own, id, item[0]!), item[1]);
    const { kind } = this.scene.objects[id]!;
    if (fromPoints(kind) && (attr === "pos" || attr === "x" || attr === "y")) {
      const [corners, lists] = [CORNERS[kind] ?? [], LISTS[kind] ?? []];
      if (![...corners, ...lists].some((a) => own.has(a))) return this.original(id, attr);
      const points = [...corners.map((a) => this.valueWith(own, id, a)), ...lists.flatMap((a) => (this.valueWith(own, id, a) as unknown[] | null) ?? [null])];
      if (points.includes(null)) return null;
      const mean = pointsMean(points as number[][]);
      return attr === "pos" ? mean : mean[attr === "x" ? 0 : 1];
    }
    if (attr === "shift" || attr === "pos") return PAIRS[attr]!.map((a) => this.valueWith(own, id, a));
    return this.moved(own, id, attr, this.original(id, attr));
  }

  // What moves have made of an attribute that would hold a value without them.
  private moved(held: Map<string, Own>, id: number, attr: string, here: unknown): unknown {
    const own = held.get(attr);
    if (!own) return here;
    if (own.kind === "value") return own.value;
    if (own.kind === "offset" && LISTS[this.scene.objects[id]!.kind]?.includes(attr)) return eachPlus(here, own.by);
    if (own.kind === "offset") return here === null ? null : this.scene.inRange(id, attr, plus(here, own.by));
    const end = (e: unknown) => (e === LIVE ? here : e);
    return along(end(own.from), end(own.to), own.along, "color");
  }
}
