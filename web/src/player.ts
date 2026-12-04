// Plays an animation: its steps laid out in time (in-order one after another, at-once together,
// each as long as its longest part), and each move written to its variable or attribute as time passes or as a
// slider scrubs through it (docs/reference.md, "Transitions and animations" and "Controls").
import type { Attribute, Clamp, Step, Type } from "./doc.ts";
import { Tagged, equal } from "./builtins.ts";
import { same } from "./same.ts";
import type { FnValue, Runtime } from "./runtime.ts";
import { type Ease, type HeldFn, type Moves, along, applyEase, listEnds, noneEnds } from "./transitions.ts";

interface Move {
  id: number;
  attr: string | null;
  transition: number;
  start: number;
  // Its place among the steps of an in-order that start at the same instant, as moves that take
  // no time do: a later one reads what the earlier ones wrote.
  stage: number;
  duration: number;
  ease: Ease;
  // Read once, when the move starts (docs/mtpc.md, "Transitions").
  from?: unknown;
  to?: unknown;
  // Whether its target was in a copy of a foreach that did not exist when it started.
  absent?: boolean;
  // The functions of its ease and its path, read with its ends, so that names that they read
  // from around them keep the values that they have then.
  easeFn?: FnValue;
  pathFn?: FnValue | null;
  // The loops around it, outermost first, and the rounds it was last written in.
  loops: Loop[];
  // The top-level step it is in.
  top: number;
  rounds?: string;
  // The branches of the if steps around it: it runs only when each if takes its branch.
  when: Branch[];
}

// An if step: its test is evaluated each time that the step starts (Rule mtpc-steps).
interface Choice {
  test: Attribute;
  start: number;
  stage: number;
  loops: Loop[];
  top: number;
  when: Branch[];
  // The branch taken, true for the first, and the rounds it was taken in.
  picked?: boolean;
  rounds?: string;
}

interface Branch {
  choice: Choice;
  side: boolean;
}

interface Loop {
  start: number;
  round: number;
  times: number;
}

/**
 * What a player moves in place of the model: a canvas's stand-ins (mtp-7i3j). A move reads the
 * value of what it moves from here when it starts, ends here at the resting value when it gives
 * no to, and hands each value over with how far along it is, so that what it moves can follow
 * values the scene goes on changing.
 */
export interface Stage {
  value(id: number, attr: string | null): unknown;
  rest(id: number, attr: string | null): unknown;
  starts(id: number, attr: string | null): void;
  write(id: number, attr: string | null, value: unknown, move: StageMove): void;
}

/** A move's ends as read when it started, whether the move gave each, and how far along it is. */
export interface StageMove {
  from: unknown;
  to: unknown;
  fromGiven: boolean;
  toGiven: boolean;
  along: number;
  moves: Moves;
}

/** A top-level step's span in time, for a play's bars. */
export interface Span {
  start: number;
  end: number;
}

export class Player {
  readonly duration: number;
  readonly spans: Span[];
  private moves: Move[] = [];
  private choices: Choice[] = [];
  // The branches of the if steps around the step being laid out.
  private when: Branch[] = [];
  private stage = 0;
  private at = 0;
  // A loop around the whole body: the step buttons are its body's items.
  private outer: Loop | null = null;
  // The values at a slider's stops, and the values they were worked out from.
  private table: { inputs: unknown[]; max: number; values: unknown[] } | null = null;
  private keeps: boolean | null = null;
  // The in-order whose items are the top-level steps, if there is one; whether a rest has put a
  // wait between each pair of them; and the step being laid out.
  private body: Step | null = null;
  private rested = false;
  private topNow = 0;
  // Moves of this top-level step and later ones are held from starting: a stepper stopped at the
  // end of a step leaves the next one's moves undone, even those that start at that instant.
  private upTo = Number.POSITIVE_INFINITY;

  constructor(
    private rt: Runtime,
    animation: number,
    private clamps: Clamp[] = [],
    rest = 0,
    private into: Stage | null = null,
    // The names that the moves read: pointer, in the animation of a listener (Rule pointer-binding).
    private names: Record<string, unknown> = {},
  ) {
    let root = rt.objects[animation]!.steps!;
    let body = root[0] === "loop" ? root[2] : root;
    const top = body[0] === "in-order" ? (body.slice(1) as Step[]) : [body];
    // A play's (rest t) is a wait between each pair of steps, in every round of a loop.
    if (rest > 0 && top.length > 1) {
      body = ["in-order", ...top.flatMap((s, k): Step[] => (k ? [["wait", rest], s] : [s]))];
      root = root[0] === "loop" ? ["loop", root[1], body] : body;
    }
    if (body[0] === "in-order") this.body = body;
    this.rested = rest > 0 && top.length > 1;
    this.duration = this.layout(root, 0, []);
    if (root[0] === "loop") this.outer = { start: 0, round: length(body), times: root[1] ?? Number.POSITIVE_INFINITY };
    let t = 0;
    this.spans = top.map((s) => {
      const d = length(s);
      const span = { start: t, end: t + d };
      t += d + rest;
      return span;
    });
  }

  // A loop's body is laid out once; seek maps the time into the round it falls in.
  private layout(step: Step, start: number, loops: Loop[]): number {
    if (step[0] === "move") {
      const [, [id, attr], transition, duration, ease] = step;
      this.moves.push({ id, attr, transition, start, stage: this.stage, duration, ease: ease as Ease, loops, top: this.topNow, when: this.when });
      return duration;
    }
    if (step[0] === "wait") return step[1];
    if (step[0] === "if") {
      const choice: Choice = { test: step[1], start, stage: this.stage, loops, top: this.topNow, when: this.when };
      this.choices.push(choice);
      const [outer, first] = [this.when, this.stage];
      this.when = [...outer, { choice, side: true }];
      const a = this.layout(step[2], start, loops);
      const last = this.stage;
      this.stage = first;
      this.when = [...outer, { choice, side: false }];
      const b = this.layout(step[3], start, loops);
      this.stage = Math.max(last, this.stage);
      this.when = outer;
      return Math.max(a, b);
    }
    if (step[0] === "loop") {
      const loop = { start, round: length(step[2]), times: step[1] ?? Number.POSITIVE_INFINITY };
      this.layout(step[2], start, [...loops, loop]);
      return loop.round * loop.times;
    }
    let longest = 0;
    let t = start;
    const first = this.stage;
    let last = first;
    (step.slice(1) as Step[]).forEach((s, k) => {
      if (step === this.body) this.topNow = this.rested ? Math.ceil(k / 2) : k;
      if (step[0] === "at-once") this.stage = first;
      const d = this.layout(s, step[0] === "in-order" ? t : start, loops);
      if (step[0] === "in-order") {
        t += d;
        this.stage++;
      }
      last = Math.max(last, this.stage);
      longest = Math.max(longest, d);
    });
    this.stage = last;
    return step[0] === "in-order" ? t - start : longest;
  }

  /** How far in it stands, in seconds. */
  get time(): number {
    return this.at;
  }

  get done(): boolean {
    // Frame times add up with rounding, so the time can fall a hair under the end after the last
    // frame has already written every move's end.
    return this.at >= this.duration - eps(this.duration);
  }

  /** Where it stands in its round: the time, for an animation that does not loop as a whole. */
  get position(): number {
    return inRound(this.outer ? [this.outer] : [], this.at)[0];
  }

  /** The variables and attributes it writes, as "id:attr". */
  get targets(): string[] {
    return [...new Set(this.moves.map((m) => `${m.id}:${m.attr ?? ""}`))];
  }

  /** Holds the moves of the top-level steps from the kth on from starting, from the next seek. */
  holdFrom(k: number): void {
    this.upTo = k;
  }

  /** Stands t seconds in without writing anything. */
  place(time: number): void {
    this.at = time;
  }

  /** Writes every move as it stands t seconds in. */
  seek(time: number): void {
    // The page hears of a frame's writes once, at its end: a round may write many times.
    this.rt.together(() => this.seekNow(time));
  }

  private seekNow(time: number): void {
    const back = time < this.at;
    this.at = time;
    const shown = this.moves;
    const held = (m: { top: number }) => m.top >= this.upTo;
    const taken = (when: Branch[]) => when.every((b) => b.choice.picked === b.side);
    if (back || shown.some((m) => held(m) && m.from !== undefined)) {
      // A move that has not started by then puts back the value it started from, the latest
      // first, so each thing moved ends at how it stood before the first of them; it reads its
      // ends again when it starts.
      const later = shown.filter((m) => m.from !== undefined && (held(m) || !begun(inRound(m.loops, time)[0], m.start)));
      for (const m of later.sort((a, b) => b.start - a.start || b.stage - a.stage)) {
        this.write(m, 0);
        forgetEnds(m);
      }
      // An if step that has not started by then chooses again when it starts.
      for (const c of this.choices) if (held(c) || !begun(inRound(c.loops, time)[0], c.start)) delete c.picked;
    }
    // A new round: the last one ends first, every move in the order it ends, so a later move's
    // end is not undone by an earlier one's; then each reads its ends again.
    const ending = shown.filter((m) => m.rounds !== undefined && m.from !== undefined && inRound(m.loops, time)[1] !== m.rounds);
    for (const m of ending.sort((a, b) => a.start + a.duration - (b.start + b.duration))) this.write(m, 1);
    for (const m of ending) forgetEnds(m);
    for (const c of this.choices) if (c.picked !== undefined && inRound(c.loops, time)[1] !== c.rounds) delete c.picked;
    const now = shown.map((m) => {
      const [t, rounds] = inRound(m.loops, time);
      m.rounds = rounds;
      return { m, t, at: time - (t - m.start) };
    });
    // Each move reads its ends at the instant it starts (mtp-lm24), however late the frame comes:
    // the moves under way are first brought to that instant, so a move sees what the moves that
    // ended before it left, and then every move starting then reads, before any of them writes.
    // An if step starting at the same instant as moves evaluates its test with their ends, and
    // before them, since the moves of its branches need its choice.
    const choosing = this.choices.flatMap((c) => {
      const [t, rounds] = inRound(c.loops, time);
      return c.picked === undefined && begun(t, c.start) && !held(c) ? [{ c, at: time - (t - c.start), stage: c.stage, rounds }] : [];
    });
    const starting = [
      ...choosing,
      ...now.filter(({ m, t }) => m.from === undefined && begun(t, m.start) && !held(m)).map(({ m, at }) => ({ m, at, stage: m.stage })),
    ].sort((a, b) => (Math.abs(a.at - b.at) <= eps(a.at) ? a.stage - b.stage : a.at - b.at));
    for (let i = 0; i < starting.length; ) {
      const { at, stage } = starting[i]!;
      for (const { m } of now) {
        if (m.from === undefined) continue;
        const [t, rounds] = inRound(m.loops, at);
        if (rounds === m.rounds) this.write(m, progress(m, t));
      }
      const together = (x: (typeof starting)[number]) => x.at - at <= eps(at) && x.stage === stage;
      let j = i;
      for (; j < starting.length && together(starting[j]!); j++) {
        const x = starting[j]!;
        if ("c" in x && taken(x.c.when)) {
          x.c.picked = this.rt.evaluate(x.c.test, this.names) === true;
          x.c.rounds = x.rounds;
        }
      }
      for (; i < j; i++) {
        const x = starting[i]!;
        if ("m" in x && taken(x.m.when)) this.read(x.m);
      }
    }
    for (const { m, t } of now) if (m.from !== undefined) this.write(m, progress(m, t));
  }

  /** A slider's knob at u in [0, 1]: each part takes a share of the track equal to its duration. */
  scrub(u: number): void {
    this.seek(Math.min(Math.max(u, 0), 1) * this.duration);
  }

  /** Forgets where each move started, so the next run starts from their values then. */
  release(): void {
    for (const m of this.moves) forgetEnds(m);
  }

  /**
   * The value its one target has with a slider's knob at u, worked out without writing, for a
   * slider following its target.
   */
  valueAt(u: number): unknown {
    const t = Math.min(Math.max(u, 0), 1) * this.duration;
    const rt = this.rt;
    const first = this.moves[0]!;
    let cur = rt.value(this.holder(first), first.attr);
    for (const m of this.moves) {
      if (!begun(t, m.start)) break;
      const tr = rt.objects[m.transition]!;
      const from = tr.from ? rt.evaluate(tr.from) : (m.from ?? cur);
      const to = tr.to ? rt.evaluate(tr.to) : (m.to ?? cur);
      const p = m.duration > 0 ? Math.min((t - m.start) / m.duration, 1) : 1;
      const [kind, u] = noneEnds(from, to, m.ease, applyEase(m.ease, p, (held) => rt.heldFn(held)), this.movesAs(m));
      cur = along(from, to, u, kind);
    }
    return cur;
  }

  /**
   * valueAt at each of a slider's max + 1 stops. A slider follows its target after every change,
   * so the stops are kept while what they are worked out from stays the same: the target's
   * value and each move's ends.
   */
  valuesAt(max: number): unknown[] {
    // An ease that is a function of the file may read the model, so is not trusted to stay.
    this.keeps ??= this.moves.every((m) => typeof m.ease !== "object" || Array.isArray(m.ease));
    const inputs = this.keeps ? this.inputs() : null;
    const t = this.table;
    if (inputs && t && t.max === max && equal(t.inputs, inputs)) return t.values;
    const values = Array.from({ length: max + 1 }, (_, n) => this.valueAt(n / max));
    this.table = inputs ? { inputs, max, values } : null;
    return values;
  }

  // What valueAt reads besides the time: the target's value and each move's ends.
  private inputs(): unknown[] {
    const rt = this.rt;
    const first = this.moves[0]!;
    const out: unknown[] = [rt.value(this.holder(first), first.attr)];
    for (const m of this.moves) {
      const tr = rt.objects[m.transition]!;
      out.push(tr.from ? rt.evaluate(tr.from) : m.from, tr.to ? rt.evaluate(tr.to) : m.to);
    }
    return out;
  }

  /**
   * Writes the values of state j of a play or a stepper (the author, 2026-11-13): for state 0,
   * the value of each jump in the first step after which another move of the same target starts
   * at the same instant, which is what a move with a from is (Rule sugar-rewrites); for state j
   * from 1, each value the steps 1 to j move, at the last to written for it, read now.
   */
  setState(j: number): void {
    this.rt.jump(() => {
      for (const [m, v] of this.stateOf(j)) this.rt.write(m.id, m.attr, this.clamped(m, v));
    });
  }

  /** Whether the scene is in state k, k from 1: each value the steps 1 to k move is the last to
   * written for it, as a write of it would keep it, numbers within a millionth. */
  inState(k: number): boolean {
    const rt = this.rt;
    return this.stateOf(k).every(([m, v]) => {
      const want = this.clamped(m, v);
      return rt.holders(m.id, m.attr).every((h) => same(rt.value(h, m.attr), rt.fitted(h, m.attr, want)));
    });
  }

  /** The highest step k from 1 whose state the scene is in, or 0 when it is in none. */
  stepNowIn(): number {
    for (let k = this.spans.length; k >= 1; k--) if (this.inState(k)) return k;
    return 0;
  }

  // Each target of state j and the value it holds there, in the order the moves are written.
  private stateOf(j: number): [Move, unknown][] {
    const rt = this.rt;
    const out = new Map<string, [Move, unknown]>();
    const order = this.moves.filter((m) => this.takenNow(m)).sort((a, b) => a.top - b.top || a.start - b.start || a.stage - b.stage);
    const target = (m: Move) => `${m.id}:${m.attr ?? ""}`;
    order.forEach((m, i) => {
      const tr = rt.objects[m.transition]!;
      const k = target(m);
      if (j === 0 && m.top === 0 && m.duration === 0 && tr.to && !out.has(k)) {
        const next = order.slice(i + 1).find((n) => target(n) === k);
        if (next && Math.abs(next.start - m.start) <= eps(m.start)) out.set(k, [m, rt.evaluate(tr.to)]);
      }
      // A move with no to ends where it started, so it fixes no value of its own.
      if (j > 0 && m.top < j && tr.to) out.set(k, [m, rt.evaluate(tr.to)]);
    });
    return [...out.values()];
  }

  // Whether each if step around a move takes its branch, with its test evaluated now.
  private takenNow(m: Move): boolean {
    return m.when.every((b) => (this.rt.evaluate(b.choice.test, this.names) === true) === b.side);
  }

  private clamped(m: Move, v: unknown): unknown {
    for (const c of this.clamps) {
      if (c.target[0] === m.id && c.target[1] === m.attr && typeof v === "number") v = this.rt.clamp(c, v);
    }
    return v;
  }

  /** The top-level step running at the current time, or null when none is. */
  stepNow(): number | null {
    const t = this.position;
    const k = this.spans.findIndex((s) => t >= s.start && t < s.end);
    return k < 0 ? null : k;
  }

  private read(m: Move): void {
    const rt = this.rt;
    const tr = rt.objects[m.transition]!;
    const into = this.into;
    const here = into ? into.value(m.id, m.attr) : rt.value(this.holder(m), m.attr);
    m.absent = !into && !rt.writable(m.id);
    into?.starts(m.id, m.attr);
    m.from = tr.from ? rt.evaluate(tr.from, this.names) : here;
    m.to = tr.to ? rt.evaluate(tr.to, this.names) : into ? into.rest(m.id, m.attr) : here;
    if (typeof m.ease === "object" && !Array.isArray(m.ease)) m.easeFn = rt.heldFn(m.ease, this.names);
    m.pathFn = tr.path ? rt.heldFn(tr.path as HeldFn, this.names) : null;
  }

  private write(m: Move, p: number): void {
    const rt = this.rt;
    if (m.from === undefined) this.read(m);
    // A movement whose target is none writes to nothing (docs/spec/time.md, rule
    // movement-arguments), even if the copy of its target comes back while it runs.
    if (m.absent) return;
    const [from, to, moves, kinded] = this.ends(m);
    const [kind, e] = noneEnds(from, to, m.ease, applyEase(m.ease, p, () => m.easeFn!), moves);
    const tr = rt.objects[m.transition]!;
    // A path runs between two values, so a move between two lists of different lengths jumps
    // instead. So does a move to or from none, which only a file that breaks the rule none-ends
    // holds.
    const jumps = from === null || to === null || listEnds(from, to);
    const path = jumps ? null : m.pathFn!;
    const v = this.clamped(m, kinded(path === null ? along(from, to, e, kind) : path([from, to, e], null)));
    if (this.into) {
      const moved = from === m.from ? kind : "jump";
      const move = { from: m.from, to: m.to, fromGiven: Boolean(tr.from), toGiven: Boolean(tr.to), along: e, moves: moved };
      this.into.write(m.id, m.attr, v, move);
      return;
    }
    rt.write(m.id, m.attr, v);
  }

  /**
   * The ends of a move as they are blended, the kind of move, and a function that gives the result
   * the kind of the ends. Two values of a tagged union of the same kind, such as two points of
   * point|list[real], move as two values of that member (docs/spec/compiled-format.md, rule
   * mtpc-values). Two of different kinds jump.
   */
  private ends(m: Move): [unknown, unknown, Moves, (v: unknown) => unknown] {
    const { from, to } = m;
    if (!(from instanceof Tagged) && !(to instanceof Tagged)) return [from, to, this.movesAs(m), (v) => v];
    if (!(from instanceof Tagged) || !(to instanceof Tagged) || from.kind !== to.kind) return [from, to, "jump", (v) => v];
    const t = this.rt.typeOf(m.id, m.attr) ?? this.memberType(m);
    const core = t === undefined ? undefined : this.rt.core(t);
    const member = typeof core === "object" && "tagged" in core ? core.tagged.find((x) => this.rt.kindOf(x) === from.kind) : undefined;
    const moves = member === undefined ? "jump" : this.movesOfType(member);
    return [from.value, to.value, moves, (v) => (v === null ? v : new Tagged(from.kind, v))];
  }

  private movesAs(m: Move): Moves {
    // pos is not kept apart from x and y: it is the two of them, a point. So is a shift.
    if (m.attr === "pos" || m.attr === "shift") return "point";
    return this.movesOfType(this.rt.typeOf(m.id, m.attr) ?? this.memberType(m));
  }

  private movesOfType(t: Type | undefined): Moves {
    const core = t === undefined ? "real" : this.rt.core(t);
    if (core === "real" || core === "int" || core === "ratio") return "number";
    if (core === "point" || core === "transform") return "point";
    if (core === "color") return "color";
    if (typeof core === "object" && "list" in core) {
      const item = this.rt.core(core.list);
      if (["real", "int", "ratio", "point", "color"].includes(item as string)) return "list";
    }
    return "jump";
  }

  // A group's or an instance's attribute is each member's, so a move starts from, and has the
  // type of, the first member that holds it, looking into a container inside it when the first
  // member is one.
  private holder(m: Move): number {
    let id: number | undefined = m.id;
    while (id !== undefined && m.attr !== null && m.attr !== "pos" && m.attr !== "shift" && this.rt.typeOf(id, m.attr) === undefined) {
      id = this.rt.objects[id]!.members?.[0];
    }
    return id ?? m.id;
  }

  private memberType(m: Move) {
    return this.rt.typeOf(this.holder(m), m.attr);
  }
}

// A time inside the loops given, as a time in their first round, and which round of each it is
// in; past a loop's last round it stays at the end of that round.
function inRound(loops: Loop[], t: number): [number, string] {
  let rounds = "";
  for (const l of loops) {
    if (t < l.start) break;
    const k = Math.min(Math.floor((t - l.start) / l.round), l.times - 1);
    t -= k * l.round;
    rounds += `${k},`;
  }
  return [t, rounds];
}

function forgetEnds(m: Move): void {
  delete m.from;
  delete m.to;
  delete m.easeFn;
  delete m.pathFn;
}

// Two sums of the same durations, added in another order, can differ in their
// last digit.
const eps = (x: number) => 1e-9 * Math.max(1, Math.abs(x));

// Whether a move that starts at start has started at time t. A stepper stops at a step's end, a
// sum of durations, and a move of duration 0 at that end starts at another sum of them, which can
// fall a hair after it.
function begun(t: number, start: number): boolean {
  return t >= start - eps(start);
}

// How far along a move is at time t of its round.
function progress(m: Move, t: number): number {
  // A stop at a step's end is a sum of durations, so (end - start) / duration may fall a hair
  // short of 1, as (1.4 - 0.4) / 1 does.
  if (m.duration > 0) {
    const u = (t - m.start) / m.duration;
    return u >= 1 - 1e-9 ? 1 : Math.max(u, 0);
  }
  return begun(t, m.start) ? 1 : 0;
}

function length(step: Step): number {
  if (step[0] === "move") return step[3];
  if (step[0] === "wait") return step[1];
  if (step[0] === "loop") return length(step[2]) * (step[1] ?? Number.POSITIVE_INFINITY);
  if (step[0] === "if") return Math.max(length(step[2]), length(step[3]));
  const parts = (step.slice(1) as Step[]).map(length);
  return step[0] === "in-order" ? parts.reduce((a, b) => a + b, 0) : Math.max(0, ...parts);
}
