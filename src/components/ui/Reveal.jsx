import { motion, useReducedMotion } from 'motion/react';

/* Fade + slight rise entrance, triggered once when scrolled into view. `delay` (seconds) is how
   every list/grid in the app gets a staggered entrance — pass index * 0.06 or similar from the
   caller rather than this component owning stagger logic itself, so it stays a plain reusable
   primitive instead of a layout-aware abstraction. Reduced-motion users get an instant
   fade-only (no rise, no delay-driven cascade) rather than the motion being fully removed —
   content should still *appear*, just without the movement. */
export default function Reveal({ children, delay = 0, y = 16, className = '', as = 'div' }) {
  const prefersReduced = useReducedMotion();
  const Tag = motion[as] || motion.div;

  if (prefersReduced) {
    return <Tag className={className}>{children}</Tag>;
  }

  return (
    <Tag
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-40px' }}
      transition={{ duration: 0.5, delay, ease: [0.16, 1, 0.3, 1] }}
    >
      {children}
    </Tag>
  );
}
