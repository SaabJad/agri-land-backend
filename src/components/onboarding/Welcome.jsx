import Logo from '../Logo.jsx';

/* Step 1 (s1) — welcome: name / farm name. Years-of-experience removed (collected but never
   consumed downstream). */
export default function Welcome({ active, name, setName, farmName, setFarmName, onContinue }) {
  if (!active) return null;
  return (
    <div id="s1" className="au">
      <div style={{ display: 'flex', justifyContent: 'center', margin: '0 auto 20px' }}>
        <Logo size="lg" />
      </div>
      <h1 className="stitle" style={{ textAlign: 'center' }}>Welcome to AgriLand</h1>
      <p className="ssub" style={{ textAlign: 'center' }}>Your AI-powered farming intelligence platform. Let's set up your farm profile for personalized insights.</p>
      <div className="sdots"><div className="sd on"></div><div className="sd"></div><div className="sd"></div><div className="sd"></div><div className="sd"></div></div>
      <div className="fg"><label className="flbl">Your Name</label><input className="fin" id="fn" type="text" placeholder="e.g., Ahmad Hassan" value={name} onChange={e => setName(e.target.value)} /></div>
      <div className="fg"><label className="flbl">Farm Name</label><input className="fin" id="fna" type="text" placeholder="e.g., Green Valley Farm" value={farmName} onChange={e => setFarmName(e.target.value)} /></div>
      <button className="btnp" onClick={onContinue}>Continue <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg></button>
    </div>
  );
}
