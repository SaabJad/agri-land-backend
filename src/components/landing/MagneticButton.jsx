import { useEffect, useRef } from 'react';
import gsap from 'gsap';
import { prefersReducedMotion } from '../../lib/motionTokens.js';

/* Pulls toward the cursor within `radius` px of its center, snaps back on leave. Reduced-motion
   users get a perfectly normal static button — magnetism is pure flourish, never load-bearing
   for actually clicking it. */
export default function MagneticButton({ children, onClick, className = '', radius = 80, strength = 0.4 }) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || prefersReducedMotion()) return;

    const moveX = gsap.quickTo(el, 'x', { duration: 0.4, ease: 'power3.out' });
    const moveY = gsap.quickTo(el, 'y', { duration: 0.4, ease: 'power3.out' });

    function onMove(e) {
      const rect = el.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const dx = e.clientX - cx;
      const dy = e.clientY - cy;
      const dist = Math.hypot(dx, dy);
      if (dist < radius) {
        moveX(dx * strength);
        moveY(dy * strength);
      } else {
        moveX(0);
        moveY(0);
      }
    }
    function onLeave() {
      moveX(0);
      moveY(0);
    }

    window.addEventListener('mousemove', onMove);
    el.addEventListener('mouseleave', onLeave);
    return () => {
      window.removeEventListener('mousemove', onMove);
      el.removeEventListener('mouseleave', onLeave);
    };
  }, [radius, strength]);

  return (
    <button
      ref={ref}
      type="button"
      className={['magnetic-btn', className].filter(Boolean).join(' ')}
      onClick={onClick}
      data-cursor="hover"
    >
      {children}
    </button>
  );
}
