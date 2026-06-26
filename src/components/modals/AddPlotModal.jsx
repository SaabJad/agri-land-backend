/* Add Plot modal (#apm) — ported verbatim from index.html. Today's vanilla version doesn't wire
   up its fields to any submit handler (the button just calls cmod('apm')), so this port keeps
   that exact behavior: a purely visual modal that closes itself on submit. */
export default function AddPlotModal({ open, onClose }) {
  return (
    <div
      className={`mover${open ? ' on' : ''}`}
      id="apm"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="mbox" role="dialog" aria-labelledby="apmTitle">
        <button className="mclose" onClick={onClose} aria-label="Close">
          <svg className="ic ic-sm"><use href="#i-x" /></svg>
        </button>
        <div className="mt2" id="apmTitle">Add New Plot</div>
        <div className="ms">Configure your new farm plot</div>
        <div className="fg">
          <label className="flbl">Plot Name</label>
          <input className="fin" type="text" placeholder="e.g., South Field B" />
        </div>
        <div className="fr">
          <div className="fg">
            <label className="flbl">Width (m)</label>
            <input className="fin" type="number" placeholder="200" />
          </div>
          <div className="fg">
            <label className="flbl">Height (m)</label>
            <input className="fin" type="number" placeholder="150" />
          </div>
        </div>
        <div className="fg">
          <label className="flbl">Primary Crop</label>
          <select className="fin">
            <option>Corn</option>
            <option>Wheat</option>
            <option>Tomato</option>
            <option>Olive</option>
          </select>
        </div>
        <div className="fr">
          <div className="fg">
            <label className="flbl">Latitude</label>
            <input className="fin" type="number" placeholder="33.888" />
          </div>
          <div className="fg">
            <label className="flbl">Longitude</label>
            <input className="fin" type="number" placeholder="35.495" />
          </div>
        </div>
        <button className="btnp" onClick={onClose}>Add Plot</button>
      </div>
    </div>
  );
}
