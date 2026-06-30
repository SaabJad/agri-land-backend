/* Thin styled wrapper, not a controlled-input abstraction — every prop just passes through to a
   real <input>, so existing onChange/value/etc patterns elsewhere in the app keep working
   unchanged when a page migrates onto this. */
export default function Input({ label, className = '', id, ...rest }) {
  return (
    <div className="at-field">
      {label && (
        <label className="at-body at-body--sm" htmlFor={id} style={{ display: 'block', marginBottom: 6 }}>
          {label}
        </label>
      )}
      <input id={id} className={['at-input', className].filter(Boolean).join(' ')} {...rest} />
    </div>
  );
}
