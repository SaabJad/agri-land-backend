import { forwardRef, useImperativeHandle, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { SCENE_COLOR } from '../../lib/motionTokens.js';

/* ── Field constants ─────────────────────────────────────────────── */
const ROWS = 13, COLS = 20;
const ROW_SPACING = 2.5, COL_SPACING = 1.6;
const COUNT = ROWS * COLS;
const NEAREST_ROW_OFFSET = 5;

// Real maize: 2–3 m tall, ~12 leaves per plant at full growth
const STEM_H = 2.6;
const N_LEAVES = 9;

// Per-leaf: height fraction along stalk, outward-droop angle (rad), scale factor
// Lower leaves splay wide; upper leaves arc more upright — matches real maize anatomy
const LEAF_Y   = [0.14, 0.23, 0.33, 0.43, 0.53, 0.62, 0.71, 0.80, 0.88];
const LEAF_ANG = [1.25, 1.12, 0.98, 0.84, 0.70, 0.57, 0.44, 0.32, 0.20];
const LEAF_SCL = [1.28, 1.16, 1.04, 0.93, 0.82, 0.71, 0.61, 0.51, 0.42];

/* ── Stalk ───────────────────────────────────────────────────────── */
function makeStalkGeometry() {
  // More segments for visible segmentation (nodes); tapers more aggressively at top
  const geo = new THREE.CylinderGeometry(0.028, 0.095, STEM_H, 8, 10, false);
  geo.translate(0, STEM_H / 2, 0);

  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const soil   = new THREE.Color(0x0a1e0c);  // near-black at soil line
  const stalkG = new THREE.Color(0x2f7f42);  // healthy mid-stalk green
  const topG   = new THREE.Color(0x3a9450);  // slightly lighter near crown
  const c      = new THREE.Color();

  for (let i = 0; i < pos.count; i++) {
    const y = THREE.MathUtils.clamp(pos.getY(i) / STEM_H, 0, 1);
    if (y < 0.35) {
      c.copy(soil).lerp(stalkG, y / 0.35);
    } else {
      c.copy(stalkG).lerp(topG, (y - 0.35) / 0.65);
    }
    colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

/* ── Leaf blade ──────────────────────────────────────────────────── */
// Real maize leaf is very long (≈1 m) relative to width (≈7–9 cm), with a
// prominent midrib that forms a visible fold. The blade arches outward from
// the stalk then droops: we bake a sine-arch into the Z axis of the geometry
// so the leaf has inherent 3D curvature rather than being a flat plane rotated
// into a droop. This gives the characteristic "banana arch" silhouette.
function makeLeafGeometry() {
  const L = 2.1;   // blade length
  const W = 0.185; // half-width — wider so leaves are clearly visible from any angle

  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  // Right edge: widens quickly, peaks at lower-third, tapers to sharp tip
  shape.bezierCurveTo( W*1.2, L*0.06,  W*1.05, L*0.28,  W*0.78, L*0.52);
  shape.bezierCurveTo( W*0.45, L*0.76, W*0.12,  L*0.91,  0,      L);
  // Left edge (mirror)
  shape.bezierCurveTo(-W*0.12, L*0.91,-W*0.45,  L*0.76, -W*0.78, L*0.52);
  shape.bezierCurveTo(-W*1.05, L*0.28,-W*1.2,   L*0.06,  0,      0);

  const geo = new THREE.ShapeGeometry(shape, 16);
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);

  // Agricultural greens: brighter and more saturated than before so they read
  // clearly in any lighting condition
  const midribDark  = new THREE.Color(0x1e6630);  // midrib — dark rich green
  const bladeGreen  = new THREE.Color(0x38a850);  // main blade — bright field green
  const bladeTip    = new THREE.Color(0x4bbf62);  // tip — slightly lighter
  const c = new THREE.Color();

  for (let i = 0; i < pos.count; i++) {
    const x  = pos.getX(i);
    const yN = THREE.MathUtils.clamp(pos.getY(i) / L, 0, 1);

    // Pronounced sine arch — the classic corn leaf "banana curve" baked into Z
    const arch = 0.28 * Math.sin(yN * Math.PI * 0.72);

    // Prominent midrib channel — visible fold along the centreline
    const distEdge = Math.abs(x) / W;
    const midrib   = -0.12 * (1 - distEdge * distEdge) * (1 - yN * 0.5);

    pos.setZ(i, arch + midrib);

    // Vertex colour: dark midrib → bright blade → lighter tip
    c.copy(midribDark).lerp(bladeGreen, Math.pow(distEdge, 0.6) * 0.85 + yN * 0.25);
    c.lerp(bladeTip, yN * 0.4);
    colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
  }

  geo.computeVertexNormals();
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

/* ── Tassel ──────────────────────────────────────────────────────── */
// Corn tassel: a main spike with 6-8 side branches angling outward
function makeTasselSpikeGeo() {
  const geo = new THREE.CylinderGeometry(0.009, 0.018, 0.58, 5, 2);
  geo.translate(0, 0.58 / 2, 0);
  return geo;
}

/* ── Ground geometry ─────────────────────────────────────────────── */
function GroundPlane() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, -ROWS * ROW_SPACING * 0.55]}>
      <planeGeometry args={[COLS * COL_SPACING + 10, ROWS * ROW_SPACING + 14]} />
      <meshStandardMaterial color="#0c1a0a" roughness={0.97} metalness={0} />
    </mesh>
  );
}

/* ── Instanced field ─────────────────────────────────────────────── */
function CropInstances() {
  const stalkRef    = useRef();
  const leafRef     = useRef();
  const tslMainRef  = useRef();
  const tslBrRef    = useRef(); // tassel branches — 7 per plant

  const D  = useMemo(() => new THREE.Object3D(), []);
  const LD = useMemo(() => new THREE.Object3D(), []);
  const TD = useMemo(() => new THREE.Object3D(), []);

  const stalkGeo  = useMemo(() => makeStalkGeometry(), []);
  const leafGeo   = useMemo(() => makeLeafGeometry(), []);
  const tasselGeo = useMemo(() => makeTasselSpikeGeo(), []);

  const instances = useMemo(() => {
    return Array.from({ length: COUNT }, (_, idx) => {
      const r = Math.floor(idx / COLS), c = idx % COLS;
      return {
        x:   (c - COLS / 2) * COL_SPACING + (Math.random() - 0.5) * 0.5,
        z:   -(r + NEAREST_ROW_OFFSET) * ROW_SPACING + (Math.random() - 0.5) * 0.3,
        sc:  0.74 + Math.random() * 0.34,
        ph:  Math.random() * Math.PI * 2,
        ry:  Math.random() * Math.PI * 2,
        lf:  Math.random() * Math.PI,   // leaf facing offset
      };
    });
  }, []);

  const N_TASSEL_BR = 7;

  useFrame(({ clock }) => {
    if (!stalkRef.current || !leafRef.current) return;
    const t = clock.getElapsedTime();

    for (let i = 0; i < instances.length; i++) {
      const { x, z, sc, ph, ry, lf } = instances[i];
      // Gentle wind sway — more pronounced at crown
      const sway = Math.sin(t * 0.52 + ph) * 0.065 + Math.sin(t * 1.1 + ph) * 0.02;

      // ── Stalk ────────────────────────────────────────────────────
      D.position.set(x, 0, z);
      D.rotation.set(sway * 0.06, ry, 0);
      D.scale.setScalar(sc);
      D.updateMatrix();
      stalkRef.current.setMatrixAt(i, D.matrix);

      // ── Leaves ───────────────────────────────────────────────────
      for (let l = 0; l < N_LEAVES; l++) {
        const side  = l % 2 === 0 ? 1 : -1;
        const ht    = STEM_H * LEAF_Y[l] * sc;
        const lSway = sway * (0.2 + LEAF_Y[l] * 0.8);

        LD.position.set(x, ht, z);
        LD.rotation.set(
          side * LEAF_ANG[l] + lSway * 0.18,
          lf + l * 1.31 + ry,         // alternate sides + slight spiral
          sway * 0.10,
        );
        LD.scale.setScalar(sc * LEAF_SCL[l]);
        LD.updateMatrix();
        leafRef.current.setMatrixAt(i * N_LEAVES + l, LD.matrix);
      }

      // ── Tassel ───────────────────────────────────────────────────
      const tasselBase = STEM_H * sc;
      const tSway      = sway * 0.65;

      // Main vertical spike
      TD.position.set(x, tasselBase, z);
      TD.rotation.set(tSway * 0.25, ry, tSway * 0.18);
      TD.scale.setScalar(sc);
      TD.updateMatrix();
      tslMainRef.current?.setMatrixAt(i, TD.matrix);

      // Side branches — fan outward in a circle
      for (let b = 0; b < N_TASSEL_BR; b++) {
        const angle = (b / N_TASSEL_BR) * Math.PI * 2 + ry + ph * 0.3;
        TD.position.set(x, tasselBase + 0.08 * sc, z);
        TD.rotation.set(0.66 + tSway * 0.3, angle, 0);
        TD.scale.setScalar(sc * (0.55 + (b % 3) * 0.08));
        TD.updateMatrix();
        tslBrRef.current?.setMatrixAt(i * N_TASSEL_BR + b, TD.matrix);
      }
    }

    stalkRef.current.instanceMatrix.needsUpdate = true;
    leafRef.current.instanceMatrix.needsUpdate  = true;
    if (tslMainRef.current) tslMainRef.current.instanceMatrix.needsUpdate = true;
    if (tslBrRef.current)   tslBrRef.current.instanceMatrix.needsUpdate   = true;
  });

  return (
    <>
      <GroundPlane />

      {/* Stalks */}
      <instancedMesh ref={stalkRef} args={[stalkGeo, undefined, COUNT]}>
        <meshStandardMaterial vertexColors roughness={0.68} metalness={0.05} />
      </instancedMesh>

      {/* Leaf blades — waxy corn surface with small emissive so they read in any lighting */}
      <instancedMesh ref={leafRef} args={[leafGeo, undefined, COUNT * N_LEAVES]}>
        <meshStandardMaterial
          vertexColors
          roughness={0.35}
          metalness={0.08}
          emissive="#1a5028"
          emissiveIntensity={0.18}
          side={THREE.DoubleSide}
        />
      </instancedMesh>

      {/* Tassel main spikes */}
      <instancedMesh ref={tslMainRef} args={[tasselGeo, undefined, COUNT]}>
        <meshStandardMaterial
          color="#c9aa30"
          emissive="#7a5500"
          emissiveIntensity={0.32}
          roughness={0.58}
        />
      </instancedMesh>

      {/* Tassel branches */}
      <instancedMesh ref={tslBrRef} args={[tasselGeo, undefined, COUNT * N_TASSEL_BR]}>
        <meshStandardMaterial
          color="#d4b83a"
          emissive="#7a5500"
          emissiveIntensity={0.25}
          roughness={0.55}
        />
      </instancedMesh>
    </>
  );
}

/* ── Scroll-driven scene ─────────────────────────────────────────── */
function SceneInner({ progressRef }) {
  const dirLightRef  = useRef();
  const fillLightRef = useRef();
  const ambientRef   = useRef();
  const { camera, scene } = useThree();

  const nightSun = useMemo(() => new THREE.Color(SCENE_COLOR.nightSun), []);
  const dawnSun  = useMemo(() => new THREE.Color(SCENE_COLOR.dawnSun),  []);
  const daySun   = useMemo(() => new THREE.Color(SCENE_COLOR.daySun),   []);
  const nightSky = useMemo(() => new THREE.Color(SCENE_COLOR.nightSky), []);
  const dawnSky  = useMemo(() => new THREE.Color(SCENE_COLOR.dawnSky),  []);
  const daySky   = useMemo(() => new THREE.Color(SCENE_COLOR.daySky),   []);
  const liveS    = useMemo(() => new THREE.Color(), []);
  const liveSky  = useMemo(() => new THREE.Color(), []);

  useMemo(() => {
    scene.background = liveSky;
    scene.fog = new THREE.FogExp2(SCENE_COLOR.nightSky, 0.034);
  }, [scene, liveSky]);

  useFrame(() => {
    const p = progressRef.current;
    let intensity, sunH;

    if (p < 0.45) {
      const t = p / 0.45;
      liveS.copy(nightSun).lerp(dawnSun, t);
      liveSky.copy(nightSky).lerp(dawnSky, t);
      intensity = THREE.MathUtils.lerp(0.18, 0.75, t);
      sunH      = THREE.MathUtils.lerp(-2, 3.5, t);
    } else {
      const t = (p - 0.45) / 0.55;
      liveS.copy(dawnSun).lerp(daySun, t);
      liveSky.copy(dawnSky).lerp(daySky, t);
      intensity = THREE.MathUtils.lerp(0.75, 1.55, t);
      sunH      = THREE.MathUtils.lerp(3.5, 9, t);
    }

    if (dirLightRef.current) {
      dirLightRef.current.color.copy(liveS);
      dirLightRef.current.intensity = intensity;
      dirLightRef.current.position.set(-6, sunH, 8);
    }
    if (fillLightRef.current) {
      // Soft fill from the other side to reduce harsh shadows on leaves
      fillLightRef.current.intensity = intensity * 0.18;
    }
    if (ambientRef.current) {
      // Minimum 0.28 so the field is always visible, even before the user scrolls
      ambientRef.current.intensity = THREE.MathUtils.lerp(0.28, 0.52, p);
    }
    if (scene.fog) scene.fog.color.copy(liveSky);

    camera.position.z = THREE.MathUtils.lerp(12, -4, p);
    camera.position.y = THREE.MathUtils.lerp(5.8, 2.8, p);
    camera.lookAt(0, 0.6, camera.position.z - 16);
  });

  return (
    <>
      <ambientLight ref={ambientRef} intensity={0.12} />
      <directionalLight ref={dirLightRef} position={[-6, -2, 8]} intensity={0.18} />
      <directionalLight ref={fillLightRef} position={[8, 4, -4]} intensity={0.04} color="#b0d8ff" />
      <CropInstances />
    </>
  );
}

/* ── Canvas wrapper ──────────────────────────────────────────────── */
const CropFieldScene = forwardRef(function CropFieldScene(_props, ref) {
  // Start at 0.45 — just past dawn, field is already softly lit and clearly visible
  const progressRef = useRef(0.45);

  useImperativeHandle(ref, () => ({
    setProgress(p) { progressRef.current = p; },
  }));

  return (
    <Canvas
      dpr={[1, 1.5]}
      gl={{ antialias: true, powerPreference: 'low-power' }}
      camera={{ fov: 40, position: [0, 5.8, 12] }}
    >
      <SceneInner progressRef={progressRef} />
    </Canvas>
  );
});

export default CropFieldScene;
