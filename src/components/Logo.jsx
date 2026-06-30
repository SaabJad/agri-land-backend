const SIZES = { sm: 32, md: 48, lg: 68 };

/* AgriLand brand mark v2: a young sprout whose two leaf-tips end in small glowing "node" dots —
   the AI hint — joined by a faint dashed line into a tiny 3-node graph (the stem's growing tip is
   the third node), with three short field-row strokes at the base. No badge/background shape
   this time: the mark itself is the icon, meant to glow directly against the app's near-black
   surfaces rather than sit in a colored square. Renders unfilled/static under
   prefers-reduced-motion via the .logo-mark--static class (see logo.css) — the grow-in is a
   flourish, the mark must still read correctly without it. */
export default function Logo({ size = 'md', withWordmark = false, className = '' }) {
  const px = SIZES[size] || SIZES.md;

  return (
    <span className={`logo-mark ${className}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 12 }}>
      <svg width={px} height={px} viewBox="0 0 44 44" aria-hidden="true" style={{ flexShrink: 0, overflow: 'visible' }}>
        <g className="lm-rows" opacity="0.55">
          <path d="M7 37c4-1.3 7-1.3 11 0" stroke="var(--g-300)" strokeWidth="1.4" strokeLinecap="round" fill="none" />
          <path d="M16 39c4-1.3 8-1.3 12 0" stroke="var(--g-300)" strokeWidth="1.4" strokeLinecap="round" fill="none" />
          <path d="M27 37c4-1.3 7-1.3 10 0" stroke="var(--g-300)" strokeWidth="1.4" strokeLinecap="round" fill="none" />
        </g>

        <path className="lm-synapse" d="M10 9 L22 12 L34 7" stroke="var(--g-700)" strokeWidth="1" strokeDasharray="2 3" fill="none" opacity="0.5" />

        <path className="lm-leaf lm-leaf-l" d="M22 24c-6-1-11-6-12-15 7 1 11 6 12 15z" fill="var(--g-500)" />
        <path className="lm-leaf lm-leaf-r" d="M22 21c6-2 11-7 12-14-7 0-11 5-12 14z" fill="var(--g-400)" />

        <path className="lm-stem" d="M22 36c-1-8 1-16 0-24" stroke="var(--g-500)" strokeWidth="2.4" strokeLinecap="round" fill="none" />

        <circle className="lm-node lm-node-top" cx="22" cy="12" r="2.1" fill="var(--g-600)" />
        <circle className="lm-node lm-node-l" cx="10" cy="9" r="2.1" fill="var(--g-600)" />
        <circle className="lm-node lm-node-r" cx="34" cy="7" r="2.1" fill="var(--g-600)" />
      </svg>
      {withWordmark && (
        <span style={{ fontFamily: 'var(--font-d)', fontWeight: 700, fontSize: px * 0.42, letterSpacing: '-.02em', color: 'var(--txt)' }}>
          Agri<span style={{ color: 'var(--g-500)' }}>Land</span>
        </span>
      )}
    </span>
  );
}
