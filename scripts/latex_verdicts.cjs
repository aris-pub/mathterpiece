// Reads a JSON list of LaTeX strings on standard input and writes, for each, why MathJax 3.2.2 cannot
// typeset it, or null when it can. scripts/latex_compare.py runs it.
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const load = (p) => require(join(__dirname, "../web/node_modules/mathjax-full/js", p));
const PACKAGES = {
  base: "Base", ams: "Ams", newcommand: "Newcommand", configmacros: "ConfigMacros", html: "Html",
  boldsymbol: "Boldsymbol", braket: "Braket", cancel: "Cancel", color: "Color", mathtools: "Mathtools",
};
for (const [dir, name] of Object.entries(PACKAGES)) load(`input/tex/${dir}/${name}Configuration.js`);
const { TeX } = load("input/tex.js");
const { mathjax } = load("mathjax.js");
const { liteAdaptor } = load("adaptors/liteAdaptor.js");
const { RegisterHTMLHandler } = load("handlers/html.js");
RegisterHTMLHandler(liteAdaptor());
const verdict = (latex) => {
  // One of its own for each string, so that no string uses what another defines.
  const tex = new TeX({
    packages: Object.keys(PACKAGES),
    macros: { term: ["\\class{mtp-term-#1}{#2}", 2] },
    formatError: (_, e) => { throw e; },
  });
  const doc = mathjax.document("", { InputJax: tex });
  try {
    doc.convert(latex, { display: true, end: 20 });
    return null;
  } catch (e) {
    return e.message || String(e);
  }
};
process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0, "utf8")).map(verdict)));
