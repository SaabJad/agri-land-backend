import { useState } from 'react';

const BUCKETS = [
  { max: 33, value: 'Pale', label: 'Pale' },
  { max: 66, value: 'Moderate', label: 'Moderate' },
  { max: 100, value: 'Vibrant', label: 'Vibrant' },
];

function bucketFor(pos) {
  return BUCKETS.find(b => pos <= b.max) || BUCKETS[BUCKETS.length - 1];
}

function posFor(value) {
  if (value === 'Pale') return 15;
  if (value === 'Vibrant') return 85;
  return 50;
}

/* Continuous color slider for leaf greenness instead of three plain buttons — the track itself
   visually ramps from pale yellow-green to vibrant maize-green so the farmer can match what they
   see in the field. Still buckets down to the same 3 categories the backend's
   GREENNESS_MULTIPLIERS table expects (Pale/Moderate/Vibrant) — no backend change needed. */
export default function GreennessSlider({ value, onChange }) {
  const [pos, setPos] = useState(() => posFor(value));
  const bucket = bucketFor(pos);

  function handleChange(e) {
    const newPos = Number(e.target.value);
    setPos(newPos);
    const newBucket = bucketFor(newPos).value;
    if (newBucket !== value) onChange(newBucket);
  }

  return (
    <div>
      <input
        type="range"
        min="0"
        max="100"
        value={pos}
        onChange={handleChange}
        style={{
          width: '100%',
          height: 14,
          borderRadius: 8,
          background: 'linear-gradient(to right, #e4e8a0, #9ed086, #4baf5a, #1b5426)',
          outline: 'none',
          WebkitAppearance: 'none',
          appearance: 'none',
          cursor: 'pointer',
        }}
        className="greenness-range"
      />
      <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 6 }}>
        {BUCKETS.map(b => (
          <span key={b.value} style={{ fontSize: 11, fontWeight: bucket.value === b.value ? 700 : 500, color: bucket.value === b.value ? 'var(--g-700)' : 'var(--txt3)' }}>
            {b.label}
          </span>
        ))}
      </div>
    </div>
  );
}
