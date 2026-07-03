import { forwardRef, useImperativeHandle, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { SCENE_COLOR } from '../../lib/motionTokens.js';

const ROWS = 14;
const COLS = 22;
const ROW_SPACING = 2.3;
const COL_SPACING = 1.5;
const COUNT = ROWS * COLS;
const NEAREST_ROW_OFFSET = 5;

const STEM_HEIGHT = 2.4;            // Taller — real maize is 2-3 m
const LEAVES_PER_STALK = 7;         // More leaves for a fuller look

// Height fraction and droop angle per leaf — lower leaves splay outward,
// upper leaves arch more tightly (matches real maize leaf attachment)
const LEAF_HEIGHT_FRAC = [0.18, 0.30, 0.43, 0.55, 0.67, 0.78, 0.88];
const LEAF_DROOP      = [1.32, 1.18, 1.02, 0.86, 0.72, 0.58, 0.45];
const LEAF_SIZE       = [1.30, 1.18, 1.05, 0.94, 0.82, 0.68, 0.54];

// Segmented stalk with vertex-colour gradient: near-black at the soil, brightening
// to the characteristic mid-green of a healthy corn stalk mid-way up.
function makeStalkGeometry() {
  const geo = new THREE.CylinderGeometry(0.04, 0.10, STEM_HEIGHT, 7, 8, false);
  geo.translate(0, STEM_HEIGHT / 2, 0);
  const darkBase = new THREE.Color(0x091f0d);
  const midGreen  = new THREE.Color(0x2a7a3b);
  const pos    = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const c = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const y = THREE.MathUtils.clamp(pos.getY(i) / STEM_HEIGHT, 0, 1);
    c.copy(darkBase).lerp(midGreen, Math.pow(y, 0.7));
    colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

// Long, narrow blade with a realistic midrib channel.  The outline is wider
// toward the lower third (real maize leaf maxes width ~30 % of the way along)
// then tapers to a fine point.  The z-nudge folds the blade slightly along its
// centreline so it never vanishes edge-on.
function makeLeafGeometry() {
  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  // Left edge — belly out then taper (Three.js cubic bezier: cp1x, cp1y, cp2x, cp2y, x, y)
  shape.bezierCurveTo( 0.18, 0.18,  0.20, 0.55,  0.12, 1.10);
  shape.bezierCurveTo( 0.06, 1.45,  0.01, 1.62,  0.0,  1.72);
  // Right edge (mirror)
  shape.bezierCurveTo(-0.01, 1.62, -0.06, 1.45, -0.12, 1.10);
  shape.bezierCurveTo(-0.20, 0.55, -0.18, 0.18,  0.0,  0.0);

  const geo = new THREE.ShapeGeometry(shape, 10);

  // Mid-rib fold: push the centre inward (convex top surface)
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const dark  = new THREE.Color(0x1a5c2a);
  const light = new THREE.Color(0x3da854);
  const c = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = THREE.MathUtils.clamp(pos.getY(i) / 1.72, 0, 1); // normalise 0→tip
    // Midrib fold — deepest near the base, flattening toward the tip
    const fold = -0.06 * (1 - Math.min(1, Math.abs(x) / 0.20)) * (1 - y * 0.5);
    pos.setZ(i, fold);
    // Vertex colour: darker at base/edge, brighter at mid-blade
    const edgeness = Math.abs(x) / 0.20;
    c.copy(dark).lerp(light, 0.5 - edgeness * 0.3 + y * 0.55);
    colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
  }
  geo.computeVertexNormals();
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

// Tassel — the branched structure at the very top of a maize plant.
// Built as a small fan of thin cylinders (main spike + 4 side branches).
function makeTasselGeometry() {
  const geo = new THREE.CylinderGeometry(0.012, 0.022, 0.52, 5, 2, false);
  geo.translate(0, 0.52 / 2, 0); // pin base at origin
  return geo;
}

function CropInstances() {
  const stalkRef  = useRef();
  const leafRef   = useRef();
  const tslMain   = useRef(); // tassel main spike (one per plant)
  const tslBranch = useRef(); // tassel branches (4 per plant)

  const dummy    = useMemo(() => new THREE.Object3D(), []);
  const leafDummy = useMemo(() => new THREE.Object3D(), []);
  const tslDummy  = useMemo(() => new THREE.Object3D(), []);

  const stalkGeo  = useMemo(() => makeStalkGeometry(), []);
  const leafGeo   = useMemo(() => makeLeafGeometry(),  []);
  const tasselGeo = useMemo(() => makeTasselGeometry(), []);

  // Per-plant random data — size, wind phase, rotation, etc.
  const instances = useMemo(() => {
    const arr = [];
    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        arr.push({
          x:     (c - COLS / 2) * COL_SPACING + (Math.random() - 0.5) * 0.4,
          z:     -(r + NEAREST_ROW_OFFSET) * ROW_SPACING,
          scale: 0.72 + Math.random() * 0.38,
          phase: Math.random() * Math.PI * 2,
          rotY:  Math.random() * Math.PI * 2,
          leafFacing: Math.random() * Math.PI * 2,
        });
      }
    }
    return arr;
  }, []);

  const TASSEL_BRANCHES = 5; // main + 4 angled branches

  useFrame(({ clock }) => {
    if (!stalkRef.current || !leafRef.current) return;
    const t = clock.getElapsedTime();

    for (let i = 0; i < instances.length; i++) {
      const inst = instances[i];
      const sway = Math.sin(t * 0.55 + inst.phase) * 0.07;

      // ── Stalk ──────────────────────────────────────────────────────────
      dummy.position.set(inst.x, 0, inst.z);
      dummy.rotation.set(sway * 0.08, inst.rotY, 0);
      dummy.scale.setScalar(inst.scale);
      dummy.updateMatrix();
      stalkRef.current.setMatrixAt(i, dummy.matrix);

      // ── Leaves ─────────────────────────────────────────────────────────
      for (let l = 0; l < LEAVES_PER_STALK; l++) {
        const side = l % 2 === 0 ? 1 : -1;
        const ht = STEM_HEIGHT * LEAF_HEIGHT_FRAC[l] * inst.scale;
        leafDummy.position.set(inst.x, ht, inst.z);
        // Leaves tilt with the wind slightly, more so near the top
        const leafSway = sway * (0.3 + LEAF_HEIGHT_FRAC[l] * 0.7);
        leafDummy.rotation.set(
          side * LEAF_DROOP[l] + leafSway * 0.15,
          inst.leafFacing + l * 1.26 + inst.rotY,
          sway * 0.12,
        );
        leafDummy.scale.setScalar(inst.scale * LEAF_SIZE[l]);
        leafDummy.updateMatrix();
        leafRef.current.setMatrixAt(i * LEAVES_PER_STALK + l, leafDummy.matrix);
      }

      // ── Tassel (main spike + 4 outward branches) ────────────────────
      const tasselBase = STEM_HEIGHT * inst.scale;
      const tasselSway = sway * 0.55;

      // Main spike (straight up)
      tslDummy.position.set(inst.x, tasselBase, inst.z);
      tslDummy.rotation.set(tasselSway * 0.2, inst.rotY, tasselSway * 0.15);
      tslDummy.scale.setScalar(inst.scale);
      tslDummy.updateMatrix();
      tslMain.current?.setMatrixAt(i, tslDummy.matrix);

      // Four angled branches radiating from the tassel base
      for (let b = 0; b < 4; b++) {
        const angle = (b / 4) * Math.PI * 2 + inst.rotY;
        const tilt  = 0.62;       // how far each branch droops outward
        tslDummy.position.set(inst.x, tasselBase + 0.10 * inst.scale, inst.z);
        tslDummy.rotation.set(tilt + tasselSway * 0.3, angle, 0);
        tslDummy.scale.setScalar(inst.scale * 0.72);
        tslDummy.updateMatrix();
        tslBranch.current?.setMatrixAt(i * 4 + b, tslDummy.matrix);
      }
    }

    stalkRef.current.instanceMatrix.needsUpdate = true;
    leafRef.current.instanceMatrix.needsUpdate  = true;
    if (tslMain.current)   tslMain.current.instanceMatrix.needsUpdate   = true;
    if (tslBranch.current) tslBranch.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <>
      {/* Soil ground plane — dark earth, extends far back */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.04, -ROWS * ROW_SPACING / 2]}>
        <planeGeometry args={[COLS * COL_SPACING + 8, ROWS * ROW_SPACING + 12]} />
        <meshStandardMaterial color="#0d1a0a" roughness={0.95} metalness={0} />
      </mesh>

      {/* Stalks — vertex-coloured gradient */}
      <instancedMesh ref={stalkRef} args={[stalkGeo, undefined, COUNT]}>
        <meshStandardMaterial vertexColors roughness={0.70} metalness={0.03} />
      </instancedMesh>

      {/* Leaves — vertex-coloured, visible both sides */}
      <instancedMesh ref={leafRef} args={[leafGeo, undefined, COUNT * LEAVES_PER_STALK]}>
        <meshStandardMaterial
          vertexColors
          roughness={0.45}
          metalness={0.06}
          side={THREE.DoubleSide}
        />
      </instancedMesh>

      {/* Tassel main spikes — golden-yellow */}
      <instancedMesh ref={tslMain} args={[tasselGeo, undefined, COUNT]}>
        <meshStandardMaterial color="#c8a832" roughness={0.62} emissive="#7a5800" emissiveIntensity={0.28} />
      </instancedMesh>

      {/* Tassel branches — same golden tone, slightly lighter */}
      <instancedMesh ref={tslBranch} args={[tasselGeo, undefined, COUNT * 4]}>
        <meshStandardMaterial color="#d4b03a" roughness={0.60} emissive="#7a5800" emissiveIntensity={0.22} />
      </instancedMesh>
    </>
  );
}

function SceneInner({ progressRef }) {
  const dirLightRef = useRef();
  const ambientRef  = useRef();
  const { camera, scene } = useThree();

  const nightSun = useMemo(() => new THREE.Color(SCENE_COLOR.nightSun), []);
  const dawnSun  = useMemo(() => new THREE.Color(SCENE_COLOR.dawnSun),  []);
  const daySun   = useMemo(() => new THREE.Color(SCENE_COLOR.daySun),   []);
  const nightSky = useMemo(() => new THREE.Color(SCENE_COLOR.nightSky), []);
  const dawnSky  = useMemo(() => new THREE.Color(SCENE_COLOR.dawnSky),  []);
  const daySky   = useMemo(() => new THREE.Color(SCENE_COLOR.daySky),   []);
  const liveSunColor = useMemo(() => new THREE.Color(), []);
  const liveSkyColor = useMemo(() => new THREE.Color(), []);

  useMemo(() => {
    scene.background = liveSkyColor;
    scene.fog = new THREE.FogExp2(SCENE_COLOR.nightSky, 0.038);
  }, [scene, liveSkyColor]);

  useFrame(() => {
    const p = progressRef.current;
    let intensity, sunHeight;

    if (p < 0.45) {
      const t = p / 0.45;
      liveSunColor.copy(nightSun).lerp(dawnSun, t);
      liveSkyColor.copy(nightSky).lerp(dawnSky, t);
      intensity  = THREE.MathUtils.lerp(0.12, 0.70, t);
      sunHeight  = THREE.MathUtils.lerp(-3, 3, t);
    } else {
      const t = (p - 0.45) / 0.55;
      liveSunColor.copy(dawnSun).lerp(daySun, t);
      liveSkyColor.copy(dawnSky).lerp(daySky, t);
      intensity  = THREE.MathUtils.lerp(0.70, 1.45, t);
      sunHeight  = THREE.MathUtils.lerp(3, 8, t);
    }

    if (dirLightRef.current) {
      dirLightRef.current.color.copy(liveSunColor);
      dirLightRef.current.intensity = intensity;
      dirLightRef.current.position.set(-5, sunHeight, 7);
    }
    if (ambientRef.current) {
      ambientRef.current.intensity = THREE.MathUtils.lerp(0.08, 0.42, p);
    }
    if (scene.fog) scene.fog.color.copy(liveSkyColor);

    camera.position.z = THREE.MathUtils.lerp(12, -5, p);
    camera.position.y = THREE.MathUtils.lerp(5.5, 2.6, p);
    camera.lookAt(0, 0.5, camera.position.z - 15);
  });

  return (
    <>
      <ambientLight ref={ambientRef} intensity={0.08} />
      <directionalLight ref={dirLightRef} position={[-5, -3, 7]} intensity={0.12} castShadow={false} />
      <CropInstances />
    </>
  );
}

const CropFieldScene = forwardRef(function CropFieldScene(_props, ref) {
  // Start at 0.22 so the first view is pre-dawn (softly lit) rather than pure night
  const progressRef = useRef(0.22);

  useImperativeHandle(ref, () => ({
    setProgress(p) { progressRef.current = p; },
  }));

  return (
    <Canvas
      dpr={[1, 1.5]}
      gl={{ antialias: true, powerPreference: 'low-power' }}
      camera={{ fov: 42, position: [0, 5.5, 12] }}
    >
      <SceneInner progressRef={progressRef} />
    </Canvas>
  );
});

export default CropFieldScene;
