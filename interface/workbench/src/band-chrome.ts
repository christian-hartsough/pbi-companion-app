/** Rune band density: collapse chrome from measured fit, not viewport media alone (B-14). */

export type BandDensity = "full" | "hide-word" | "compact" | "tight";

export const BAND_DENSITY_ORDER: BandDensity[] = ["full", "hide-word", "compact", "tight"];

/** Comfort gap between the connection pill and stage nav (px). Column-gap alone is not enough. */
export const BAND_MIN_GAP_PX = 16;

export const BAND_DENSITY_CLASSES: Record<BandDensity, readonly string[]> = {
  full: [],
  "hide-word": ["band-hide-word"],
  compact: ["band-hide-word", "band-compact"],
  tight: ["band-hide-word", "band-compact", "band-tight"],
};

export type RectLike = {
  left: number;
  right: number;
  top: number;
  bottom: number;
};

/** Intersection area of two axis-aligned boxes; pad expands each box before the test. */
export function overlapArea(a: RectLike, b: RectLike, pad = 0): number {
  const ax1 = a.left - pad;
  const ax2 = a.right + pad;
  const ay1 = a.top - pad;
  const ay2 = a.bottom + pad;
  const bx1 = b.left - pad;
  const bx2 = b.right + pad;
  const by1 = b.top - pad;
  const by2 = b.bottom + pad;
  const ox = Math.max(0, Math.min(ax2, bx2) - Math.max(ax1, bx1));
  const oy = Math.max(0, Math.min(ay2, by2) - Math.max(ay1, by1));
  return ox * oy;
}

export function gapBetween(left: RectLike, right: RectLike): number {
  return right.left - left.right;
}

export type BandFitMetrics = {
  gap: number;
  overlap: number;
  selectTruncated: boolean;
  minGap: number;
};

/** Whether the current density is acceptable for the measured band. */
export function densityFits(metrics: BandFitMetrics, density: BandDensity): boolean {
  if (metrics.overlap > 0) return false;
  if (metrics.gap < metrics.minGap) return false;
  // Hide "Connected" so the pill can show more of a long file name. Further
  // density steps do not grow the pill (max-width cap), so truncation alone
  // must not force icon-only stages when the pill↔nav gap is already fine.
  if (metrics.selectTruncated && density === "full") {
    return false;
  }
  return true;
}

/** Next denser step, or null when already tight. */
export function nextDensity(density: BandDensity): BandDensity | null {
  const i = BAND_DENSITY_ORDER.indexOf(density);
  if (i < 0 || i >= BAND_DENSITY_ORDER.length - 1) return null;
  return BAND_DENSITY_ORDER[i + 1];
}

export function applyDensityClasses(band: HTMLElement, density: BandDensity) {
  const all = new Set<string>();
  for (const classes of Object.values(BAND_DENSITY_CLASSES)) {
    for (const c of classes) all.add(c);
  }
  for (const c of all) band.classList.remove(c);
  for (const c of BAND_DENSITY_CLASSES[density]) band.classList.add(c);
  band.dataset.bandDensity = density;
}

function readMetrics(
  pill: HTMLElement,
  nav: HTMLElement,
  select: HTMLSelectElement | null,
  minGap: number,
): BandFitMetrics {
  const a = pill.getBoundingClientRect();
  const b = nav.getBoundingClientRect();
  const selectTruncated = !!(
    select && select.scrollWidth > select.clientWidth + 1
  );
  return {
    gap: gapBetween(a, b),
    overlap: overlapArea(a, b),
    selectTruncated,
    minGap,
  };
}

/**
 * Pick the least-dense band chrome that fits. Re-measure after each class change
 * so icon-only stages grow the side tracks before we decide to go tighter.
 */
export function chooseBandDensity(
  band: HTMLElement,
  pill: HTMLElement,
  nav: HTMLElement,
  select: HTMLSelectElement | null,
  minGap = BAND_MIN_GAP_PX,
): BandDensity {
  let density: BandDensity = "full";
  for (;;) {
    applyDensityClasses(band, density);
    // Force layout so the next metrics reflect this density.
    void band.offsetWidth;
    const metrics = readMetrics(pill, nav, select, minGap);
    if (densityFits(metrics, density)) return density;
    const nxt = nextDensity(density);
    if (!nxt) return density;
    density = nxt;
  }
}

let bandObserver: ResizeObserver | null = null;
let bandRaf = 0;

export function syncBandChromeDensity() {
  const band = document.querySelector<HTMLElement>(".rune-band");
  const pill = document.getElementById("session-connection");
  const nav = document.querySelector<HTMLElement>(".stage-nav");
  if (!band || !pill || !nav || band.closest("[hidden]")) return;
  const select = document.getElementById("session-file") as HTMLSelectElement | null;
  chooseBandDensity(band, pill, nav, select);
}

function scheduleBandChromeSync() {
  if (bandRaf) cancelAnimationFrame(bandRaf);
  bandRaf = requestAnimationFrame(() => {
    bandRaf = 0;
    syncBandChromeDensity();
  });
}

/** Observe the band (and theme/file changes) so density tracks container width, not only viewport. */
export function wireBandChromeDensity() {
  const band = document.querySelector<HTMLElement>(".rune-band");
  if (!band) return;

  syncBandChromeDensity();

  if (typeof ResizeObserver !== "undefined") {
    bandObserver?.disconnect();
    bandObserver = new ResizeObserver(() => scheduleBandChromeSync());
    bandObserver.observe(band);
    const start = band.querySelector(".band-start");
    if (start) bandObserver.observe(start);
    const nav = band.querySelector(".stage-nav");
    if (nav) bandObserver.observe(nav);
  } else {
    window.addEventListener("resize", scheduleBandChromeSync);
  }

  document.getElementById("session-file")?.addEventListener("change", scheduleBandChromeSync);
  document.addEventListener("rune:connected-file", scheduleBandChromeSync);
  // Theme swaps can change text metrics (light vs dark weight cues).
  const themeRoot = document.documentElement;
  const mo = new MutationObserver(() => scheduleBandChromeSync());
  mo.observe(themeRoot, { attributes: true, attributeFilter: ["data-theme"] });
}
