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
  } catch (_) { return false; }
}

/* ── Card illustrations ───────────────────────────────────────────── */

/** Card 1: pulsing data radar — 3 inputs (weather, soil, crop) converging to a prediction */
function IllustrationPrediction() {
  return (
    <svg viewBox="0 0 260 120" style={{ width:'100%', height:110, display:'block', marginBottom:20, overflow:'visible' }}>
      <defs>
        <radialGradient id="gPred" cx="50%" cy="50%">
          <stop offset="0%" stopColor="#00e676" stopOpacity=".35" />
          <stop offset="100%" stopColor="#00e676" stopOpacity="0" />
        </radialGradient>
      </defs>
      {/* Pulsing rings */}
      {[28,46,64].map((r,i) => (
        <circle key={r} cx="130" cy="60" r={r} fill="none" stroke="#00e676" strokeWidth="0.8" strokeOpacity={0.35 - i*0.08}>
          <animate attributeName="r" values={`${r};${r+10};${r}`} dur={`${2.2+i*0.4}s`} repeatCount="indefinite"/>
          <animate attributeName="stroke-opacity" values={`${0.35-i*0.08};0.08;${0.35-i*0.08}`} dur={`${2.2+i*0.4}s`} repeatCount="indefinite"/>
        </circle>
      ))}
      {/* Center glow */}
      <circle cx="130" cy="60" r="22" fill="url(#gPred)"/>
      <circle cx="130" cy="60" r="12" fill="#00e676" fillOpacity=".18" stroke="#00e676" strokeWidth="1.4"/>
      {/* Central crop icon */}
      <text x="130" y="65" textAnchor="middle" fontSize="14" fill="#00e676">🌽</text>
      {/* Three input nodes */}
      {[
        { x:28, y:22, label:'☁', desc:'NASA Weather' },
        { x:28, y:100, label:'🌱', desc:'Soil + Inputs' },
        { x:235, y:60, label:'📡', desc:'Real GDD' },
      ].map(({x,y,label,desc}) => (
        <g key={desc}>
          <circle cx={x} cy={y} r="14" fill="#0a2010" stroke="#00e676" strokeWidth="1" strokeOpacity=".5"/>
          <text x={x} y={y+4} textAnchor="middle" fontSize="11" fill="#00e676">{label}</text>
          {/* Connecting line */}
          <line x1={x > 130 ? x-14 : x+14} y1={y} x2={x > 130 ? 142 : 118} y2={60}
            stroke="#00e676" strokeWidth="0.7" strokeOpacity=".4" strokeDasharray="3 3">
            <animate attributeName="stroke-dashoffset" from="0" to="-12" dur="1.8s" repeatCount="indefinite"/>
          </line>
          {/* Moving data dot */}
          <circle r="2.5" fill="#00e676" fillOpacity=".9">
            <animateMotion dur={`${1.4 + (x===28&&y===22 ? 0 : x===28 ? 0.3 : 0.6)}s`} repeatCount="indefinite"
              path={`M${x > 130 ? x-14 : x+14},${y} L${x > 130 ? 142 : 118},60`}/>
          </circle>
          <text x={x + (x<50 ? -18 : 20)} y={y + (y<50 ? -6 : y>80 ? 16 : 4)}
            fontSize="7.5" fill="#00e676" fillOpacity=".55" textAnchor={x<50?'end':'start'}>{desc}</text>
        </g>
      ))}
      {/* Prediction label */}
      <text x="130" y="93" textAnchor="middle" fontSize="8.5" fill="#00e676" fillOpacity=".7" fontWeight="700" letterSpacing="1">STAGE PREDICTION</text>
    </svg>
  );
}

/** Card 2: isometric 3D farm grid with animated weather particles */
function IllustrationFarm3D() {
  const W = 260, H = 120;
  // Isometric grid: project (col, row) → screen (x, y)
  const isoX = (c, r) => W/2 + (c - r) * 18;
  const isoY = (c, r) => 38  + (c + r) * 9;
  const GCOLS = 7, GROWS = 5;
  const gridLines = [];
  for (let c = 0; c <= GCOLS; c++) {
    gridLines.push(`M${isoX(c,0)},${isoY(c,0)} L${isoX(c,GROWS)},${isoY(c,GROWS)}`);
  }
  for (let r = 0; r <= GROWS; r++) {
    gridLines.push(`M${isoX(0,r)},${isoY(0,r)} L${isoX(GCOLS,r)},${isoY(GCOLS,r)}`);
  }
  const plants = [];
  for (let c = 0; c < GCOLS; c++) for (let r = 0; r < GROWS; r++) {
    const px = isoX(c+0.5, r+0.5), py = isoY(c+0.5, r+0.5);
    plants.push({ px, py, h: 6 + Math.random()*6, k: `${c}-${r}` });
  }
  return (
    <svg viewBox="0 0 260 120" style={{ width:'100%', height:110, display:'block', marginBottom:20, overflow:'visible' }}>
      <defs>
        <radialGradient id="gFarm" cx="50%" cy="40%">
          <stop offset="0%" stopColor="#00e676" stopOpacity=".12"/>
          <stop offset="100%" stopColor="#00e676" stopOpacity="0"/>
        </radialGradient>
      </defs>
      {/* Glow overlay */}
      <ellipse cx="130" cy="60" rx="110" ry="55" fill="url(#gFarm)"/>
      {/* Isometric grid */}
      {gridLines.map((d,i) => <path key={i} d={d} stroke="#00e676" strokeWidth=".6" strokeOpacity=".22"/>)}
      {/* Corn plant silhouettes */}
      {plants.map(({px,py,h,k}) => (
        <g key={k}>
          <line x1={px} y1={py} x2={px} y2={py-h} stroke="#2a9a4a" strokeWidth="1.2" strokeLinecap="round"/>
          <line x1={px} y1={py-h*0.4} x2={px-4} y2={py-h*0.65} stroke="#2a9a4a" strokeWidth=".7" strokeLinecap="round"/>
          <line x1={px} y1={py-h*0.6} x2={px+4} y2={py-h*0.82} stroke="#2a9a4a" strokeWidth=".7" strokeLinecap="round"/>
          <circle cx={px} cy={py-h} r="1.2" fill="#c8a832" opacity=".7"/>
        </g>
      ))}
      {/* Rain particles */}
      {[40,80,120,160,200,230].map((x,i)=>(
        <line key={x} x1={x} y1={-5} x2={x-3} y2={8} stroke="#64b5f6" strokeWidth="1.2" strokeLinecap="round" opacity=".6">
          <animate attributeName="y1" values="-5;125" dur={`${0.8+i*0.12}s`} repeatCount="indefinite" begin={`${i*0.15}s`}/>
          <animate attributeName="y2" values="8;138" dur={`${0.8+i*0.12}s`} repeatCount="indefinite" begin={`${i*0.15}s`}/>
          <animate attributeName="x1" values={`${x};${x-3}`} dur={`${0.8+i*0.12}s`} repeatCount="indefinite" begin={`${i*0.15}s`}/>
          <animate attributeName="x2" values={`${x-3};${x-6}`} dur={`${0.8+i*0.12}s`} repeatCount="indefinite" begin={`${i*0.15}s`}/>
        </line>
      ))}
      {/* "SIMULATE" scanner sweep */}
      <line x1="0" y1="60" x2="260" y2="60" stroke="#00e676" strokeWidth="1" strokeOpacity=".35">
        <animate attributeName="y1" values="5;115;5" dur="3.5s" repeatCount="indefinite"/>
        <animate attributeName="y2" values="5;115;5" dur="3.5s" repeatCount="indefinite"/>
        <animate attributeName="stroke-opacity" values="0.35;0.1;0.35" dur="3.5s" repeatCount="indefinite"/>
      </line>
      <text x="130" y="112" textAnchor="middle" fontSize="8" fill="#00e676" fillOpacity=".55" fontWeight="700" letterSpacing="1">LIVE 3D TWIN · WEATHER SIMULATION</text>
    </svg>
  );
}

/** Card 3: leaf scan + AI chat diagnosis result */
function IllustrationAgent() {
  return (
    <svg viewBox="0 0 260 120" style={{ width:'100%', height:110, display:'block', marginBottom:20, overflow:'visible' }}>
      <defs>
        <clipPath id="clipLeaf">
          <ellipse cx="80" cy="60" rx="50" ry="45"/>
        </clipPath>
      </defs>
      {/* Leaf shape */}
      <ellipse cx="80" cy="60" rx="50" ry="45" fill="#0d2a14" stroke="#2a7a3a" strokeWidth="1.2"/>
      {/* Leaf veins */}
      {[-18,-9,0,9,18].map((dy,i)=>(
        <line key={i} x1="40" y1={60+dy*0.4} x2="120" y2={60+dy*0.8} stroke="#1e5a28" strokeWidth=".8" strokeOpacity=".8"/>
      ))}
      <line x1="80" y1="20" x2="80" y2="100" stroke="#1e5a28" strokeWidth="1.2" strokeOpacity=".6"/>
      {/* Scan line sweeping across leaf */}
      <rect x="30" y="15" width="3" height="90" fill="#00e676" fillOpacity=".4" rx="1">
        <animate attributeName="x" values="30;128;30" dur="2.4s" repeatCount="indefinite" calcMode="ease-in-out"/>
        <animate attributeName="fill-opacity" values="0.4;0.1;0.4" dur="2.4s" repeatCount="indefinite"/>
      </rect>
      {/* Detection box */}
      <rect x="52" y="38" width="34" height="26" fill="none" stroke="#ffeb3b" strokeWidth="1.2" strokeDasharray="3 2" rx="2">
        <animate attributeName="stroke-opacity" values="1;0.4;1" dur="1.6s" repeatCount="indefinite"/>
      </rect>
      <text x="69" y="71" textAnchor="middle" fontSize="7" fill="#ffeb3b" fontWeight="700">DETECTED</text>

      {/* Chat bubble */}
      <rect x="148" y="18" width="96" height="60" rx="10" fill="#0a1f10" stroke="#00e676" strokeWidth="1" strokeOpacity=".5"/>
      <polygon points="148,42 138,48 148,54" fill="#0a1f10" stroke="#00e676" strokeWidth="1" strokeOpacity=".5"/>
      <text x="196" y="36" textAnchor="middle" fontSize="7.5" fill="#00e676" fontWeight="700">AI DIAGNOSIS</text>
      <line x1="158" y1="42" x2="234" y2="42" stroke="#00e676" strokeWidth=".5" strokeOpacity=".3"/>
      {[
        { y:52, text:'⚠ Potassium deficiency', c:'#ffeb3b' },
        { y:62, text:'✓ Treatment plan ready', c:'#00e676' },
        { y:71, text:'📋 Monitor in 48h', c:'#aaa' },
      ].map(({y,text,c})=>(
        <text key={y} x="158" y={y} fontSize="7" fill={c}>{text}
          <animate attributeName="fill-opacity" values="0;1" dur=".5s" fill="freeze" begin={`${(y-52)*0.08}s`}/>
        </text>
      ))}
      <text x="130" y="112" textAnchor="middle" fontSize="8" fill="#00e676" fillOpacity=".55" fontWeight="700" letterSpacing="1">DIAGNOSE · TREAT · FOLLOW UP</text>
    </svg>
  );
}

const FEATURES = [
  {
    title: 'Predictions Built from Your Reality',
    body: 'Your soil answers, canopy observations, and planting date — combined with real NASA satellite weather — feed a model that pinpoints exactly where each crop stands. No calendars. No assumptions.',
    illustration: <IllustrationPrediction />,
  },
  {
    title: 'Walk Your Farm in 3D. Simulate Before It Happens.',
    body: 'A live 3D twin of your actual plots. Trigger a storm, a heat wave, or a week of drought and watch your harvest forecast shift in real time — before conditions arrive.',
    illustration: <IllustrationFarm3D />,
  },
  {
    title: 'A Field Expert, Always On Call',
    body: 'Photograph a leaf. Describe what you see. The agent identifies the pest or disease, proposes a specific treatment plan, and follows up if the problem persists.',
    illustration: <IllustrationAgent />,
  },
];

export default function Landing({ onEnter }) {
  const containerRef  = useRef(null);
  const sceneRef      = useRef(null);
  const growthOrbRef  = useRef(null);
  const lenisRef      = useRef(null);
  const [webglOk] = useState(() => typeof window !== 'undefined' && supportsWebGL());
  const reduced = prefersReducedMotion();

  useEffect(() => {
    const sectionEls = containerRef.current.querySelectorAll('[data-reveal]');

    if (reduced) {
      gsap.set(sectionEls, { opacity: 1, y: 0 });
      if (sceneRef.current) sceneRef.current.setProgress(0.7);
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
        if (sceneRef.current)     sceneRef.current.setProgress(self.progress);
        if (growthOrbRef.current) growthOrbRef.current.setProgress(self.progress);
      },
    });

    const sectionTriggers = Array.from(sectionEls).map((el) =>
      gsap.fromTo(el, { opacity: 0, y: 36 }, {
        opacity: 1, y: 0, duration: 0.9, ease: 'power3.out', stagger: 0.08,
        scrollTrigger: { trigger: el, start: 'top 85%', once: true },
      })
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
        {webglOk ? <CropFieldScene ref={sceneRef} /> : <div className="landing-fallback-bg" aria-hidden="true" />}
        <div className="landing-veil" aria-hidden="true" />
      </div>

      <GrowthOrb ref={growthOrbRef} />

      <div className="landing-content">
        <section className="landing-hero">
          <div className="landing-eyebrow" data-reveal>From seed to harvest</div>
          <h1 className="landing-h1" data-reveal>
            Precision agriculture,{' '}
            <span className="landing-glow-text">grown around your field</span>.
          </h1>
          <p className="landing-lede" data-reveal>
            AgriLand connects real NASA weather, your on-the-ground observations, and a live 3D
            twin of your plots — so you always know what your crop is doing, what's threatening
            it, and exactly what to do next.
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
              {f.illustration}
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
