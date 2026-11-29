// Assistant markdown → safe HTML for the chat bubble.
// Model text is untrusted (prompt injection). Rules:
// - Raw HTML from the model is escaped as text (decision log row 42).
// - Markdown links never become <a href>: a click must not navigate the WebView off file://.
// - DOMPurify still strips any leftover anchors/hrefs as a second layer.
import DOMPurify from "dompurify";
import { Marked } from "marked";

export function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Marked renderer: links become "label (url)" text, never a navigable anchor. */
export function linkAsText(href: string | null | undefined, text: string): string {
  const label = escapeHtml(text || href || "");
  const url = escapeHtml(href || "");
  if (!url || url === label) {
    return label;
  }
  return label + " (" + url + ")";
}

const markdown = new Marked({
  async: false,
  renderer: {
    html({ text, block }: { text: string; block?: boolean }) {
      return block ? "<p>" + escapeHtml(text) + "</p>" : escapeHtml(text);
    },
    link({ href, text }: { href?: string | null; text: string }) {
      return linkAsText(href, text);
    },
  },
});

/** DOMPurify options: forbid anchors and href even if a future marked path reintroduces them. */
export const PURIFY_OPTIONS = {
  FORBID_TAGS: ["a"],
  FORBID_ATTR: ["href", "xlink:href"],
};

export function renderAssistantMarkdown(text: string): string {
  const dirty = markdown.parse(text, { async: false }) as string;
  return DOMPurify.sanitize(dirty, PURIFY_OPTIONS);
}
