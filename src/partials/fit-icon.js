// Draws a logo from src/icons/. One rule sizes them all, so no logo ever gets its own size or position: trim it to its ink, then
// give it the same area as the rest (a square one is --mk on each side). Anything wider than 1.7:1, or as tall, is held to that
// side's limit. A missing, empty or very long one (a name set in type) becomes Lucide's box.
const fitIcon = (() => {
  const seen = {}, box = '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>';
  const draw = (art, line) => {
    const t = document.createElementNS("http://www.w3.org/2000/svg", "svg"); t.style.cssText = "position:absolute;visibility:hidden;width:0;height:0"; t.innerHTML = `<g>${art}</g>`; document.body.append(t);
    let { x, y, width: w, height: h } = t.firstChild.getBBox(); t.remove();
    if (!line && (!w || !h || w / h > 2.5 || h / w > 2.5)) return "";
    if (line) { x -= .875; y -= .875; w += 1.75; h += 1.75; }
    const r = w / h, max = Math.sqrt(1.7), k = Math.min(1, max / Math.sqrt(r), max * Math.sqrt(r)), n = v => +v.toFixed(3);
    return `<svg class="mk${line ? " any" : ""}" viewBox="${[x, y, w, h].map(n).join(" ")}" style="--w:${n(Math.sqrt(r) * k)};--h:${n(k / Math.sqrt(r))}" aria-hidden="true">${art}</svg>`;
  };
  return (art = "") => seen[art] ??= (art && draw(art)) || draw(box, true);
})();
