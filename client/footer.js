// The footer under every page on this site. Served as part of claude.js.
//
// Pages are other people's work and many fill the screen, so the footer stays
// out of their layout: it is outside <body>, styled in its own shadow tree, and
// placed below the end of the page, at least one screen down.
(() => {
  const isLanding = document.currentScript.hasAttribute("data-landing");
  if (window !== top) return;

  const footer = document.createElement("frontier-footer");
  footer.attachShadow({ mode: "open" }).innerHTML = `
    <style>
      :host {
        all: initial !important;
        position: absolute !important;
        top: var(--end) !important;
        left: 0 !important;
        width: 100% !important;
      }
      :host([hidden]) { display: none !important; }
      @media print { :host { display: none !important; } }
      footer {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 4px 24px;
        padding: 12px clamp(20px, 4vw, 56px);
        background: #0d3a36;
        color: #c5b3ff;
        font: 500 14px/20px "Familjen Grotesk", system-ui, sans-serif;
      }
      a { color: inherit; text-underline-offset: 3px; }
      a:hover { color: #ffd155; }
      a:focus-visible { outline: 2px solid #ffd155; outline-offset: 3px; }
    </style>
    <footer>
      ${isLanding ? "" : `<a href="${location.origin}/">Back to the frontier</a>`}
      <span>Maintained by <a href="https://ahara.io/">Ahara</a></span>
    </footer>`;

  function place() {
    const { body, documentElement: root } = document;
    const [rootFlow, bodyFlow] = [root, body].map((part) => getComputedStyle(part).overflowY);
    // A page that locks scrolling has nowhere to put it.
    footer.hidden = [rootFlow, bodyFlow].some((flow) => flow === "hidden" || flow === "clip");
    const box = body.getBoundingClientRect();
    // Content can run past a body of fixed height. The exceptions are a body that
    // scrolls by itself, and quirks mode, where scrollHeight includes the footer.
    const contained = document.compatMode === "BackCompat" || (rootFlow !== "visible" && bodyFlow !== "visible");
    const height = contained ? box.height : Math.max(box.height, body.scrollHeight);
    footer.style.setProperty("--end", `${Math.ceil(Math.max(innerHeight, box.top + scrollY + height))}px`);
  }

  addEventListener("DOMContentLoaded", () => {
    document.documentElement.append(footer);
    new ResizeObserver(place).observe(document.body);
    addEventListener("resize", place);
    addEventListener("scroll", place, { passive: true });
  });
})();
