import { useId } from 'react';

const SIZES = { sm: 32, md: 48, lg: 68 };

/* AgriLand brand mark: a solid gradient badge (squircle) with a sprout-rising-from-the-land mark
   knocked out in white — reads clearly at any size, from a 32px sidebar icon down to a favicon,
   the way most app-icon marks (a colored badge + a simple light silhouette) are designed to. The
   sprout shape reuses the same curve language as the app's existing #i-leaf icon for visual
   consistency between the logo and the icon set. */
export default function Logo({ size = 'md', withWordmark = false, className = '' }) {
  const px = SIZES[size] || SIZES.md;
  const gradId = useId();

  return (
    <span className={`logo-mark ${className}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 12 }}>
      <svg width={px} height={px} viewBox="0 0 40 40" aria-hidden="true" style={{ flexShrink: 0 }}>
        <defs>
          <linearGradient id={gradId} x1="3" y1="3" x2="37" y2="37" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--g-400)" />
            <stop offset="50%" stopColor="var(--teal-500)" />
            <stop offset="100%" stopColor="var(--gold-400)" />
          </linearGradient>
        </defs>
        <rect width="40" height="40" rx="11" fill={`url(#${gradId})`} />
        <path d="M20 30.5 L20 21.5" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" fill="none" />
        <path d="M20 25.5c0-6 3-10.5 8.7-12.7 1 4.7-.4 9.6-4.7 11.8-1.4.85-2.9 1.1-4 1Z" fill="#fff" />
        <path d="M20 25.5c0-6-3-10.5-8.7-12.7-1 4.7.4 9.6 4.7 11.8 1.4.85 2.9 1.1 4 1Z" fill="#fff" />
        <path d="M12 30.8c4.8-1.9 11.2-1.9 16 0" stroke="#fff" strokeWidth="1.5" strokeLinecap="round" fill="none" opacity="0.65" />
      </svg>
      {withWordmark && (
        <span style={{ fontFamily: 'var(--font-d)', fontWeight: 800, fontSize: px * 0.42, letterSpacing: '-.02em', color: 'var(--txt)' }}>
          Agri<span style={{ color: 'var(--teal-600)' }}>Land</span>
        </span>
      )}
    </span>
  );
}
