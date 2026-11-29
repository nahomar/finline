// Shared by every FINline screen: the score gauge. Each page keeps its own logic inline.
window.FIN = {
  bandColor(band) {
    return band === "strong" ? "var(--good)" : band === "fair" ? "var(--fair)" : band === "weak" ? "var(--weak)" : "var(--quiet)";
  },
  // A half-circle gauge for a 0-100 score. `label` is the accessible name (already escaped);
  // `under` is the small line below the number (already escaped), left out when empty.
  gauge(score, band, label, under = "") {
    const v = Math.max(0, Math.min(100, Math.round(Number(score) || 0)));
    const arc = "M18 104 A82 82 0 0 1 182 104";
    return `<div class="gauge" role="img" aria-label="${label}"><svg viewBox="0 0 200 124" aria-hidden="true">` +
      `<path d="${arc}" fill="none" stroke="var(--line)" stroke-width="16" stroke-linecap="round" pathLength="100"/>` +
      (v > 0 ? `<path d="${arc}" fill="none" stroke="${FIN.bandColor(band)}" stroke-width="16" stroke-linecap="round" pathLength="100" stroke-dasharray="${v} 100"/>` : "") +
      `<text x="100" y="${under ? 94 : 102}" text-anchor="middle" class="val">${v}</text>` +
      (under ? `<text x="100" y="117" text-anchor="middle" class="of">${under}</text>` : "") + `</svg></div>`;
  },
  // Reason rows with a small bar sized by the points (largest = full width).
  reasons(list, esc) {
    const top = Math.max(1, ...list.map(x => Math.abs(Number(x.points) || 0)));
    return `<ul class="reasons">${list.map(x => {
      const p = Number(x.points) || 0, up = p >= 0;
      return `<li class="${up ? "up" : "down"}"><span>${esc(x.text)}</span><span class="pts ${up ? "up" : "down"}">${p > 0 ? "+" : ""}${p}</span>` +
        `<span class="bar"><i style="width:${Math.round(100 * Math.abs(p) / top)}%"></i></span></li>`;
    }).join("")}</ul>`;
  },
};
