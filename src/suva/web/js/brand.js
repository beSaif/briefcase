// The Briefcase logo: the luggage tag from the 3D briefcase, drawn as SVG so it stays sharp at any size.
const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
}
export function logoTag(cls = "logo", withStrap = false) {
  const svg = el("svg", { viewBox: "0 0 168 64", class: cls, role: "img", "aria-label": "briefcase" });
  const g = el("g", { transform: "rotate(-3 84 32)" });
  if (withStrap) g.append(el("path", { d: "M8 34 C 2 22, 4 10, 14 6", fill: "none", stroke: "#3A1A0B", "stroke-width": "2", "stroke-linecap": "round" }));
  g.append(
    el("rect", { x: 4, y: 8, width: 160, height: 50, rx: 9, fill: "#F3ECDF", stroke: "#D9CDB8", "stroke-width": "1.5" }),
    el("circle", { cx: 18, cy: 21, r: 5, fill: "#C9A15A" }),
    el("circle", { cx: 18, cy: 21, r: 2, fill: "#FFFFFF" }),
    el("rect", { x: 25, y: 35, width: 62, height: 13, rx: 3, fill: "#FFD23F", transform: "rotate(-2 56 41)" }));
  const tx = el("text", { x: 27, y: 45, "font-family": "IBM Plex Sans, Helvetica Neue, Arial, sans-serif", "font-weight": "700", "font-size": "25", fill: "#1A1A1A", "letter-spacing": "-0.5" });
  tx.textContent = "briefcase";
  g.append(tx);
  svg.append(g);
  return svg;
}
