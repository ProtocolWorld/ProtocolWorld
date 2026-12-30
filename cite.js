// Protocol World — "Cite" and "Cited by" buttons (home page cards and every protocol page).
// Citation counts come from data/citations.json, refreshed daily by .github/workflows/citations.yml.
(() => {
  const ROOT = new URL(".", document.currentScript.src).href, SITE = "https://protocolworld.org";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const M = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  let DATA = {}, UPDATED = "";
  const list = (slug) => DATA[slug] || [];
  const buttons = (slug, title, date) => {
    const d = `data-slug="${esc(slug)}" data-title="${esc(title)}" data-date="${esc(date)}"`;
    return `<div class="pwc-row"><button type="button" class="pwc-cite" ${d}>Cite</button><button type="button" class="pwc-by" ${d}>Cited by <b>${list(slug).length}</b></button></div>`;
  };
  window.PWCite = { buttons };

  function formats(slug, title, date) {
    const url = `${SITE}/protocols/${slug}.html`, now = new Date();
    const [y, m, d] = date.split("-").map(Number), mon = M[m - 1], nm = M[now.getMonth()], ny = now.getFullYear(), nd = now.getDate();
    const t = esc(title), stop = /[.?!]$/.test(title) ? "" : ".";
    return [
      ["Vancouver", `Shovon SR. ${t} [Internet]. Protocol World; ${y} ${mon.slice(0, 3)} ${d} [cited ${ny} ${nm.slice(0, 3)} ${nd}]. Available from: ${url}`],
      ["APA", `Shovon, S. R. (${y}, ${mon} ${d}). <i>${t}</i>${stop} Protocol World. ${url}`],
      ["MLA", `Shovon, Shahriar Rahman. “${t}${stop}” <i>Protocol World</i>, ${d} ${mon} ${y}, ${url.replace("https://", "")}. Accessed ${nd} ${nm} ${ny}.`],
      ["Chicago", `Shovon, Shahriar Rahman. “${t}${stop}” Protocol World. ${mon} ${d}, ${y}. ${url}.`],
      ["Harvard", `Shovon, S.R. (${y}) <i>${t}</i>${stop} Protocol World. Available at: ${url} (Accessed: ${nd} ${nm} ${ny}).`],
    ];
  }
  const files = (slug, title, date) => {
    const url = `${SITE}/protocols/${slug}.html`, [y, m, d] = date.split("-"), today = new Date().toLocaleDateString("en-CA");
    const tex = title.replace(/[&%$#_{}]/g, "\\$&");
    return {
      ris: `TY  - ELEC\r\nAU  - Shovon, Shahriar Rahman\r\nTI  - ${title}\r\nT2  - Protocol World\r\nPY  - ${y}\r\nDA  - ${y}/${m}/${d}\r\nY2  - ${today.replace(/-/g, "/")}\r\nUR  - ${url}\r\nER  - \r\n`,
      bib: `@misc{protocolworld-${slug},\n  author = {Shovon, Shahriar Rahman},\n  title = {{${tex}}},\n  year = {${y}},\n  howpublished = {Protocol World, \\url{${url}}},\n  note = {Accessed: ${today}}\n}\n`,
    };
  };

  const css = document.createElement("style");
  css.textContent = `.pwc-row{display:flex;gap:10px;margin-top:10px}.pwc-row button{flex:1;padding:9px 12px;border-radius:10px;border:1px solid #c9983a;background:#fff;color:#450a16;font:600 .85rem Inter,system-ui,sans-serif;cursor:pointer}.pwc-row button:hover{background:#f6ecd8}
main .pwc-row{max-width:340px;margin:0 0 10px}@media print{.pwc-row,.pwc{display:none!important}}
.pwc{border:0;border-top:5px solid #c9983a;border-radius:18px;padding:26px;width:min(660px,calc(100% - 28px));max-height:86vh;overflow:auto;color:#1b1416;font:15px/1.55 Inter,system-ui,sans-serif;box-shadow:0 40px 80px -20px rgba(0,0,0,.5)}.pwc::backdrop{background:rgba(27,20,22,.6)}
.pwc h3{font:700 1.5rem/1.2 'Cormorant Garamond',Georgia,serif;color:#450a16;margin:0 36px 14px 0}.pwc .x{position:absolute;right:12px;top:8px;border:0;background:none;font-size:1.9rem;line-height:1;cursor:pointer;color:#6b5f62}
.pwc .f{display:grid;grid-template-columns:84px 1fr auto;gap:12px;align-items:start;padding:12px 0;border-top:1px solid #eadfce}.pwc .f span{overflow-wrap:anywhere}.pwc .b{border:1px solid #7d1428;border-radius:8px;background:#fff;color:#7d1428;font:600 .82rem Inter,sans-serif;padding:6px 12px;cursor:pointer}.pwc .b:hover{background:#7d1428;color:#fff}
.pwc .d{display:flex;flex-wrap:wrap;gap:10px;align-items:center;border-top:1px solid #eadfce;padding-top:14px}.pwc li{margin:0 0 12px}.pwc ol{padding-left:22px}.pwc a{color:#7d1428;text-decoration:underline}.pwc .n{font-size:.83rem;color:#6b5f62}
@media(max-width:520px){.pwc .f{grid-template-columns:1fr auto}.pwc .f span{grid-column:1/-1;grid-row:2}}`;
  document.head.appendChild(css);

  let box;
  function open(html) {
    if (!box) {
      box = document.createElement("dialog"); box.className = "pwc"; document.body.appendChild(box);
      box.addEventListener("click", (e) => { if (e.target === box || e.target.closest(".x")) box.close(); });
    }
    box.innerHTML = `<button type="button" class="x" aria-label="Close">×</button>${html}`; box.showModal(); box.scrollTop = 0;
  }
  function openCite({ slug, title, date }) {
    open(`<h3>How to cite this protocol</h3>` + formats(slug, title, date).map(([n, h]) => `<div class="f"><b>${n}</b><span>${h}</span><button type="button" class="b copy">Copy</button></div>`).join("") +
      `<div class="d"><b>Download</b><button type="button" class="b" data-x="ris">EndNote / Zotero / Mendeley (.ris)</button><button type="button" class="b" data-x="bib">BibTeX (.bib)</button></div>`);
    box.querySelectorAll(".copy").forEach((b) => b.onclick = async () => {
      const span = b.previousElementSibling;
      try { await navigator.clipboard.writeText(span.textContent); b.textContent = "Copied"; }
      catch (e) { getSelection().selectAllChildren(span); b.textContent = "Selected"; }
      setTimeout(() => { b.textContent = "Copy"; }, 1800);
    });
    box.querySelectorAll("[data-x]").forEach((b) => b.onclick = () => {
      const a = document.createElement("a"), u = URL.createObjectURL(new Blob([files(slug, title, date)[b.dataset.x]], { type: "text/plain" }));
      a.href = u; a.download = `${slug}.${b.dataset.x}`; a.click(); setTimeout(() => URL.revokeObjectURL(u), 5000);
    });
  }
  function openBy({ slug, title }) {
    const c = list(slug);
    const items = c.map((x) => `<li>${esc(x.authors)}${x.authors ? " " : ""}${/^https:\/\//.test(x.url || "") ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a>` : esc(x.title)}${x.journal ? ` <i>${esc(x.journal)}</i>` : ""}${x.year ? ` (${esc(x.year)})` : ""}</li>`).join("");
    const mail = `mailto:contact@protocolworld.org?subject=${encodeURIComponent("Citation of: " + title)}&body=${encodeURIComponent(`Protocol: ${SITE}/protocols/${slug}.html\nPaper title and DOI: `)}`;
    open(`<h3>Cited by ${c.length}</h3><p><b>${esc(title)}</b></p>${c.length ? `<ol>${items}</ol>` : "<p>No citing papers found yet.</p>"}
      <p class="n">Papers in Europe PMC are checked every day${UPDATED ? ` (last change: ${esc(UPDATED)})` : ""}. Cited this protocol and don't see your paper? <a href="${esc(mail)}">Tell us</a>.</p>`);
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest(".pwc-cite,.pwc-by"); if (!b) return;
    (b.classList.contains("pwc-cite") ? openCite : openBy)(b.dataset);
  });
  fetch(ROOT + "data/citations.json", { cache: "no-cache" }).then((r) => r.json()).then((j) => {
    DATA = j.protocols || {}; UPDATED = j.updated || "";
    document.querySelectorAll(".pwc-by").forEach((b) => { b.querySelector("b").textContent = list(b.dataset.slug).length; });
  }).catch(() => {});
})();
