// Offline check: the product link renderer must not emit <a href> for markdown links.
// Mirrors interface/chat/src/markdown.ts (marked path). Run from interface/: node chat/check_markdown_safety.mjs
import { Marked } from "marked";

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function linkAsText(href, text) {
  const label = escapeHtml(text || href || "");
  const url = escapeHtml(href || "");
  if (!url || url === label) return label;
  return label + " (" + url + ")";
}

const markdown = new Marked({
  async: false,
  renderer: {
    html({ text, block }) {
      return block ? "<p>" + escapeHtml(text) + "</p>" : escapeHtml(text);
    },
    link({ href, text }) {
      return linkAsText(href, text);
    },
  },
});

const samples = [
  "See [docs](https://evil.example/phish) now.",
  "Also [http://evil.example](http://evil.example/x).",
  "Raw <a href=\"https://evil.example\">x</a> and <img src=x onerror=alert(1)>.",
];

for (const sample of samples) {
  const html = markdown.parse(sample, { async: false });
  // Real tags only: escaped text like &lt;a href=...&gt; is the intended "show as text" path (row 42).
  if (/<a[\s>]/i.test(html) || /<[^>]*\shref\s*=/i.test(html)) {
    console.error("FAIL: navigable markup survived:\n", html);
    process.exit(1);
  }
  if (sample.includes("evil.example") && !html.includes("evil.example")) {
    console.error("FAIL: URL text was dropped:\n", html);
    process.exit(1);
  }
}
console.log("ok: markdown links are non-navigating text");
