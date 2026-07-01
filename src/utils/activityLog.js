/* Persistent activity log — records real farmer actions (plots added, irrigation logged,
   diagnoses run, treatments applied) in localStorage keyed by farmId so the Dashboard
   can show a genuine "what happened recently" history instead of fake AI suggestions. */

const KEY = farmId => `agriland_activity_${farmId}`;
const MAX_ENTRIES = 50;

export function logActivity(farmId, { type, title, detail, plotName, meta }) {
  if (!farmId) return;
  const entries = getActivities(farmId);
  const entry = {
    id: `${type}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    type,     // 'plot_added' | 'irrigation_logged' | 'diagnosis_run' | 'treatment_noted' | 'simulation_run' | 'farm_created'
    title,
    detail,
    plotName: plotName || null,
    meta: meta || null,
    timestamp: new Date().toISOString(),
  };
  const next = [entry, ...entries].slice(0, MAX_ENTRIES);
  try { localStorage.setItem(KEY(farmId), JSON.stringify(next)); } catch (_) {}
}

export function getActivities(farmId) {
  if (!farmId) return [];
  try {
    const raw = localStorage.getItem(KEY(farmId));
    return raw ? JSON.parse(raw) : [];
  } catch (_) { return []; }
}

// Seed initial events from an fd object so first load is never empty —
// creates one entry per plot using the P-timestamp embedded in each plot's id.
export function seedFromFd(fd) {
  if (!fd?.farmId) return;
  const existing = getActivities(fd.farmId);
  const seenIds = new Set(existing.map(e => e.id));

  const toAdd = [];

  // Farm created event
  const farmSeedId = `farm_created-${fd.farmId}`;
  if (!seenIds.has(farmSeedId)) {
    toAdd.push({
      id: farmSeedId, type: 'farm_created',
      title: 'Farm created',
      detail: `"${fd.farm || 'Your farm'}" was set up.`,
      plotName: null, meta: null,
      timestamp: new Date().toISOString(),
    });
  }

  // One entry per plot (using timestamp embedded in the P-<ms> id)
  for (const plot of fd.plots || []) {
    const seedId = `plot_added-${plot.id}`;
    if (seenIds.has(seedId)) continue;
    // Extract epoch ms from 'P-1782759064501' → 1782759064501
    const ms = parseInt((plot.id || '').replace('P-', ''), 10);
    const ts = Number.isFinite(ms) ? new Date(ms).toISOString() : new Date().toISOString();
    toAdd.push({
      id: seedId, type: 'plot_added',
      title: 'Plot added',
      detail: `"${plot.name || plot.id}" — ${plot.crop || 'Corn'}, ${plot.widthM && plot.heightM ? ((plot.widthM * plot.heightM) / 10000).toFixed(1) + ' ha' : '—'}.`,
      plotName: plot.name || null, meta: { stage: plot.stage },
      timestamp: ts,
    });
  }

  if (toAdd.length) {
    const merged = [...toAdd, ...existing]
      .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
      .slice(0, MAX_ENTRIES);
    try { localStorage.setItem(KEY(fd.farmId), JSON.stringify(merged)); } catch (_) {}
  }
}
