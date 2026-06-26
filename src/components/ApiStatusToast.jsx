/* Tiny fixed-position toast — ported from onboarding.js's showApiStatus(), which lazily created
   a #apiStatusToast div and re-styled it on each call. Kept as one small, always-mounted
   component driven by App-level state instead of imperative DOM creation. */
export default function ApiStatusToast({ status }) {
  if (!status) return null;
  const bg = status.type === 'ok' ? 'var(--g-700)' : status.type === 'err' ? 'var(--red-700)' : 'var(--gold-700)';
  return (
    <div
      id="apiStatusToast"
      style={{
        position: 'fixed', bottom: 24, right: 24, zIndex: 2000,
        fontSize: 13, fontWeight: 600, padding: '12px 18px', borderRadius: 12,
        boxShadow: '0 4px 20px rgba(0,0,0,.15)', display: 'flex', alignItems: 'center', gap: 8,
        animation: 'fadeSlideUp .3s ease', background: bg, color: '#fff',
      }}
    >
      {status.msg}
    </div>
  );
}
