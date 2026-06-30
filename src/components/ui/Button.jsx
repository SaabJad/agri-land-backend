import { motion } from 'motion/react';

/* variant: 'primary' | 'secondary' | 'ghost'. Hover/press feedback is the same spring-y
   micro-interaction across every button in the app, defined once here rather than per-page. */
export default function Button({
  children,
  variant = 'primary',
  disabled = false,
  className = '',
  onClick,
  type = 'button',
  ...rest
}) {
  return (
    <motion.button
      type={type}
      className={['at-btn', `at-btn--${variant}`, className].filter(Boolean).join(' ')}
      disabled={disabled}
      onClick={onClick}
      whileHover={disabled ? undefined : { scale: 1.03, y: -1 }}
      whileTap={disabled ? undefined : { scale: 0.97, y: 0 }}
      transition={{ duration: 0.15, ease: [0.4, 0, 0.2, 1] }}
      {...rest}
    >
      {children}
    </motion.button>
  );
}
