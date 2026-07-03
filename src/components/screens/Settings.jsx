import { useState, useEffect } from 'react';
import { Users, Farms } from '../../api/api.js';
import { useSession } from '../../state/SessionContext.jsx';
import { useFarmData } from '../../state/FarmDataContext.jsx';
import LocationMap from '../onboarding/LocationMap.jsx';
import { COUNTRY_CODES, DEFAULT_COUNTRY_CODE } from '../../utils/countryCodes.js';

function SectionIcon({ icon, tone = 'ig' }) {
  return (
    <div className={`mico ${tone}`} style={{ width: 32, height: 32 }}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <use href={`#${icon}`} />
      </svg>
    </div>
  );
}

function CardHeader({ icon, tone, title, subtitle }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
      <SectionIcon icon={icon} tone={tone} />
      <div>
        <div className="ct">{title}</div>
        {subtitle && <div style={{ fontSize: 11.5, color: 'var(--txt3)', marginTop: 2 }}>{subtitle}</div>}
      </div>
    </div>
  );
}

/* Settings screen — real data only. User profile + active farm profile are fetched fresh from the
   backend (GET /users/{id}, GET /farms/{id}) and saved back via PUT. Notification preference is
   the one real, backend-persisted toggle (User.accessibility_settings.notificationsEnabled — that
   JSON bucket is otherwise unused, confirmed before repurposing it). */
export default function Settings({ active, fd, showApiStatus }) {
  const Session = useSession();
  const { setFd } = useFarmData();

  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState(null);
  const [farm, setFarm] = useState(null);

  const [fullName, setFullName] = useState('');
  const [countryCode, setCountryCode] = useState(DEFAULT_COUNTRY_CODE);
  const [phoneLocal, setPhoneLocal] = useState('');
  const [savingUser, setSavingUser] = useState(false);

  const [farmName, setFarmName] = useState('');
  const [farmCountry, setFarmCountry] = useState('');
  const [farmRegion, setFarmRegion] = useState('');
  const [farmDistrict, setFarmDistrict] = useState('');
  const [farmAddressLabel, setFarmAddressLabel] = useState('');
  const [farmLat, setFarmLat] = useState(null);
  const [farmLon, setFarmLon] = useState(null);
  const [savingFarm, setSavingFarm] = useState(false);

  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [savingAlerts, setSavingAlerts] = useState(false);

  const [settingsTab, setSettingsTab] = useState('profile'); // 'profile' | 'farm'

  // Load real user + active farm data once this screen becomes active.
  useEffect(() => {
    if (active !== 'sett' || !Session.userId) return;
    let cancelled = false;
    setLoading(true);

    (async () => {
      try {
        const u = await Users.get(Session.userId);
        if (cancelled) return;
        setUser(u);
        setFullName(u.full_name || '');
        setAlertsEnabled(u.accessibility_settings?.notificationsEnabled ?? true);
        if (u.phone_number) {
          const [code, ...rest] = u.phone_number.split(' ');
          setCountryCode(code || DEFAULT_COUNTRY_CODE);
          setPhoneLocal(rest.join(' '));
        } else {
          setCountryCode(DEFAULT_COUNTRY_CODE);
          setPhoneLocal('');
        }
      } catch (e) {
        showApiStatus?.('Failed to load your profile: ' + e.message, 'err');
      }

      if (Session.farmId) {
        try {
          const f = await Farms.get(Session.farmId);
          if (cancelled) return;
          setFarm(f);
          setFarmName(f.name || '');
          setFarmCountry(f.country || '');
          setFarmRegion(f.region || '');
          setFarmDistrict(f.district || '');
          setFarmAddressLabel([f.district, f.region, f.country].filter(Boolean).join(', '));
          setFarmLat(f.location_lat ?? null);
          setFarmLon(f.location_lng ?? null);
        } catch (e) {
          showApiStatus?.('Failed to load your farm: ' + e.message, 'err');
        }
      }

      if (!cancelled) setLoading(false);
    })();

    return () => { cancelled = true; };
  }, [active, Session.userId, Session.farmId]);

  async function handleSaveUser() {
    if (!fullName.trim()) { showApiStatus?.('Name cannot be empty.', 'err'); return; }
    setSavingUser(true);
    try {
      const phone = phoneLocal.trim() ? `${countryCode} ${phoneLocal.trim()}` : '';
      const updated = await Users.update(Session.userId, { full_name: fullName.trim(), phone_number: phone });
      setUser(updated);
      showApiStatus?.('Profile updated', 'ok');
      setFd(prev => prev ? { ...prev, name: updated.full_name } : prev);
    } catch (e) {
      showApiStatus?.(e.message || 'Failed to update profile.', 'err');
    } finally {
      setSavingUser(false);
    }
  }

  async function handleSaveFarm() {
    if (!Session.farmId) return;
    if (!farmName.trim()) { showApiStatus?.('Farm name cannot be empty.', 'err'); return; }
    setSavingFarm(true);
    try {
      const updated = await Farms.update(Session.farmId, {
        name: farmName.trim(),
        location: { country: farmCountry, region: farmRegion, district: farmDistrict, latitude: farmLat, longitude: farmLon },
      });
      setFarm(updated);
      showApiStatus?.('Farm profile updated', 'ok');
      setFd(prev => prev ? {
        ...prev,
        farm: updated.name,
        locationLabel: [updated.district, updated.country].filter(Boolean).join(', ') || prev.locationLabel,
      } : prev);
    } catch (e) {
      showApiStatus?.(e.message || 'Failed to update farm.', 'err');
    } finally {
      setSavingFarm(false);
    }
  }

  async function handleToggleAlerts() {
    const next = !alertsEnabled;
    setAlertsEnabled(next);
    setSavingAlerts(true);
    try {
      const updated = await Users.update(Session.userId, {
        accessibility_settings: { ...(user?.accessibility_settings || {}), notificationsEnabled: next },
      });
      setUser(updated);
      showApiStatus?.(next ? 'Alerts & notifications enabled' : 'Alerts & notifications disabled', 'ok');
    } catch (e) {
      setAlertsEnabled(!next);
      showApiStatus?.(e.message || 'Failed to update notification setting.', 'err');
    } finally {
      setSavingAlerts(false);
    }
  }

  const initials = (fullName || fd?.name || 'A').trim().slice(0, 2).toUpperCase();
  const memberSince = user?.created_at ? new Date(user.created_at).toLocaleDateString(undefined, { month: 'long', year: 'numeric' }) : null;

  return (
    <div id="scr-sett" className={`scr${active === 'sett' ? ' on' : ''}`}>
      <div className="pg" style={{ paddingTop: 64 }}>
        <div className="dg">Account</div>
        <div className="dt" style={{ marginBottom: 24 }}>Settings</div>

        {/* Profile header — full width, real name/email/farm, not a static banner */}
        <div className="cc" style={{ marginBottom: 16, display: 'flex', alignItems: 'center', gap: 16 }}>
          <div className="av" style={{ width: 56, height: 56, fontSize: 20, flexShrink: 0 }}>{initials}</div>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ fontFamily: 'var(--font-d)', fontSize: 17, fontWeight: 800, color: 'var(--txt)' }}>
              {loading ? 'Loading…' : (user?.full_name || 'Unnamed Farmer')}
            </div>
            <div style={{ fontSize: 12.5, color: 'var(--txt3)', marginTop: 2 }}>{user?.email || '—'}</div>
            {(farm?.name || memberSince) && (
              <div style={{ fontSize: 11.5, color: 'var(--txt3)', marginTop: 4, display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                {farm?.name && <span>🌾 {farm.name}</span>}
                {memberSince && <span>Member since {memberSince}</span>}
              </div>
            )}
          </div>
        </div>

        {/* Tab switcher — same pattern as the Plots/3D Preview tabs. Each tab shows its section
            as a full-width page instead of splitting both into a side-by-side grid. */}
        <div className="tab-switcher" style={{ marginBottom: 20 }}>
          <button className={`tab-pill${settingsTab === 'profile' ? ' on' : ''}`} onClick={() => setSettingsTab('profile')}>
            <svg className="ic ic-sm"><use href="#i-home" /></svg> Your Profile Settings
          </button>
          <button className={`tab-pill${settingsTab === 'farm' ? ' on' : ''}`} onClick={() => setSettingsTab('farm')}>
            <svg className="ic ic-sm"><use href="#i-pin" /></svg> Farm Settings
          </button>
        </div>

        {settingsTab === 'profile' ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* User Profile — editable, real data */}
            <div className="cc">
              <CardHeader icon="i-home" tone="ig" title="Your Profile" subtitle="Name and contact info, saved to your account" />
              <div className="fg">
                <label className="flbl">Full Name</label>
                <input className="fin" type="text" value={fullName} onChange={e => setFullName(e.target.value)} disabled={loading} />
              </div>
              <div className="fg">
                <label className="flbl">Email</label>
                <input className="fin" type="email" value={user?.email || ''} disabled style={{ opacity: .65, cursor: 'not-allowed' }} />
                <div className="fg-sub">Email can't be changed here — contact support if you need it updated.</div>
              </div>
              <div className="fg">
                <label className="flbl">Phone</label>
                <div style={{ display: 'flex', gap: 8 }}>
                  <select
                    className="fin"
                    value={countryCode}
                    onChange={e => setCountryCode(e.target.value)}
                    style={{ flex: '0 0 110px', paddingLeft: 10, paddingRight: 28 }}
                    disabled={loading}
                    aria-label="Country code"
                  >
                    {COUNTRY_CODES.map(c => <option key={c.iso} value={c.code}>{c.code} {c.iso}</option>)}
                  </select>
                  <input className="fin" type="tel" value={phoneLocal} onChange={e => setPhoneLocal(e.target.value)} placeholder="70 123 456" style={{ flex: 1 }} disabled={loading} />
                </div>
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                <button className="btnp" style={{ width: 'auto', padding: '11px 20px' }} onClick={handleSaveUser} disabled={loading || savingUser}>
                  {savingUser ? 'Saving…' : 'Save Profile'}
                </button>
              </div>
            </div>

            {/* Notifications — one real, backend-persisted preference */}
            <div className="cc">
              <CardHeader icon="i-bell" tone="ia" title="Notifications" subtitle="Irrigation alerts, pest risk warnings, and weather updates" />
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Enable alerts &amp; notifications</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Turn off to stop all farm alerts, sent to your account</div>
                </div>
                <label className="toggle">
                  <input type="checkbox" checked={alertsEnabled} onChange={handleToggleAlerts} disabled={loading || savingAlerts} />
                  <span className="toggle-slider"></span>
                </label>
              </div>
            </div>
          </div>
        ) : (
          <div>
            {/* Farm Profile — editable, real data for the currently active farm */}
            <div className="cc">
              <CardHeader icon="i-pin" tone="ig" title="Farm Profile" subtitle={farm ? `Editing "${farm.name}"` : 'No active farm'} />
              {!Session.farmId ? (
                <div className="fg-sub">You don't have an active farm yet — set one up from My Plots.</div>
              ) : (
                <>
                  <div className="fg">
                    <label className="flbl">Farm Name</label>
                    <input className="fin" type="text" value={farmName} onChange={e => setFarmName(e.target.value)} disabled={loading} />
                  </div>

                  <LocationMap
                    label="Farm Location"
                    lat={farmLat} lon={farmLon}
                    onPick={({ lat, lng }) => { setFarmLat(lat); setFarmLon(lng); }}
                    onAddressResolved={addr => { setFarmCountry(addr.country); setFarmRegion(addr.region); setFarmDistrict(addr.district); setFarmAddressLabel(addr.displayName); }}
                    initialQuery={farmAddressLabel}
                  />

                  {farm && (
                    <div className="pstats" style={{ marginBottom: 18 }}>
                      <div className="ps"><div className="psv">{farm.plots?.length ?? 0}</div><div className="psl">Plots</div></div>
                      <div className="ps"><div className="psv" style={{ fontSize: 12 }}>{farm.farmId || '—'}</div><div className="psl">Farm ID</div></div>
                      <div className="ps"><div className="psv" style={{ fontSize: 12 }}>{farm.created_at ? new Date(farm.created_at).toLocaleDateString() : '—'}</div><div className="psl">Created</div></div>
                    </div>
                  )}

                  <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                    <button className="btnp" style={{ width: 'auto', padding: '11px 20px' }} onClick={handleSaveFarm} disabled={loading || savingFarm}>
                      {savingFarm ? 'Saving…' : 'Save Farm Profile'}
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
