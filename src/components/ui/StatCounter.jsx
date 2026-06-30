import { useEffect, useRef } from 'react';
import { animate, useMotionValue, useReducedMotion } from 'motion/react';

/* Animated dashboard number (e.g. "247 plants", "68% confidence"). Mutates the DOM text node
   directly via a ref on every animation frame instead of calling setState — a counter ticking
   for half a second is exactly the kind of high-frequency update that's wasteful to push
   through a full React re-render, especially with several counters on one dashboard. */
export default function StatCounter({ value, duration = 1.1, decimals = 0, prefix = '', suffix = '', className = '' }) {
  const ref = useRef(null);
  const motionValue = useMotionValue(0);
  const prefersReduced = useReducedMotion();

  useEffect(() => {
    const format = (v) => `${prefix}${v.toFixed(decimals)}${suffix}`;

    if (ref.current) ref.current.textContent = format(prefersReduced ? value : 0);

    if (prefersReduced) {
      if (ref.current) ref.current.textContent = format(value);
      return;
    }

    const controls = animate(motionValue, value, {
      duration,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => {
        if (ref.current) ref.current.textContent = format(v);
      },
    });

    return () => controls.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, duration, decimals, prefix, suffix, prefersReduced]);

  return <span ref={ref} className={['at-stat-value', className].filter(Boolean).join(' ')} />;
}
