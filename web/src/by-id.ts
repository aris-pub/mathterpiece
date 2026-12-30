// Elements of the page by their id.

/** The element with the given tag and id. A page may give the same id to an element of its own, such
 * as a heading, and document.getElementById finds only the first of them. It is still asked first,
 * because it is much faster, and this runs at every change of a value. */
export function byId(tag: string, id: string): Element | null {
  const first = document.getElementById(id);
  return !first || first.localName === tag ? first : document.querySelector(`${tag}[id="${CSS.escape(id)}"]`);
}
