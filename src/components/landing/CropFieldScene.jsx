import { forwardRef, useImperativeHandle, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { SCENE_COLOR } from '../../lib/motionTokens.js';

const ROWS = 16;
const COLS = 24;
const ROW_SPACING = 2.1;
const COL_SPACING = 1.4;
const COUNT = ROWS * COLS;
// Pushes the nearest row away from the camera so the field reads as a backdrop the camera drifts
// over, not a wall of oversized shapes in the foreground fighting the text on top of it.
const NEAREST_ROW_OFFSET = 5;

const STEM_HEIGHT = 1.5;
const LEAVES_PER_STALK = 5;
// Fraction of stem height each leaf attaches at, and how much it droops outward (more horizontal
// near the base, more upright near the top) — modeled loosely on real maize, where lower leaves
// are broader/more splayed and upper leaves are more upright toward the crown.
const LEAF_HEIGHT_FRAC = [0.22, 0.38, 0.54, 0.7, 0.84];
const LEAF_DROOP = [1.15, 1.0, 0.85, 0.68, 0.52];
const LEAF_SIZE = [1.15, 1.05, 0.92, 0.8, 0.68];

/* A thick tapered cylinder, base pinned at local Y=0 (not centered) so each instance's transform
   places its root exactly at ground level, with a vertex-color gradient baked in: dark at the
   base, brightening toward the tip, so every stalk reads as lit-from-within without needing a
   second material or pass. Thick enough (top/bottom radius below) and tall enough relative to the
   field's scale that a single stalk is unmistakably a stem, not a hairline. */
function makeStalkGeometry() {
  const geo = new THREE.CylinderGeometry(0.05, 0.09, STEM_HEIGHT, 7, 5, false);
  geo.translate(0, STEM_HEIGHT / 2, 0);
  const darkBase = new THREE.Color(0x062b16);
  const lit = new THREE.Color(SCENE_COLOR.green600);
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const c = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i) / STEM_HEIGHT; // 0 at base, 1 at tip
    c.copy(darkBase).lerp(lit, THREE.MathUtils.clamp(y, 0, 1));
    colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

/* A true leaf silhouette, not a squashed cone — a cone's symmetric radial taper reads as another
   spike no matter how flat you squash it, which was exactly why the first version still looked
   like a field of thorns. This traces an actual blade outline (narrow at the stem, bellying out,
   tapering to a fine point) with THREE.Shape, flat in its local XY plane, base pinned at the
   origin so it attaches at the stem like the old geometry did. A shallow channel folded along the
   midrib (the z-nudge below) keeps it from vanishing to a hairline when viewed near edge-on,
   mimicking the slight 3D fold a real corn leaf has. */
function makeLeafGeometry() {
  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  shape.quadraticCurveTo(0.16, 0.32, 0.13, 0.62);
  shape.quadraticCurveTo(0.09, 0.92, 0, 1.15);
  shape.quadraticCurveTo(-0.09, 0.92, -0.13, 0.62);
  shape.quadraticCurveTo(-0.16, 0.32, 0, 0);
  const geo = new THREE.ShapeGeometry(shape, 8);

  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const fold = -0.05 * (1 - Math.min(1, Math.abs(x) / 0.16));
    pos.setZ(i, fold);
  }
  geo.computeVertexNormals();
  return geo;
}

/* The field is built from two instanced meshes sharing the same per-stalk position/sway data —
   stems (one draw call) and leaf blades (a second draw call, five leaves per stalk fanning out at
   alternating sides and increasing height, like real maize) — deliberately kept to exactly these
   two recurring shapes so the field reads as a coherent crop row rather than a cluttered prop
   scatter. Both meshes are driven from the same useFrame as the scene lighting, so there's no
   extra animation loop. */
function CropInstances() {
  const stalkRef = useRef();
  const leafRef = useRef();
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const leafDummy = useMemo(() => new THREE.Object3D(), []);
  const stalkGeometry = useMemo(() => makeStalkGeometry(), []);
  const leafGeometry = useMemo(() => makeLeafGeometry(), []);

  const instances = useMemo(() => {
    const arr = [];
    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        arr.push({
          x: (c - COLS / 2) * COL_SPACING + (Math.random() - 0.5) * 0.3,
          z: -(r + NEAREST_ROW_OFFSET) * ROW_SPACING,
          scale: 0.7 + Math.random() * 0.4,
          phase: Math.random() * Math.PI * 2,
          rotY: Math.random() * Math.PI * 2,
          leafFacing: Math.random() * Math.PI * 2,
        });
      }
    }
    return arr;
  }, []);

  useFrame(({ clock }) => {
    if (!stalkRef.current || !leafRef.current) return;
    const t = clock.getElapsedTime();
    for (let i = 0; i < instances.length; i++) {
      const inst = instances[i];
      const sway = Math.sin(t * 0.6 + inst.phase) * 0.09;
      const stalkRotY = inst.rotY + sway;

      dummy.position.set(inst.x, 0, inst.z);
      dummy.rotation.set(0, stalkRotY, 0);
      dummy.scale.setScalar(inst.scale);
      dummy.updateMatrix();
      stalkRef.current.setMatrixAt(i, dummy.matrix);

      for (let l = 0; l < LEAVES_PER_STALK; l++) {
        const side = l % 2 === 0 ? 1 : -1;
        const heightFrac = LEAF_HEIGHT_FRAC[l];
        leafDummy.position.set(inst.x, STEM_HEIGHT * heightFrac * inst.scale, inst.z);
        leafDummy.rotation.set(side * LEAF_DROOP[l], inst.leafFacing + l * 1.3 + stalkRotY, 0);
        leafDummy.scale.setScalar(inst.scale * LEAF_SIZE[l]);
        leafDummy.updateMatrix();
        leafRef.current.setMatrixAt(i * LEAVES_PER_STALK + l, leafDummy.matrix);
      }
    }
    stalkRef.current.instanceMatrix.needsUpdate = true;
    leafRef.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <>
      <instancedMesh ref={stalkRef} args={[stalkGeometry, undefined, COUNT]}>
        <meshStandardMaterial vertexColors emissive={SCENE_COLOR.green700} emissiveIntensity={0.28} roughness={0.6} />
      </instancedMesh>
      <instancedMesh ref={leafRef} args={[leafGeometry, undefined, COUNT * LEAVES_PER_STALK]}>
        <meshStandardMaterial
          color={SCENE_COLOR.green500}
          emissive={SCENE_COLOR.green600}
          emissiveIntensity={0.4}
          roughness={0.55}
          side={THREE.DoubleSide}
        />
      </instancedMesh>
    </>
  );
}

/* Everything that responds to scroll progress lives here, driven by direct ref/property
   mutation rather than React state — GSAP's ScrollTrigger calls progressRef.current = p up to
   60x/sec while scrubbing, and pushing that through setState would re-render the whole React
   tree every frame for no reason. Three.js objects are mutated in place instead. */
function SceneInner({ progressRef }) {
  const dirLightRef = useRef();
  const ambientRef = useRef();
  const { camera, scene } = useThree();

  const nightSun = useMemo(() => new THREE.Color(SCENE_COLOR.nightSun), []);
  const dawnSun = useMemo(() => new THREE.Color(SCENE_COLOR.dawnSun), []);
  const daySun = useMemo(() => new THREE.Color(SCENE_COLOR.daySun), []);
  const nightSky = useMemo(() => new THREE.Color(SCENE_COLOR.nightSky), []);
  const dawnSky = useMemo(() => new THREE.Color(SCENE_COLOR.dawnSky), []);
  const daySky = useMemo(() => new THREE.Color(SCENE_COLOR.daySky), []);
  const liveSunColor = useMemo(() => new THREE.Color(), []);
  const liveSkyColor = useMemo(() => new THREE.Color(), []);

  useMemo(() => {
    scene.background = liveSkyColor;
    scene.fog = new THREE.Fog(SCENE_COLOR.nightSky, 14, 42);
  }, [scene, liveSkyColor]);

  useFrame(() => {
    const p = progressRef.current;
    let intensity, sunHeight;

    if (p < 0.45) {
      const t = p / 0.45;
      liveSunColor.copy(nightSun).lerp(dawnSun, t);
      liveSkyColor.copy(nightSky).lerp(dawnSky, t);
      intensity = THREE.MathUtils.lerp(0.12, 0.65, t);
      sunHeight = THREE.MathUtils.lerp(-3, 2.5, t);
    } else {
      const t = (p - 0.45) / 0.55;
      liveSunColor.copy(dawnSun).lerp(daySun, t);
      liveSkyColor.copy(dawnSky).lerp(daySky, t);
      intensity = THREE.MathUtils.lerp(0.65, 1.35, t);
      sunHeight = THREE.MathUtils.lerp(2.5, 7, t);
    }

    if (dirLightRef.current) {
      dirLightRef.current.color.copy(liveSunColor);
      dirLightRef.current.intensity = intensity;
      dirLightRef.current.position.set(-4, sunHeight, 6);
    }
    if (ambientRef.current) {
      ambientRef.current.intensity = THREE.MathUtils.lerp(0.1, 0.4, p);
    }
    if (scene.fog) scene.fog.color.copy(liveSkyColor);

    camera.position.z = THREE.MathUtils.lerp(11, -6, p);
    camera.position.y = THREE.MathUtils.lerp(5.2, 2.4, p);
    camera.lookAt(0, 0.4, camera.position.z - 14);
  });

  return (
    <>
      <ambientLight ref={ambientRef} intensity={0.1} />
      <directionalLight ref={dirLightRef} position={[-4, -3, 6]} intensity={0.12} />
      <CropInstances />
    </>
  );
}

/* Exposes setProgress(p) imperatively so the parent's GSAP ScrollTrigger can drive the scene
   without going through React state. `dpr` capped at 1.5 and no shadow maps anywhere in this
   scene — the brief is "stylized," not photoreal, and a normal laptop should run this smoothly. */
const CropFieldScene = forwardRef(function CropFieldScene(_props, ref) {
  const progressRef = useRef(0);

  useImperativeHandle(ref, () => ({
    setProgress(p) { progressRef.current = p; },
  }));

  return (
    <Canvas
      dpr={[1, 1.5]}
      gl={{ antialias: true, powerPreference: 'low-power' }}
      camera={{ fov: 42, position: [0, 5.2, 11] }}
    >
      <SceneInner progressRef={progressRef} />
    </Canvas>
  );
});

export default CropFieldScene;
