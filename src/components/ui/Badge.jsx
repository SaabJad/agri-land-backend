/* tone: 'green' | 'cyan' | 'amber' | 'danger' */
export default function Badge({ children, tone = 'green', className = '' }) {
  return (
    <span className={['at-badge', `at-badge--${tone}`, className].filter(Boolean).join(' ')}>
      {children}
    </span>
  );
}
