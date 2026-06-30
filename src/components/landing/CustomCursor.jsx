import { useEffect, useRef } from 'react';
import gsap from 'gsap';
import { prefersReducedMotion } from '../../lib/motionTokens.js';

/* A small glowing dot that trails the real cursor with a soft spring lag, growing when hovering
   anything interactive (data-cursor="hover" on the element). Desktop-only — on touch devices
   there's no persistent cursor to replace, so this renders nothing rather than leaving a
   pointless fixed dot stuck wherever the page was last tapped. Skips entirely under
   prefers-reduced-motion too, same reasoning as everywhere else in this app: the cursor itself
   isn't essential content, only a flourish. */
export default function CustomCursor() {
  const dotRef = useRef(null);
  const hasFinePointer = typeof window !== 'undefined' && window.matchMedia('(pointer: fine)').matches;

  useEffect(() => {
    if (!hasFinePointer || prefersReducedMotion() || !dotRef.current) return;

    const el = dotRef.current;
    const moveX = gsap.quickTo(el, 'x', { duration: 0.5, ease: 'power3.out' });
    const moveY = gsap.quickTo(el, 'y', { duration: 0.5, ease: 'power3.out' });

    function onMove(e) {
      moveX(e.clientX);
      moveY(e.clientY);
    }

    function onOver(e) {
      if (e.target.closest('[data-cursor="hover"]')) {
        gsap.to(el, { scale: 2.6, duration: 0.25, ease: 'power2.out' });
      }
    }
    function onOut(e) {
      if (e.target.closest('[data-cursor="hover"]')) {
        gsap.to(el, { scale: 1, duration: 0.25, ease: 'power2.out' });
      }
    }

    window.addEventListener('mousemove', onMove);
    document.addEventListener('mouseover', onOver);
    document.addEventListener('mouseout', onOut);
    return () => {
      window.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseover', onOver);
      document.removeEventListener('mouseout', onOut);
    };
  }, [hasFinePointer]);

  if (!hasFinePointer || prefersReducedMotion()) return null;

  return <div ref={dotRef} className="landing-cursor" aria-hidden="true" />;
}
