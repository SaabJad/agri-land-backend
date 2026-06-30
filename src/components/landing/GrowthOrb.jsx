import { forwardRef, useImperativeHandle, useRef } from 'react';
import { prefersReducedMotion } from '../../lib/motionTokens.js';

const STAGES = [
  { at: 0,    label: 'Seed' },
  { at: 0.32, label: 'Germination' },
  { at: 0.64, label: 'Vegetative' },
  { at: 0.88, label: 'Mature' },
];

// Stem height grows continuously across this input range, clamped at both ends — reaches full
// height a little before the "Mature" stage threshold so it's not still visibly rising right at
// the very end.
const STEM_GROWTH_RANGE = [0.04, 0.85];

function stageLabelFor(growth) {
  let label = STAGES[0].label;
  for (const s of STAGES) {
    if (growth >= s.at) label = s.label;
  }
  return label;
}

function remap(value, inLo, inHi, outLo, outHi) {
  const t = Math.min(1, Math.max(0, (value - inLo) / (inHi - inLo)));
  return outLo + t * (outHi - outLo);
}

/* Replaces what used to be a plain decorative sphere floating in the 3D scene: a self-contained
   SVG illustration of a maize plant growing from seed to a tasseled, mature stalk, scrubbed by
   the same scroll progress (0-1) that drives the 3D field's day/night transition — so by the time
   a visitor reaches the bottom of the page ("Your field is waiting"), the plant has grown all the
   way up, mirroring the "from seed to harvest" tagline. Stage checkpoints (see STAGES above) land
   at roughly 0 / 33% / 66% / 100% scroll, matching the four named growth stages exactly.

   Driven by direct DOM/attribute mutation (refs), not React state, for the same reason the 3D
   scene is: this updates on every scroll tick via GSAP's ScrollTrigger, and routing that through
   setState would re-render the whole tree for no visual benefit. The whole plant group scales
   vertically from its base (uniform "rising out of the soil" growth) while individual leaves/
   tassel/seed cross-fade in and out at their own thresholds layered on top — two independent,
   cheap transforms rather than true path morphing. */
const GrowthOrb = forwardRef(function GrowthOrb(_props, ref) {
  // Read once at mount — under reduced motion the plant renders fully mature from the start
  // (seed hidden, every leaf/tassel/cob visible, full height) and setProgress below becomes a
  // permanent no-op, rather than freezing wherever scroll happened to be on first render.
  const reduced = useRef(prefersReducedMotion()).current;

  const plantGroupRef = useRef(null);
  const seedRef = useRef(null);
  const leafRefs = [useRef(null), useRef(null), useRef(null), useRef(null), useRef(null)];
  const tasselRef = useRef(null);
  const cobRef = useRef(null);
  const labelRef = useRef(null);
  const lastLabelRef = useRef(null);

  useImperativeHandle(ref, () => ({
    setProgress(growth) {
      if (reduced) return;
      const g = Math.min(1, Math.max(0, growth));

      if (plantGroupRef.current) {
        const h = remap(g, STEM_GROWTH_RANGE[0], STEM_GROWTH_RANGE[1], 0.05, 1);
        plantGroupRef.current.setAttribute('transform', `translate(60,128) scale(1,${h}) translate(-60,-128)`);
      }
      if (seedRef.current) {
        seedRef.current.style.opacity = g <= 0.05 ? 1 : g >= 0.12 ? 0 : 1 - (g - 0.05) / (0.12 - 0.05);
      }

      const fadeRanges = [[0.34, 0.44], [0.42, 0.52], [0.52, 0.62], [0.68, 0.78], [0.76, 0.86]];
      leafRefs.forEach((r, i) => {
        if (!r.current) return;
        const [start, end] = fadeRanges[i];
        r.current.style.opacity = g <= start ? 0 : g >= end ? 1 : (g - start) / (end - start);
      });
      if (tasselRef.current) {
        tasselRef.current.style.opacity = g <= 0.8 ? 0 : g >= 0.9 ? 1 : (g - 0.8) / (0.9 - 0.8);
      }
      if (cobRef.current) {
        cobRef.current.style.opacity = g <= 0.85 ? 0 : g >= 0.94 ? 1 : (g - 0.85) / (0.94 - 0.85);
      }

      const label = stageLabelFor(g);
      if (labelRef.current && lastLabelRef.current !== label) {
        lastLabelRef.current = label;
        labelRef.current.textContent = label;
      }
    },
  }));

  return (
    <div className="growth-orb">
      <div className="growth-orb-glow" aria-hidden="true" />
      <svg className="growth-orb-svg" viewBox="0 0 120 150" aria-hidden="true">
        <ellipse cx="60" cy="130" rx="40" ry="7" fill="#04140a" opacity="0.7" />
        <line x1="24" y1="128" x2="96" y2="128" stroke="var(--g-300)" strokeWidth="1.5" opacity="0.35" strokeLinecap="round" />

        <ellipse ref={seedRef} cx="60" cy="123" rx="5" ry="6.5" fill="var(--g-500)" style={{ opacity: reduced ? 0 : 1 }} />

        {/* Two nested groups, deliberately not one: the outer one only ever gets its `transform`
            attribute written by setProgress (plain scale-from-base growth); the inner one only
            ever gets the CSS sway animation (rotate, around transform-box:fill-box). Mixing both
            mechanisms on the SAME element measurably miscomputes the transform origin in Chromium
            — confirmed by getBoundingClientRect() landing ~108px away from where the math says it
            should, which is exactly why the plant was invisible (scaled down into empty space)
            rather than just oddly positioned. */}
        <g ref={plantGroupRef} transform={reduced ? undefined : 'translate(60,128) scale(1,0.05) translate(-60,-128)'}>
          <g className={reduced ? '' : 'growth-orb-sway'}>
            <path d="M60 128 C58 100, 62 70, 60 38" stroke="var(--g-500)" strokeWidth="4" strokeLinecap="round" fill="none" />

            <path ref={leafRefs[0]} d="M59 118 C44 114, 32 104, 28 90 C45 91, 56 102, 59 118Z" fill="var(--g-500)" style={{ opacity: reduced ? 1 : 0 }} />
            <path ref={leafRefs[1]} d="M61 108 C77 103, 88 92, 92 82 C75 84, 64 95, 61 108Z" fill="var(--g-400)" style={{ opacity: reduced ? 1 : 0 }} />
            <path ref={leafRefs[2]} d="M60 96 C46 92, 35 83, 32 70 C47 71, 57 81, 60 96Z" fill="var(--g-500)" style={{ opacity: reduced ? 1 : 0 }} />
            <path ref={leafRefs[3]} d="M61 84 C75 80, 84 70, 86 58 C73 60, 63 70, 61 84Z" fill="var(--g-400)" style={{ opacity: reduced ? 1 : 0 }} />
            <path ref={leafRefs[4]} d="M60 70 C49 66, 41 58, 38 48 C49 50, 57 58, 60 70Z" fill="var(--g-500)" style={{ opacity: reduced ? 1 : 0 }} />

            <g ref={tasselRef} style={{ opacity: reduced ? 1 : 0 }}>
              <path d="M60 38 L56 22" stroke="var(--g-600)" strokeWidth="2" strokeLinecap="round" />
              <path d="M60 38 L60 19" stroke="var(--g-600)" strokeWidth="2" strokeLinecap="round" />
              <path d="M60 38 L64 22" stroke="var(--g-600)" strokeWidth="2" strokeLinecap="round" />
            </g>
            <ellipse ref={cobRef} cx="70" cy="60" rx="5" ry="12" fill="var(--g-600)" transform="rotate(18 70 60)" style={{ opacity: reduced ? 1 : 0 }} />
          </g>
        </g>
      </svg>
      <div className="growth-orb-label" ref={labelRef}>{reduced ? 'Mature' : 'Seed'}</div>
    </div>
  );
});

export default GrowthOrb;
