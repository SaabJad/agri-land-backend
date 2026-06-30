/* ═══════════════════════════════════════════════════════════════════════
   Shared motion constants — the JS-side counterpart to the CSS motion
   tokens (--t-fast/--t-mid/--t-slow, --ease-spring/--ease-out in
   variables.css). GSAP/Lenis/Three.js need real numbers and eases, not CSS
   custom properties, so this is the single place those values live for the
   landing experience — change a timing here, it's consistent everywhere
   GSAP touches, the same way editing variables.css is for plain CSS.
   ═══════════════════════════════════════════════════════════════════════ */

export const DURATION = {
  fast: 0.18,
  base: 0.45,
  slow: 0.9,
  scene: 1.4, // sky/lighting transitions tied to scroll scrub, not a fixed play length
};

export const EASE = {
  out: 'power3.out',
  inOut: 'power2.inOut',
  spring: 'back.out(1.4)',
};

// Brand colors as numeric Three.js-friendly hex (0xRRGGBB) — kept in sync with the CSS tokens
// in theme-dark.css (--g-500 etc). Three.js materials/lights take numeric hex, not CSS strings.
export const SCENE_COLOR = {
  green500: 0x00e676,
  green400: 0x00c853,
  green600: 0x2bffa0,
  green700: 0x69f0ae,
  black: 0x0a0a0a,
  nightSky: 0x050806,
  dawnSky: 0x0a1410,
  daySky: 0x0e1a12,
  nightSun: 0x224466,
  dawnSun: 0xff9d4d,
  daySun: 0xcfffe0,
};

// Scroll progress (0–1) thresholds for the three lighting "keyframes" the landing scene
// interpolates between. Exported so the scene component and any scroll-progress UI (e.g. a
// debug readout) agree on the same breakpoints.
export const TIME_OF_DAY_STOPS = { night: 0, dawn: 0.45, day: 1 };

export function prefersReducedMotion() {
  return typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
