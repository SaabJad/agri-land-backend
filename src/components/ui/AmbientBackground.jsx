/* Subtle ambient motion behind page content — three slow-drifting blurred gradient blobs
   (green/cyan, tying back to the brand palette) plus a faint panning grid line texture for the
   "tech/data" feel. Pure CSS animation (transform/opacity only, GPU-composited) — no per-frame
   JS, so this costs effectively nothing at runtime no matter how long it's mounted. Renders
   once at the root of whichever screen/app shell uses it; never re-renders on its own. */
export default function AmbientBackground() {
  return (
    <div className="at-ambient-bg" aria-hidden="true">
      <div className="at-ambient-grid" />
      <div className="at-ambient-blob at-ambient-blob--1" />
      <div className="at-ambient-blob at-ambient-blob--2" />
      <div className="at-ambient-blob at-ambient-blob--3" />
    </div>
  );
}
