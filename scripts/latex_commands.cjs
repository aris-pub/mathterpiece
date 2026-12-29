// Writes mathterpiece/middle/latex_commands.json: every command, environment and delimiter that the
// packages of Rule formula-latex (docs/spec/formulas.md) define in MathJax 3.2.2, each with the method
// of MathJax that reads its arguments. The compiler checks formulas with it (middle/latex.py).
// Run: node scripts/latex_commands.cjs
const { writeFileSync } = require("node:fs");
const { join } = require("node:path");
const root = join(__dirname, "..");
const load = (p) => require(join(root, "web/node_modules/mathjax-full/js", p));
const PACKAGES = {
  base: "Base", ams: "Ams", newcommand: "Newcommand", configmacros: "ConfigMacros", html: "Html",
  boldsymbol: "Boldsymbol", braket: "Braket", cancel: "Cancel", color: "Color", mathtools: "Mathtools",
};
for (const [dir, name] of Object.entries(PACKAGES)) load(`input/tex/${dir}/${name}Configuration.js`);
const { ParserConfiguration } = load("input/tex/Configuration.js");
const { MmlFactory } = load("core/MmlTree/MmlFactory.js");
const { MmlMo } = load("core/MmlTree/MmlNodes/mo.js");
const OP = 1;

// The name of each method.
const names = new Map();
for (const file of ["base/BaseMethods", "ams/AmsMethods", "newcommand/NewcommandMethods", "html/HtmlMethods", "braket/BraketMethods",
  "mathtools/MathtoolsMethods", "color/ColorMethods", "ParseMethods", "boldsymbol/BoldsymbolConfiguration", "cancel/CancelConfiguration"]) {
  for (const methods of Object.values(load(`input/tex/${file}.js`)))
    for (const [k, f] of Object.entries(methods ?? {})) if (typeof f === "function" && !names.has(f)) names.set(f, k);
}
const config = new ParserConfiguration(Object.keys(PACKAGES), ["tex"]);
config.init();
const maps = (kind) => [...config.handlers.get(kind)._configuration].map((x) => x.item).filter((m) => m.map);
const args = (list) => list.map((a) => (a === undefined ? null : a));
const out = { macros: {}, environments: {}, delimiters: [], operators: [], tokens: {}, options: [] };
// The characters that are operators, after which \limits may come.
for (const table of Object.values(MmlMo.OPTABLE)) for (const [c, def] of Object.entries(table)) if (def[2] === OP && !out.operators.includes(c)) out.operators.push(c);
for (const m of maps("macro")) {
  for (const [k, v] of m.map) {
    // A delimiter such as ( is a command only when it is written with a backslash.
    if (m.constructor.name === "DelimiterMap" && !k.startsWith("\\")) continue;
    const name = k.length > 1 && k.startsWith("\\") ? k.slice(1) : k;
    if (name in out.macros) continue;
    if (v.func) out.macros[name] = [names.get(v.func), ...args(v.args ?? [])];
    else {
      const a = v.attributes ?? {};
      const kind = m.parser.name === "mathchar0mi" ? "mi" : m.parser.name === "mathchar7" ? "mi" : "mo";
      const operator = a.texClass === undefined ? kind === "mo" && out.operators.includes(v.char) : a.texClass === OP;
      out.macros[name] = ["Symbol", kind, operator, a.movesupsub === true];
    }
  }
}
for (const m of maps("environment")) for (const [k, v] of m.map) out.environments[k] ??= [names.get(v.func), ...args(v.args)];
for (const m of maps("delimiter")) for (const k of m.map.keys()) if (!out.delimiters.includes(k)) out.delimiters.push(k);
const factory = new MmlFactory();
const ALLOW = ["fontfamily", "fontsize", "fontweight", "fontstyle", "color", "background", "id", "class", "href", "style"];
for (const kind of factory.getKinds()) {
  let node;
  try { node = factory.create(kind); } catch { continue; }
  if (node.isToken) out.tokens[kind] = [...new Set([...Object.keys(node.attributes.getAllDefaults()), ...Object.keys(node.attributes.getAllGlobals()), ...ALLOW])].sort();
}
const { MathtoolsConfiguration } = load("input/tex/mathtools/MathtoolsConfiguration.js");
out.options = Object.keys(MathtoolsConfiguration.options.mathtools).filter((k) => !["pariedDelimiters", "tagforms", "allow-mathtoolsset"].includes(k));
writeFileSync(join(root, "mathterpiece/middle/latex_commands.json"), JSON.stringify(out, null, 0).replace(/\],"/g, '],\n"') + "\n");
console.log(Object.keys(out.macros).length, Object.keys(out.environments).length, out.delimiters.length, out.operators.join(""), out.options.length);
