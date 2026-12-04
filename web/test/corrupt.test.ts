// The runtime's checks of a .mtpc that matches the schema but breaks the spec (src/corrupt.ts,
// docs/spec/compiler-runtime.md, rule corrupt-mtpc). Every file that the compiler writes passes
// them, and a file changed in one place to break a rule fails them.
import { beforeAll, describe, expect, it } from "vitest";
import { corruptProblem } from "../src/corrupt.ts";
import type { Doc, Obj } from "../src/doc.ts";
import { schemaProblem } from "../src/schema.ts";
import { compile } from "./conformance/compile.ts";

const raw = import.meta.glob("./data/**/*.mtpc", { query: "?raw", import: "default", eager: true });

describe("the runtime's checks of a corrupt .mtpc", () => {
  it("find no problem in any .mtpc that the compiler writes", () => {
    const files = Object.entries(raw);
    if (files.length === 0) throw new Error("the examples are not compiled; run just web-examples");
    for (const [name, text] of files) expect(corruptProblem(JSON.parse(text as string) as Doc), name).toBe(null);
  });
});

const SOURCE = `(real k 1 (>= 0) (<= 10))
(real m (* 2 k))
(bool shown true)
(func twice ((real x)) (let ((y (* 2 x))) (* y k)))
(scene s
  (group g (circle c (r (twice m))) (circle d (r 1) (x c.x)))
  (circle|none e (r 1) (x (let ((q (* k k))) (+ q q))))
  (exists-when e shown))
(animation grow () (move k (to 5) (duration 1)))
(canvas v s (on-click c grow) (on-drag d (as p) (move k (to (. p 0)))))
(slider ks k (from 0) (to 10))
(readout r f'k = {k:.1f}')
`;

let figure: Doc;
beforeAll(() => {
  figure = compile(SOURCE);
});

type Raw = Record<string, any>;

/** A copy of the figure with one change, and what the checks give for it. */
function problem(change: (doc: Raw, at: (name: string) => Raw, id: (name: string) => number) => void): string | null {
  const doc = structuredClone(figure) as unknown as Raw;
  const id = (name: string) => doc["names"][name] as number;
  change(doc, (name) => doc["objects"][id(name)], id);
  // Each change must keep the file in the schema, or it tests the schema and not these checks.
  expect(schemaProblem(doc)).toBe(null);
  return corruptProblem(doc as unknown as Doc);
}

const kindOf = (doc: Raw, kind: string) => (doc["objects"] as Obj[]).findIndex((o) => o.kind === kind);

describe("the runtime refuses a .mtpc", () => {
  it("whose figure passes the checks", () => {
    expect(problem(() => {})).toBe(null);
  });

  const cases: [string, string, Parameters<typeof problem>[0]][] = [
    ["that reads an entry that it does not hold", "names no entry", (_, at) => {
      at("m")["value"]["bound"] = ["read", "real", 999, null, null];
    }],
    ["that reads an attribute that the entry does not have", "has no attribute", (_, at) => {
      at("d")["attrs"]["x"]["bound"][3] = "nope";
    }],
    ["that reads a shape as a variable", "where a variable must be", (_, at, id) => {
      at("m")["value"]["bound"][4] = ["read", "real", id("c"), null, null];
    }],
    ["whose deps leave out a variable that the expression reads", "which the deps do not hold", (_, at) => {
      at("m")["value"]["deps"] = [[2, null]];
    }],
    ["whose deps leave out a variable that a function called reads", "which the deps do not hold", (_, at, id) => {
      at("c")["attrs"]["r"]["deps"] = [[id("m"), null]];
    }],
    ["whose deps name an entry that it does not hold", "names no entry", (_, at) => {
      at("m")["value"]["deps"].push([999, null]);
    }],
    ["with a bound expression known when compiling", "known when compiling", (_, at) => {
      at("m")["value"]["bound"] = ["builtin", "real", "*", ["lit", "int", 2], ["lit", "int", 3]];
    }],
    ["with a bound entry known when compiling", "known when compiling", (_, at, id) => {
      at("m")["value"]["bound"] = ["obj", { shape: "circle" }, id("c")];
    }],
    ["with a bound item of a list known when compiling", "known when compiling", (_, at) => {
      at("m")["value"]["bound"] = ["part", "real", ["list", { list: "real" }, ["lit", "real", 1]], ["lit", "int", 0]];
    }],
    ["with a variable that reads itself", "reads itself", (_, at, id) => {
      at("m")["value"]["bound"][4] = ["read", "real", id("m"), null, null];
      at("m")["value"]["deps"] = [[id("m"), null]];
    }],
    ["with two attributes that read each other", "reads itself", (_, at, id) => {
      at("c")["attrs"]["x"] = { type: "real", bound: ["read", "real", id("d"), "x", id("g")], deps: [[id("d"), "x"]] };
    }],
    ["that calls a function with too many arguments", "arguments", (_, at) => {
      at("c")["attrs"]["r"]["bound"].push(["lit", "int", 1]);
    }],
    ["that calls a function that it does not hold", "is not in the file", (_, at) => {
      at("c")["attrs"]["r"]["bound"][2] = 5;
    }],
    ["whose function reads a name that is not bound", "is not bound here", (doc) => {
      doc["functions"][0]["body"] = ["local", "real", "zz"];
    }],
    ["with a let name bound twice in one expression", "bound twice", (_, at) => {
      const x = at("e")["attrs"]["x"];
      x["bound"] = ["let", "real", [["q#1", ["read", "real", 0, null, null]]], structuredClone(x["bound"])];
      x["bound"][3][2][0][0] = "q#1";
      x["bound"][3][3][3][2] = "q#1";
      x["bound"][3][3][4][2] = "q#1";
    }],
    ["with a read in the frame of the caller outside a function", "outside the body of a function", (_, at) => {
      at("m")["value"]["bound"][4][4] = "caller";
    }],
    ["with a read at the top level in the body of a function", `where it is "caller"`, (doc) => {
      doc["functions"][0]["body"][3][4][4] = null;
    }],
    ["with a read in a frame that is not the innermost collection", "the innermost collection", (_, at) => {
      at("d")["attrs"]["x"]["bound"][4] = null;
    }],
    ["whose deps name the value of a variable as an attribute", "has no such attribute", (_, at, id) => {
      at("m")["value"]["deps"].push([id("k"), "value"]);
    }],
    ["whose deps name an attribute that the entry does not have", "has no such attribute", (_, at, id) => {
      at("m")["value"]["deps"].push([id("c"), "nope"]);
    }],
    ["with a read in the frame of an entry that is no collection", "where a group", (_, at, id) => {
      at("d")["attrs"]["x"]["bound"][4] = id("k");
    }],
    ["with an entry that is a member of two collections", "is a member of both", (_, at, id) => {
      at("s")["members"].push(id("c"));
    }],
    ["with a member that comes before its collection", "must come after it", (_, at, id) => {
      at("g")["members"].push(id("shown"));
    }],
    ["with a member of a group that is not a shape", "where a ", (_, at, id) => {
      at("g")["members"].push(id("r"));
    }],
    ["with a name given to another entry", "whose name is", (doc, _, id) => {
      doc["names"]["c"] = id("d");
    }],
    ["with a control whose target is bound", "is bound", (_, at, id) => {
      at("ks")["target"] = [id("m"), null];
    }],
    ["with a control whose target is const", "is const", (_, at) => {
      at("k")["value"]["type"] = { refine: "real", constraints: [["const"]] };
    }],
    ["with a target attribute that the entry does not have", "has no such attribute", (_, at, id) => {
      at("ks")["target"] = [id("c"), "nope"];
    }],
    ["with a listener on an entry that is not a shape", "where a shape or a term must be", (doc, _, id) => {
      doc["objects"][kindOf(doc, "on-click")]["shape"] = id("k");
    }],
    ["with a listener whose animation is not one", "where an animation must be", (doc) => {
      doc["objects"][kindOf(doc, "on-click")]["animation"] = kindOf(doc, "transition");
    }],
    ["with a listener in an entry that is not a view", "where a view must be", (doc, _, id) => {
      doc["objects"][kindOf(doc, "on-drag")]["in"] = [id("k")];
    }],
    ["with a canvas that shows a variable", "where a shape or a scene must be", (_, at, id) => {
      at("v")["shows"] = [id("k")];
    }],
    ["with an ease that is a function that it does not hold", "is not in the file", (doc) => {
      doc["objects"][kindOf(doc, "animation")]["steps"][4] = { func: 9 };
    }],
    ["with a path whose function reads a name that is not bound", "is not bound here", (doc) => {
      const path = { type: { func: ["real"], result: "real" }, bound: ["func", { func: ["real"], result: "real" }, 0, ["zz"]], deps: [] };
      doc["objects"][kindOf(doc, "transition")]["path"] = path;
    }],
    ["with a move along an entry that is not a transition", "where a transition must be", (doc) => {
      doc["objects"][kindOf(doc, "animation")]["steps"][2] = kindOf(doc, "animation");
    }],
    ["with a type that is not in the type table", "of the type table", (_, at) => {
      at("k")["value"]["type"] = 999;
    }],
    ["with a starting value outside the range of its type", "breaks the condition", (_, at) => {
      at("k")["value"]["free"] = 11;
    }],
    ["with a bool that is not a bool", "is not a bool", (_, at) => {
      at("shown")["value"] = { type: { union: ["bool", "none"] }, free: "yes" };
    }],
    ["with a color that is not a color", "is not a color", (_, at) => {
      at("c")["attrs"]["fill"] = { type: { refine: "color", constraints: [] }, free: "red" };
    }],
    ["with a literal outside the range of its type", "breaks the condition", (_, at) => {
      at("m")["value"]["bound"][3] = ["lit", { refine: "int", constraints: [[">=", 0]] }, -2];
    }],
    ["with a canvas that fits its shapes and has a width in shared", "has no width", (doc) => {
      doc["shared"] = { ...doc["shared"], canvas: { width: { type: "real", free: 10 } } };
    }],
    ["with a canvas that does not fit its shapes and has no height", "has an x, a y, a width and a height", (_, at) => {
      delete at("v")["fit"];
      at("v")["attrs"] = { ...at("v")["attrs"], x: { type: "real", free: 0 }, y: { type: "real", free: 0 }, width: { type: "real", free: 10 } };
    }],
    ["with a type declared twice", "declared twice", (doc) => {
      doc["types"].push({ name: "t", kind: "type", type: "real" }, { name: "t", kind: "type", type: "int" });
    }],
    ["with a free value of none in a type that does not hold none", "does not hold none", (_, at) => {
      at("k")["value"]["free"] = null;
    }],
    ["with a literal none in a type that does not hold none", "does not hold none", (_, at) => {
      at("m")["value"]["bound"][3] = ["lit", "real", null];
    }],
    ["with a named type that the file does not declare", "is not a type of the file", (_, at) => {
      at("k")["value"]["type"] = { named: "shape" };
    }],
    ["with a type declared as itself", "declared as itself", (doc) => {
      doc["types"].push({ name: "t", kind: "type", type: { named: "t" } });
    }],
    ["with a random value whose seed is not of type rand-seed", "not of type rand-seed", (_, at, id) => {
      at("m")["value"]["bound"] = ["rand", "real", 0, ["read", "real", id("k"), null, null]];
    }],
  ];

  for (const [what, words, change] of cases)
    it(what, () => {
      expect(problem(change)).toContain(words);
    });
});

/** A copy of the figure with one change, and why the schema refuses it. */
function schemaRefusal(change: (doc: Raw, at: (name: string) => Raw) => void): string | null {
  const doc = structuredClone(figure) as unknown as Raw;
  change(doc, (name) => doc["objects"][doc["names"][name]]);
  return schemaProblem(doc);
}

describe("the schema refuses a .mtpc", () => {
  const cases: [string, string, Parameters<typeof schemaRefusal>[0]][] = [
    ["with a let name that does not end in # and a number", "/bound/2/0/0,", (_, at) => {
      at("e")["attrs"]["x"]["bound"][2][0][0] = "q";
    }],
    ["with a type in the type table that holds a position in it", "/type-table/", (doc) => {
      doc["type-table"].push({ list: 0 });
    }],
    ["with a plain name in the type table", "/type-table/", (doc) => {
      doc["type-table"].push("real");
    }],
    ["with a type twice in the type table", "are the same", (doc) => {
      doc["type-table"].push(structuredClone(doc["type-table"][0]));
    }],
    ["with a literal bool that is not a bool", "must be true or false", (_, at) => {
      at("m")["value"]["bound"][3] = ["lit", "bool", 2];
    }],
    ["with a color that is not a color", "/fill/free,", (_, at) => {
      at("c")["attrs"]["fill"] = { type: "color", free: "red" };
    }],
    ["with an interpolated string whose type is not a string", "/objects/", (_, at) => {
      at("r")["attrs"]["value"]["bound"][1] = "real";
    }],
    ["with a check whose type does not hold none", "/objects/", (_, at) => {
      at("m")["value"]["bound"] = ["check", "real", at("m")["value"]["bound"], [[">=", 0]]];
    }],
    ["with a named variable that holds the value of a let binding", "must be null", (_, at) => {
      at("m")["let"] = "q#1";
    }],
  ];

  for (const [what, words, change] of cases)
    it(what, () => {
      expect(schemaRefusal(change)).toContain(words);
    });
});

describe("the runtime's checks of a value against the conditions of its type", () => {
  it.each([
    ["(ratio n 1/2 (<= 2/3))", [3, 4]],
    ["(ratio n 1/2 (one-of 1/2 1/3))", [1, 4]],
    ["(int n 1 (<= 9007199254740993))", "9007199254740994"],
    ["(point n [0 0] (one-of [0 0] [1 2]))", [1, 1]],
    ["(string n 'ab' (length 2))", "abc"],
  ])("%s refuses %s", (source, bad) => {
    const d = compile(source);
    expect(schemaProblem(d)).toBe(null);
    expect(corruptProblem(d)).toBe(null);
    (d.objects[d.names["n"]!]!.value as { free: unknown }).free = bad;
    expect(corruptProblem(d)).toContain("the .mtpc is corrupt");
  });
});
