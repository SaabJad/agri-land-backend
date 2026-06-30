import { motion } from 'motion/react';

/* The core glassmorphism surface every panel/card in the new design system sits on top of.
   `interactive` adds a hover lift + brighter glass; `glow` adds a tinted ambient glow border for
   cards that need to stand out (e.g. a primary metric, a selected option). Composition over
   configuration: entrance animation is a separate concern (wrap in <Reveal> when needed) so a
   card that's already inside an animated list/modal doesn't double up on motion. */
export default function GlassCard({
  children,
  interactive = false,
  glow = null, // 'green' | 'cyan' | null
  className = '',
  onClick,
  ...rest
}) {
  const classes = [
    'at-card',
    interactive && 'at-card--interactive',
    glow === 'green' && 'at-card--glow-green',
    glow === 'cyan' && 'at-card--glow-cyan',
    className,
  ].filter(Boolean).join(' ');

  return (
    <motion.div
      className={classes}
      onClick={onClick}
      whileHover={interactive ? { y: -4 } : undefined}
      whileTap={interactive ? { y: -1 } : undefined}
      transition={{ duration: 0.18, ease: [0.4, 0, 0.2, 1] }}
      {...rest}
    >
      {children}
    </motion.div>
  );
}
