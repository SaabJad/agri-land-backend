import { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import CropFieldScene from './CropFieldScene.jsx';
import GrowthOrb from './GrowthOrb.jsx';
import CustomCursor from './CustomCursor.jsx';
import MagneticButton from './MagneticButton.jsx';
import { prefersReducedMotion } from '../../lib/motionTokens.js';

gsap.registerPlugin(ScrollTrigger);

function supportsWebGL() {
  try {
    const canvas = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
  } catch (_) {
    return false;
  }
}

const FEATURES = [
  { title: 'AI Growth-Stage Prediction', body: 'A trained model reads real plot conditions and tells you exactly where each crop is in its lifecycle — not a guess, not a calendar default.' },
  { title: 'Real Weather, Real GDD', body: 'Live NASA POWER climate data feeds every irrigation and harvest estimate, recomputed as conditions change.' },
  { title: 'Your Farm, Rendered Live', body: 'A real-time 3D twin of your actual plots — walk the rows, simulate weather, preview how growth unfolds over time.' },
];

/* The pre-auth landing experience. A fixed-position WebGL crop field sits behind a taller
   (400vh) scrolling content layer; GSAP ScrollTrigger reads scroll progress and drives the
   scene's day/night lighting + camera drift directly (via CropFieldScene's imperative
   setProgress), while separate ScrollTriggers fire a one-time staggered reveal on each content
   section as it enters view. Lenis replaces native scroll with smoother physics and feeds
   ScrollTrigger its scroll position every tick — the standard pairing for this effect.

   onEnter fires when the farmer clicks through into the real app (existing Auth/Onboarding flow,
   completely unchanged) — this component unmounts at that point and all its GSAP/Lenis/WebGL
   resources are torn down with it. */
export default function Landing({ onEnter }) {
  const containerRef = useRef(null);
  const sceneRef = useRef(null);
  const growthOrbRef = useRef(null);
  const lenisRef = useRef(null);
  const [webglOk] = useState(() => typeof window !== 'undefined' && supportsWebGL());
  const reduced = prefersReducedMotion();

  useEffect(() => {
    const sectionEls = containerRef.current.querySelectorAll('[data-reveal]');

    if (reduced) {
      // Content should still appear, just without the motion — no Lenis, no scrub, no stagger.
      gsap.set(sectionEls, { opacity: 1, y: 0 });
      if (sceneRef.current) sceneRef.current.setProgress(0.7); // a pleasant static "day" look
      return;
    }

    const lenis = new Lenis({ duration: 1.1, smoothWheel: true });
    lenisRef.current = lenis;
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add((time) => lenis.raf(time * 1000));
    gsap.ticker.lagSmoothing(0);

    const sceneTrigger = ScrollTrigger.create({
      trigger: containerRef.current,
      start: 'top top',
      end: 'bottom bottom',
      scrub: true,
      onUpdate: (self) => {
        if (sceneRef.current) sceneRef.current.setProgress(self.progress);
        if (growthOrbRef.current) growthOrbRef.current.setProgress(self.progress);
      },
    });

    const sectionTriggers = Array.from(sectionEls).map((el) =>
      gsap.fromTo(
        el,
        { opacity: 0, y: 36 },
        {
          opacity: 1, y: 0, duration: 0.9, ease: 'power3.out',
          stagger: 0.08,
          scrollTrigger: { trigger: el, start: 'top 85%', once: true },
        },
      )
    );

    return () => {
      sceneTrigger.kill();
      sectionTriggers.forEach((tw) => tw.scrollTrigger?.kill());
      lenis.destroy();
      gsap.ticker.remove((time) => lenis.raf(time * 1000));
    };
  }, [reduced]);

  return (
    <div className="landing-root" ref={containerRef} data-theme="dark">
      <CustomCursor />

      <div className="landing-canvas-layer">
        {webglOk ? (
          <CropFieldScene ref={sceneRef} />
        ) : (
          <div className="landing-fallback-bg" aria-hidden="true" />
        )}
        <div className="landing-veil" aria-hidden="true" />
      </div>

      <GrowthOrb ref={growthOrbRef} />

      <div className="landing-content">
        <section className="landing-hero">
          <div className="landing-eyebrow" data-reveal>From seed to harvest</div>
          <h1 className="landing-h1" data-reveal>
            Farming, <span className="landing-glow-text">guided by AI</span>.
          </h1>
          <p className="landing-lede" data-reveal>
            AgriLand fuses real climate data, a trained growth-stage model, and a live 3D twin of
            your fields into one view of what your crops are actually doing — and what to do next.
          </p>
          <div data-reveal>
            <MagneticButton onClick={onEnter} className="landing-cta">
              Enter the Farm →
            </MagneticButton>
          </div>
        </section>

        {FEATURES.map((f) => (
          <section className="landing-feature" key={f.title}>
            <div className="landing-glass-panel" data-reveal>
              <h2 className="landing-h2">{f.title}</h2>
              <p className="landing-body">{f.body}</p>
            </div>
          </section>
        ))}

        <section className="landing-final-cta">
          <div data-reveal>
            <h2 className="landing-h2" style={{ marginBottom: 28 }}>Your field is waiting.</h2>
            <MagneticButton onClick={onEnter} className="landing-cta">
              Get Started →
            </MagneticButton>
          </div>
        </section>
      </div>
    </div>
  );
}
