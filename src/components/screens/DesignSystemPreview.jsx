import AmbientBackground from '../ui/AmbientBackground.jsx';
import GlassCard from '../ui/GlassCard.jsx';
import Button from '../ui/Button.jsx';
import Input from '../ui/Input.jsx';
import Badge from '../ui/Badge.jsx';
import StatCounter from '../ui/StatCounter.jsx';
import Reveal from '../ui/Reveal.jsx';

const GREEN_SCALE = ['50', '100', '200', '300', '400', '500', '600', '700', '800', '900'];
const CYAN_SCALE = GREEN_SCALE;

function Swatch({ varName, label }) {
  return (
    <div style={{ textAlign: 'center' }}>
      <div
        style={{
          width: 56, height: 56, borderRadius: 12,
          background: `var(${varName})`,
          border: '1px solid var(--at-border-default)',
          marginBottom: 8,
        }}
      />
      <div className="at-body--sm at-body" style={{ fontSize: 11 }}>{label}</div>
    </div>
  );
}

function Section({ eyebrow, title, children }) {
  return (
    <Reveal y={20}>
      <section style={{ marginBottom: 64 }}>
        <div className="at-eyebrow" style={{ marginBottom: 8 }}>{eyebrow}</div>
        <h2 className="at-display at-h2" style={{ marginBottom: 24 }}>{title}</h2>
        {children}
      </section>
    </Reveal>
  );
}

/* Living style guide for the new "futuristic agri-tech" design system — every token and shared
   component rendered together so it can be reviewed in one place before any real page is
   migrated onto it. Reachable at /?preview=design-system (see App.jsx) without touching the
   normal onboarding/dashboard flow at all. Nothing on this page is wired to real farm data. */
export default function DesignSystemPreview() {
  return (
    <div className="at-root" data-theme={document.documentElement.getAttribute('data-theme') || 'dark'}>
      <AmbientBackground />
      <div style={{ position: 'relative', zIndex: 1, maxWidth: 980, margin: '0 auto', padding: '72px 32px 120px' }}>
        <Reveal>
          <div className="at-eyebrow" style={{ marginBottom: 12 }}>Design System — v2 Preview</div>
          <h1 className="at-display at-h1" style={{ marginBottom: 16 }}>
            Futuristic Agri-Tech
          </h1>
          <p className="at-body" style={{ maxWidth: 560, fontSize: 18, marginBottom: 56 }}>
            A sleek, premium dark theme for AgriLand — glass surfaces, vibrant green + electric
            cyan accents, and tasteful motion. Visual layer only; nothing here touches real data
            or app logic.
          </p>
        </Reveal>

        <Section eyebrow="Color" title="Palette">
          <p className="at-body" style={{ marginBottom: 24 }}>
            Primary green (growth) + secondary cyan (data/tech) on a deep, slightly green-black
            base — never pure neutral black.
          </p>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 28 }}>
            {GREEN_SCALE.map((s) => <Swatch key={s} varName={`--at-green-${s}`} label={s} />)}
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 28 }}>
            {CYAN_SCALE.map((s) => <Swatch key={s} varName={`--at-cyan-${s}`} label={s} />)}
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <Swatch varName="--at-warning" label="warning" />
            <Swatch varName="--at-danger" label="danger" />
            <Swatch varName="--at-bg-base" label="bg-base" />
            <Swatch varName="--at-bg-surface" label="bg-surface" />
          </div>
        </Section>

        <Section eyebrow="Typography" title="Type scale">
          <GlassCard>
            <div className="at-display" style={{ fontSize: 'var(--at-text-4xl)', marginBottom: 12 }}>Space Grotesk 4xl</div>
            <div className="at-display" style={{ fontSize: 'var(--at-text-3xl)', marginBottom: 12 }}>Space Grotesk 3xl</div>
            <div className="at-display" style={{ fontSize: 'var(--at-text-2xl)', marginBottom: 16 }}>Space Grotesk 2xl</div>
            <p className="at-body" style={{ fontSize: 'var(--at-text-lg)' }}>Inter — body large. The quick brown fox jumps over the lazy dog.</p>
            <p className="at-body" style={{ marginTop: 8 }}>Inter — body base. The quick brown fox jumps over the lazy dog.</p>
            <p className="at-body at-body--sm" style={{ marginTop: 8 }}>Inter — body small / captions.</p>
          </GlassCard>
        </Section>

        <Section eyebrow="Surfaces" title="Glass cards">
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 20 }}>
            <Reveal delay={0}><GlassCard><div className="at-display" style={{ fontSize: 18, marginBottom: 6 }}>Plain</div><p className="at-body at-body--sm">Default glass surface.</p></GlassCard></Reveal>
            <Reveal delay={0.06}><GlassCard interactive><div className="at-display" style={{ fontSize: 18, marginBottom: 6 }}>Interactive</div><p className="at-body at-body--sm">Hover to lift.</p></GlassCard></Reveal>
            <Reveal delay={0.12}><GlassCard glow="green"><div className="at-display" style={{ fontSize: 18, marginBottom: 6 }}>Glow — green</div><p className="at-body at-body--sm">For a featured metric.</p></GlassCard></Reveal>
            <Reveal delay={0.18}><GlassCard glow="cyan"><div className="at-display" style={{ fontSize: 18, marginBottom: 6 }}>Glow — cyan</div><p className="at-body at-body--sm">Secondary emphasis.</p></GlassCard></Reveal>
          </div>
        </Section>

        <Section eyebrow="Actions" title="Buttons">
          <GlassCard>
            <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', alignItems: 'center' }}>
              <Button variant="primary">Primary action</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="primary" disabled>Disabled</Button>
            </div>
          </GlassCard>
        </Section>

        <Section eyebrow="Forms & status" title="Inputs &amp; badges">
          <GlassCard>
            <div style={{ maxWidth: 320, marginBottom: 24 }}>
              <Input label="Plot name" placeholder="North Field" />
            </div>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <Badge tone="green">Healthy</Badge>
              <Badge tone="cyan">Tasseling</Badge>
              <Badge tone="amber">Needs water</Badge>
              <Badge tone="danger">Disease risk</Badge>
            </div>
          </GlassCard>
        </Section>

        <Section eyebrow="Motion" title="Animated stats">
          <p className="at-body" style={{ marginBottom: 24 }}>
            Counts up once when scrolled into view. Animated via{' '}
            <code style={{ color: 'var(--at-cyan-300)' }}>motion</code> (Framer Motion's current
            package) — mutates a ref's text directly per frame rather than calling React state,
            so several of these ticking at once stay cheap.
          </p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 20 }}>
            <GlassCard glow="green">
              <StatCounter value={94} suffix="%" />
              <div className="at-stat-label">AI confidence</div>
            </GlassCard>
            <GlassCard>
              <StatCounter value={12450} />
              <div className="at-stat-label">Plants tracked</div>
            </GlassCard>
            <GlassCard glow="cyan">
              <StatCounter value={18.4} decimals={1} suffix="mm" />
              <div className="at-stat-label">Recommended irrigation</div>
            </GlassCard>
          </div>
        </Section>

        <Reveal>
          <GlassCard className="at-body--sm" style={{ color: 'var(--at-text-tertiary)' }}>
            <strong style={{ color: 'var(--at-text-secondary)' }}>Motion library:</strong> motion
            (Framer Motion's current package), used only for entrance reveals, hover/press
            micro-interactions, and the stat counters. The ambient background and all "page"
            transitions are plain CSS animations/transitions — zero extra JS cost, and they work
            with this app's existing "screens always mounted, visibility toggled by class" pattern
            (required so the embedded Unity WebGL view never unmounts when switching tabs).
            Everything respects <code>prefers-reduced-motion</code>.
          </GlassCard>
        </Reveal>
      </div>
    </div>
  );
}
