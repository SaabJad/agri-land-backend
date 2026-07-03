import { useEffect, useRef, useState } from 'react';
import { useSession } from '../../state/SessionContext.jsx';
import { useFarmData } from '../../state/FarmDataContext.jsx';
import { Unity } from '../../api/api.js';
import { logActivity } from '../../utils/activityLog.js';
import { stageNames } from '../../api/diagnostic.js';

import Logo from '../Logo.jsx';
import Auth from './Auth.jsx';
import Welcome from './Welcome.jsx';
import Location from './Location.jsx';
import Crop from './Crop.jsx';
import Diagnostic from './Diagnostic.jsx';
import Soil from './Soil.jsx';
import Review from './Review.jsx';
import LoadingScreen from './LoadingScreen.jsx';

/* Orchestrates the entire onboarding wizard (auth -> s1..s6 -> loading -> dashboard), ported from
   onboarding.js. The step state machine, plotsArr collection, farm submission, and
   waitForComputedData polling are preserved exactly; only the "how it's wired to the DOM" part
   (curStep + document.getElementById toggling) became React state + conditional rendering. */

// Maps the web app's crop picker to the exact crop.type Unity's MaizePlotCropSpawner expects —
// only "maize" actually renders visually in Unity today (a project-wide, pre-existing scope
// limitation, not something introduced here).
const UNITY_CROP_TYPE = { Corn: 'maize' };

// Maps the soil questionnaire's drainage answer to Unity's soil-state prefab field, so the
// farmer's real answer actually changes what Unity shows (was previously hardcoded to 'MOIST').
// Confirmed against Assets/Scripts/SoilTerrainController.cs: SoilState enum is only
// {Dry, Wet, Plowed, Grass} — there is no "Moist" state, and ParseSoilState() does a
// substring match ("wet"/"plow"/"grass", else Dry), so "MOIST" would silently fall through to
// Dry anyway. Drainage only meaningfully maps to this enum's Dry/Wet pair: fast/moderate
// drainage (water doesn't pool) -> Dry, slow drainage ("stays puddled a day+") -> Wet.
const SOIL_STATE_BY_DRAINAGE = { fast: 'DRY', moderate: 'DRY', slow: 'WET' };

// Real-meter gap Unity leaves between adjacent plots when laying them out side-by-side along X
// (see toUnityPlotPayload below). Shared at module scope so the farm-level dimensions sent
// alongside the plots (further down) can size the terrain to actually fit every plot — sending a
// fixed 1000x1000 farm size regardless of how many/how wide the plots are let plots spill past
// the generated terrain's edge once their combined width exceeded it.
const PLOT_GAP_M = 20;

// carryForwardLocation is the previous plot's resolved location (lat/lon/country/region/district/
// addressLabel) — every plot added within the same onboarding session is on the same farm, so
// re-asking for a location the farmer already gave (and that "Add another plot" never even
// presented as already-known) was the actual bug being reported, not a missing feature. Still
// fully editable on the Location step (a farmer with genuinely non-contiguous fields can move the
// pin), just no longer forced to re-pick from scratch every time.
function defaultPlotFields(plotsCount, carryForwardLocation) {
  return {
    pln: plotsCount === 0 ? 'North Field' : `Field ${plotsCount + 1}`,
    lat: carryForwardLocation?.lat ?? '',
    lon: carryForwardLocation?.lon ?? '',
    country: carryForwardLocation?.country ?? '',
    region: carryForwardLocation?.region ?? '',
    district: carryForwardLocation?.district ?? '',
    addressLabel: carryForwardLocation?.addressLabel ?? '',
    pw: '200',
    ph: '150',
  };
}

function todayIso() {
  return new Date().toISOString().split('T')[0];
}

export default function Onboarding({ onLaunch, onCancel, showApiStatus, resumeData }) {
  const Session = useSession();
  const { setFd, diagnosedStageRef, lastPreviewRef, previewBaselineRef } = useFarmData();

  // resumeData is set when the farmer clicks "Add more plots" from the setup banner after
  // skipping setup earlier (mirrors resumeSetup() in onboarding.js, which re-shows #ob-wrap and
  // jumps straight into addAnotherPlot() — skipping auth and preserving the already-collected
  // plots/name/farm so they aren't lost).
  const isResuming = !!resumeData;

  // 'auth' | 1 | 2 | 3 | 4 | 5 | 6 | 'loading'
  const [step, setStep] = useState(isResuming ? 2 : 'auth');

  // s1 fields
  const [name, setName] = useState(resumeData?.name || 'Ahmad');
  const [farmName, setFarmName] = useState(resumeData?.farm || 'Green Valley Farm');

  // s2 fields (current plot being configured) — resuming a session with already-collected plots
  // carries the last one's location forward too, same as addAnotherPlot() does mid-session.
  // If the user clicked "Edit" on an existing plot, resumeData.editingPlot contains it.
  // Pre-fill all wizard fields from that plot so editing feels seamless.
  const ep = resumeData?.editingPlot || null;

  const [plotFields, setPlotFields] = useState(() => {
    if (ep) {
      return {
        pln: ep.name || '', lat: ep.lat ?? '', lon: ep.lon ?? '',
        country: ep.country || '', region: ep.region || '',
        district: ep.district || '', addressLabel: ep.addressLabel || '',
        pw: String(ep.widthM || 200), ph: String(ep.heightM || 150),
      };
    }
    const lastPlot = resumeData?.plots?.[resumeData.plots.length - 1];
    return defaultPlotFields(resumeData?.plots?.length || 0, lastPlot && {
      lat: lastPlot.lat, lon: lastPlot.lon,
      country: lastPlot.country, region: lastPlot.region,
      district: lastPlot.district, addressLabel: lastPlot.addressLabel,
    });
  });

  // s3 fields
  const [crop, setCrop] = useState(ep?.crop || 'Corn');
  const [plantDate, setPlantDate] = useState(() => {
    if (ep?.plantingDate) return ep.plantingDate;
    const d = new Date();
    d.setDate(d.getDate() - 60);
    return d.toISOString().split('T')[0];
  });

  // s4 fields
  const [plantHeightCategory, setPlantHeightCategory] = useState(ep?.plantHeightCategory || 'Medium');
  const [cropGreennessLevel, setCropGreennessLevel] = useState(ep?.cropGreennessLevel || 'Moderate');
  const [leafCanopyDensity, setLeafCanopyDensity] = useState(ep?.leafCanopyDensity || 'Average');

  // Derive questionnaire answers from stored soil chemistry when the original
  // tile selections were not saved (plots created before this field existed).
  const _deriveColor = (ph) => {
    const v = parseFloat(ph) || 6.8;
    if (v >= 6.5) return 'dark';
    if (v >= 6.0) return 'medium';
    if (v >= 5.5) return 'light';
    if (v >= 5.0) return 'reddish';
    return 'pale';
  };
  const _deriveTexture = (soilType) => {
    const t = (soilType || '').toLowerCase();
    if (t.includes('sandy')) return 'gritty';
    if (t.includes('clay') || t.includes('silt')) return 'sticky';
    return 'smooth';
  };
  const _deriveCompost = (om) => {
    const v = parseFloat(om) || 3.2;
    if (v >= 4) return 'regular';
    if (v >= 2) return 'occasional';
    return 'rare';
  };

  // s5 fields — pre-fill from editing plot if available
  const [soil, setSoil] = useState(ep ? {
    stype: ep.soilType || 'Sandy loam',
    sph: String(ep.soilPH || '6.8'),
    som: String(ep.organicMatter || '3.2'),
    drainage: ep.soilDrainage || 'moderate',
    // Use stored answers if available; fall back to values derived from soil chemistry
    // so tiles always show something selected rather than all being blank.
    color:         ep.soilColor        || _deriveColor(ep.soilPH),
    texture:       ep.soilTexture      || _deriveTexture(ep.soilType),
    compostHistory:ep.soilCompostHistory || _deriveCompost(ep.organicMatter),
    fertilization: { nitrogenLevel: ep.nitrogenLevel || 'medium' },
    irrigationMethod:   ep.irrigationMethod    || 'drip',
    irrigationFrequency:ep.irrigationFrequency || 'every2-3',
    lastIrrigationDate: ep.lastIrrigationDate  || (() => {
      // Default to 2 days ago when no date was stored — aligns with the every-2-3-days default
      const d = new Date(); d.setDate(d.getDate() - 2); return d.toISOString().split('T')[0];
    })(),
  } : {
    stype: 'Sandy loam', sph: '6.8', som: '3.2',
    color: 'medium', texture: 'smooth', drainage: 'moderate', compostHistory: 'occasional',
    // Default irrigation + nitrogen so the farmer sees pre-filled sensible values
    // and can change them rather than leaving everything blank.
    irrigationMethod: 'drip',
    irrigationFrequency: 'every2-3',
    lastIrrigationDate: (() => { const d = new Date(); d.setDate(d.getDate() - 2); return d.toISOString().split('T')[0]; })(),
    fertilization: { nitrogenLevel: 'medium' },
  });

  // overrides detected during step 4, applied when the plot is finally collected in finishPlot()
  const [pendingOverrides, setPendingOverrides] = useState({});

  // collected plots across the wizard (mirrors plotsArr) — preserved across a resumeSetup() re-entry
  // When editing an existing plot, exclude it from plotsArr so it isn't treated as a
  // pre-existing plot and doesn't appear as a duplicate when the edited version is saved.
  const [plotsArr, setPlotsArr] = useState(
    (resumeData?.plots || []).filter(p => !ep || p.id !== ep.id)
  );
  const [plotSavedSummary, setPlotSavedSummary] = useState('');
  const [setupSkipped, setSetupSkipped] = useState(false);

  // loading screen state
  const [loadStep, setLoadStep] = useState(0);
  const [loadTitle, setLoadTitle] = useState('Analysing your farm…');
  const [loadSubtitle, setLoadSubtitle] = useState('Connecting to NASA POWER API');
  const [loadProgress, setLoadProgress] = useState(0);

  const visualIntervalRef = useRef(null);

  // Unity.getFull() returns each plot in the raw backend/Unity payload shape (plotId, dimensions:
  // {width,length}, crop: {type, variety, ...} as an OBJECT, soil: {type, state}, no name/lat/lon
  // of its own). Plots.jsx/Analytics.jsx/Dashboard.jsx all expect the wizard's flatter shape
  // instead (id, name, crop as a STRING, widthM, heightM, lat/lon, soilType...) — rendering the
  // raw crop object directly as `{plot.crop}` is what threw "Objects are not valid as a React
  // child". Map one shape into the other here so both the fresh-signup and returning-login paths
  // produce identical plot objects for downstream screens.
  function normalizeUnityPlot(rawPlot, index, farm, dbPlotsByStringId) {
    const loc = farm?.location || {};
    const irr = rawPlot.crop?.irrigation || {};
    return {
      id: rawPlot.plotId,
      dbPlotId: dbPlotsByStringId.get(rawPlot.plotId) ?? null,
      name: `Plot ${index + 1}`,
      crop: rawPlot.crop?.variety || rawPlot.crop?.type || 'Corn',
      widthM: rawPlot.dimensions?.width ?? null,
      heightM: rawPlot.dimensions?.length ?? null,
      lat: loc.latitude ?? null,
      lon: loc.longitude ?? null,
      country: loc.country || '',
      region: loc.region || '',
      district: loc.district || '',
      plantingDate: rawPlot.crop?.plantingDate || '',
      plantHeightCategory: rawPlot.crop?.plantHeightCategory || '',
      cropGreennessLevel: rawPlot.crop?.cropGreennessLevel || '',
      leafCanopyDensity: rawPlot.crop?.leafCanopyDensity || '',
      soilType: rawPlot.soil?.type || '',
      soilDrainage: rawPlot.soil?.state === 'WET' ? 'slow' : rawPlot.soil?.state === 'DRY' ? 'fast' : 'moderate',
      // Irrigation fields — stored in crop_details.irrigation by toUnityPlotPayload
      irrigationMethod: irr.method || '',
      irrigationFrequency: irr.frequency || '',
      lastIrrigationDate: irr.lastIrrigationDate || '',
      // Questionnaire fields — stored in crop_details since the recent fix
      soilColor: rawPlot.crop?.soilColor || '',
      soilTexture: rawPlot.crop?.soilTexture || '',
      soilCompostHistory: rawPlot.crop?.soilCompostHistory || '',
      nitrogenLevel: rawPlot.crop?.nitrogenLevel || '',
    };
  }

  // After login, check whether this farmer already has a farm saved from a previous session —
  // if so, load it straight into the dashboard instead of re-asking onboarding questions they've
  // already answered. Only first-time signups (no existing farms) go through the wizard.
  async function loadExistingFarm(resolvedName) {
    if (!Session.userId) return false;

    // Step 1: find the user's farm list. Retry once on failure (Railway cold starts ~5-10s).
    // This is the gate: if the user has no farms, they must go through setup. If they DO have
    // a farm, we MUST send them to the dashboard regardless of what happens next — any error
    // after this point (getFull timeout, partial data, etc.) must NOT send them back to the wizard.
    let farms;
    try {
      farms = await Unity.list(Session.userId);
    } catch (_) {
      try {
        await new Promise(r => setTimeout(r, 3000));
        farms = await Unity.list(Session.userId);
      } catch (e2) {
        console.warn('[Onboarding] Unity.list failed after retry:', e2.message);
        return false;
      }
    }
    if (!farms || farms.length === 0) return false;

    // Step 2: load full farm data. This can fail (AI computation not ready, network hiccup)
    // without sending the user back to setup — we fall back to a minimal fd so the dashboard
    // still loads and the polling mechanism picks up the missing data later.
    const mostRecent = farms[farms.length - 1];
    Session.farmId = mostRecent.farm_id;
    Session.plotIds = (mostRecent.plots || []).map(p => p.id);
    Session.save();

    let full = null;
    try {
      full = await Unity.getFull(mostRecent.farm_id, Session.userId);
    } catch (e) {
      console.warn('[Onboarding] Unity.getFull failed (launching with minimal data):', e.message);
    }

    const dbPlotsByStringId = new Map(
      (mostRecent.plots || []).map(p => [p.plot_identifier, p.id])
    );
    const rawPlots = full?.plots || [];
    const normalizedPlots = rawPlots.map((p, i) => normalizeUnityPlot(p, i, full?.farm, dbPlotsByStringId));
    const firstComputed = full?.computed?.plots?.[0];

    onLaunch({
      name: resolvedName,
      farm: full?.farm?.name || mostRecent.name || 'My Farm',
      userId: Session.userId,
      farmId: Session.farmId,
      plots: normalizedPlots,
      crop: normalizedPlots[0]?.crop || 'Corn',
      stage: firstComputed?.growth?.stage || 'Unknown',
      locationLabel: [full?.farm?.location?.district, full?.farm?.location?.country].filter(Boolean).join(', ') || null,
      computed: full?.computed || null,
    }, false);
    return true;
  }

  function authed(user, registeredName) {
    const resolvedName = registeredName || user.full_name || name;
    setName(resolvedName);
    setStep('checking');

    if (registeredName) {
      // ── REGISTRATION ────────────────────────────────────────────────────────
      // Fresh account: check if a farm somehow already exists (edge case),
      // otherwise start the wizard from step 1 to collect farm name + first plot.
      loadExistingFarm(resolvedName).then(loaded => {
        if (!loaded) setStep(1);
      });
    } else {
      // ── SIGN-IN ─────────────────────────────────────────────────────────────
      // A returning user ALWAYS goes to the dashboard — never the wizard.
      // If they have a farm: load it. If not (farm deleted, DB wiped, save failed):
      // open the dashboard with an empty fd and let them add a plot from "My Plots".
      // This is the permanent rule: sign-in → dashboard, period.
      loadExistingFarm(resolvedName).then(loaded => {
        if (!loaded) {
          const firstName = resolvedName.split(' ')[0] || 'My';
          onLaunch({
            name: resolvedName,
            farm: `${firstName}'s Farm`,
            userId: Session.userId,
            farmId: null,
            plots: [],
            crop: 'Corn',
            stage: 'Unknown',
            locationLabel: null,
            computed: null,
          }, false);
        }
      });
    }
  }

  /* Transforms a locally-collected plot into the exact PlotSchema shape /unity/farms/ expects.
     allPlots is needed (not just this plot + its index) to lay plots out side-by-side: Unity
     treats position.x/dimensions.width as the same real-meter units (both get multiplied by the
     same farmWorldScale), so offsetting by just `index` (0, 1, 2...) put 200m-wide plots only
     1 meter apart — they ended up almost completely overlapping into what looked like one merged
     field, with overlapping click colliders selecting both at once. Offsetting by the summed
     width of every earlier plot (plus a gap) actually separates them. */
  function toUnityPlotPayload(plot, index, allPlots) {
    const offsetX = allPlots
      .slice(0, index)
      .reduce((sum, p) => sum + (p.widthM || 200) + PLOT_GAP_M, 0);
    const cropPayload = {
      type: UNITY_CROP_TYPE[plot.crop] || (plot.crop || 'corn').toLowerCase(),
      variety: plot.crop || 'Standard',
      plantingDate: plot.plantingDate || new Date().toISOString().split('T')[0],
      plantHeightCategory: plot.plantHeightCategory,
      cropGreennessLevel: plot.cropGreennessLevel,
      leafCanopyDensity: plot.leafCanopyDensity,
      spacing: { rowSpacingCm: 75, plantSpacingCm: 20 },
      // Irrigation + soil questionnaire metadata — stored so they round-trip on edit
      irrigation: {
        method: plot.irrigationMethod || '',
        frequency: plot.irrigationFrequency || '',
        lastIrrigationDate: plot.lastIrrigationDate || '',
      },
      soilColor: plot.soilColor || '',
      soilTexture: plot.soilTexture || '',
      soilCompostHistory: plot.soilCompostHistory || '',
      nitrogenLevel: plot.nitrogenLevel || '',
      ...plot.overrides,
    };
    return {
      plotId: plot.id,
      position: { x: offsetX, y: 0, z: 0 },
      dimensions: { width: plot.widthM, length: plot.heightM, unit: 'm' },
      soil: {
        useDefault: false,
        type: (plot.soilType || 'Sandy loam').toUpperCase().replace(/\s+/g, '_'),
        // Was hardcoded to 'MOIST' regardless of the farmer's actual drainage answer, so Unity's
        // soil-state prefab could never reflect the soil questionnaire — derive it instead.
        state: SOIL_STATE_BY_DRAINAGE[plot.soilDrainage] || 'DRY',
      },
      crop: cropPayload,
      status: 'active',
    };
  }

  function collectCurrentPlot(overrides) {
    const diagnosedStage = diagnosedStageRef.current;
    const plot = {
      id: 'P-' + Date.now(),
      name: plotFields.pln || ('Field ' + (plotsArr.length + 1)),
      lat: parseFloat(plotFields.lat) || 33.8886,
      lon: parseFloat(plotFields.lon) || 35.4955,
      country: plotFields.country || '',
      region: plotFields.region || '',
      district: plotFields.district || '',
      addressLabel: plotFields.addressLabel || '',
      widthM: parseFloat(plotFields.pw) || 200,
      heightM: parseFloat(plotFields.ph) || 150,
      plantingDate: plantDate || '',
      crop,
      stageIndex: diagnosedStage,
      stage: diagnosedStage !== null ? stageNames[diagnosedStage] : 'Unknown',
      soilType: soil.stype || 'Sandy loam',
      soilPH: parseFloat(soil.sph) || 6.8,
      organicMatter: parseFloat(soil.som) || 3.0,
      soilDrainage: soil.drainage || 'moderate',
      // Questionnaire raw answers — stored so they can be pre-filled when editing this plot
      soilColor: soil.color || '',
      soilTexture: soil.texture || '',
      soilCompostHistory: soil.compostHistory || '',
      nitrogenLevel: soil?.fertilization?.nitrogenLevel || '',
      irrigationMethod: soil.irrigationMethod || '',
      irrigationFrequency: soil.irrigationFrequency || '',
      lastIrrigationDate: soil.lastIrrigationDate || '',
      userId: Session.userId,
      plantHeightCategory,
      cropGreennessLevel,
      leafCanopyDensity,
      overrides: overrides || {},
      healthIndex: Math.round(60 + (diagnosedStage !== null ? diagnosedStage * 4 : 10) + Math.random() * 10),
      dbPlotId: ep?.dbPlotId || null,
    };
    return plot;
  }

  function handleDiagnosticContinue(overrides) {
    // stash overrides for use at finishPlot() time
    setPendingOverrides(overrides);
    setStep(5);
  }

  function finishPlot() {
    const plot = collectCurrentPlot(pendingOverrides);
    setPlotsArr(prev => [...prev, plot]);
    setPlotSavedSummary(`${plot.name} added — ${plot.crop}, ${((plot.widthM * plot.heightM) / 10000).toFixed(1)} ha, stage: ${plot.stage}.`);
    setStep(6);
  }

  // "Save & Return" — used by the Update button on each step when editing.
  // BUG NOTE: React state (setPlotsArr) is async — calling launch() immediately after
  // would read the old plotsArr value (before the update), so builtFd.plots would be
  // missing the new plot. Fix: build the final list synchronously and pass it to launch().
  function saveAndReturn() {
    const plot = collectCurrentPlot(pendingOverrides);
    // Force dbPlotId=null so submitFarmAndWait treats it as a new plot and calls addPlot().
    // The old backend entry (ep.dbPlotId) is deleted after the new one is created.
    const oldDbPlotId = plot.dbPlotId; // ep.dbPlotId was copied in by collectCurrentPlot
    plot.dbPlotId = null;
    plot._oldDbPlotId = oldDbPlotId; // stash so submitFarmAndWait can delete the old backend entry

    // Build updated list synchronously — don't rely on setPlotsArr's async state update.
    const finalPlots = [...plotsArr, plot];
    setPlotsArr(finalPlots); // keep state consistent
    launch(finalPlots);      // pass directly to avoid reading stale plotsArr
  }

  function addAnotherPlot() {
    setPlotFields(defaultPlotFields(plotsArr.length, plotFields));
    setCrop('Corn');
    // Deliberately NOT carried forward, unlike location — silently reusing the previous plot's
    // planting date is exactly what made every plot in a session predict the same growth stage
    // regardless of the farmer's height/greenness/density answers (days-since-planting dominates
    // the model far more than those do). Resetting to today forces a conscious choice per plot
    // instead of an invisible stale one.
    setPlantDate(todayIso());
    setPlantHeightCategory('Medium');
    setCropGreennessLevel('Moderate');
    setLeafCanopyDensity('Average');
    diagnosedStageRef.current = null;
    previewBaselineRef.current = null;
    lastPreviewRef.current = null;
    setPendingOverrides({});
    // Soil intentionally NOT reset — plots on the same farm share the same soil type,
    // drainage, and irrigation setup. The farmer can change any field on the Soil step
    // if this plot genuinely differs, but the default of re-answering from scratch
    // every time was unnecessary friction.
    setSetupSkipped(false);
    setStep(2);
  }

  function skipSetup() {
    setSetupSkipped(true);
    launch();
  }

  async function waitForComputedData(farmId, userId, plotIdentifiers, maxAttempts = 20, intervalMs = 1500) {
    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      try {
        const computed = await Unity.getComputed(farmId, userId);
        const plots = computed?.computed?.plots || [];
        const allReady = plotIdentifiers.every(pid =>
          plots.some(cp => cp.plotId === pid && cp.growth && cp.growth.stageCode)
        );
        if (allReady) {
          return computed;
        }
      } catch (_) { /* keep polling */ }
      await new Promise(r => setTimeout(r, intervalMs));
    }
    return null;
  }

  async function submitFarmAndWait(builtFd) {
    if (!Session.userId) {
      // Demo mode / not logged in via the real backend — nothing to submit.
      await new Promise(r => setTimeout(r, 3000));
      onLaunch(builtFd, setupSkipped);
      return;
    }

    try {
      const existingFarmId = Session.farmId;

      if (existingFarmId) {
        // Adding plot(s) to an existing farm — do NOT call uploadScene here. That would create a
        // brand-new farm row every time, orphaning the original farm and all its computed data,
        // and leaving the new plot disconnected from the farmer's real DB record.
        // Instead: only submit the NEW plots (dbPlotId === null) via addPlot, which uses the
        // correct /unity/farms/{id}/plots endpoint scoped to the already-existing farm.
        // Use builtFd.plots (the synchronously-built list), NOT the plotsArr closure
        // variable which may still hold the pre-saveAndReturn value due to async state.
        const allPlots = Array.isArray(builtFd.plots) ? builtFd.plots : [];
        const newPlots = allPlots.filter(p => p.dbPlotId == null);
        for (const plot of newPlots) {
          const plotIndex = allPlots.indexOf(plot);
          const payload = toUnityPlotPayload(plot, plotIndex, allPlots);
          const res = await Unity.addPlot(existingFarmId, payload);
          const dbId = res?.plot?.id ?? null;
          plot.dbPlotId = dbId;
          if (dbId != null) Session.plotIds = [...(Session.plotIds || []), dbId];

          // If this plot replaced an edited one, delete the old backend entry now that
          // the new one is saved — prevents the old plot from lingering in the DB.
          if (plot._oldDbPlotId) {
            try {
              await fetch(`https://agri-land-backend-production.up.railway.app/api/v1/unity/farms/${existingFarmId}/plots/${plot._oldDbPlotId}`, { method: 'DELETE' });
              Session.plotIds = (Session.plotIds || []).filter(id => id !== plot._oldDbPlotId);
            } catch (_) {}
            delete plot._oldDbPlotId;
          }
        }
        Session.save();

        // Poll until the backend's background AI task finishes for the new plot(s).
        // Log each new plot to the activity history
        for (const plot of newPlots) {
          logActivity(existingFarmId, {
            type: 'plot_added', title: 'Plot added',
            detail: `"${plot.name || plot.id}" — ${plot.crop || 'Corn'}, ${plot.widthM && plot.heightM ? ((plot.widthM * plot.heightM)/10000).toFixed(1)+' ha' : '—'}.`,
            plotName: plot.name || null,
          });
        }

        const newIdentifiers = newPlots.map(p => p.id);
        const computed = await waitForComputedData(existingFarmId, Session.userId, newIdentifiers);
        const ready = !!computed;
        if (ready) builtFd.computed = computed;
        showApiStatus?.(ready ? 'Plot saved ✓' : 'Plot saved — AI computing, refresh in a moment', ready ? 'ok' : 'pending');
      } else {
        // First-time signup: create the full farm + all plots in one call.
        const farmPayload = {
          farmId: `F-${Date.now()}`,
          name: builtFd.farm,
          location: {
            // Resolved by reverse-geocoding the farmer's actual map pin (LocationMap.jsx) — falls
            // back to "Unknown" only if geocoding genuinely failed, never to a hardcoded place.
            country: plotsArr[0]?.country || 'Unknown',
            region: plotsArr[0]?.region || 'Unknown',
            district: plotsArr[0]?.district || 'Unknown',
            // Backend location is farm-level only — using the first plot's coordinates as a
            // pragmatic stand-in since this UI lets farmers enter per-plot coordinates.
            latitude: plotsArr[0]?.lat ?? 33.8886,
            longitude: plotsArr[0]?.lon ?? 35.4955,
          },
          // Must fit every plot laid out side-by-side (see toUnityPlotPayload's offsetX) plus
          // FieldGenerator's own terrainExtraPercent margin — a fixed 1000x1000 regardless of plot
          // count/size let extra plots' positions fall outside the generated terrain entirely.
          dimensions: {
            width: Math.max(
              1000,
              plotsArr.reduce((sum, p) => sum + (p.widthM || 200), 0) + PLOT_GAP_M * Math.max(0, plotsArr.length - 1)
            ),
            length: Math.max(1000, ...plotsArr.map(p => p.heightM || 150)),
            unit: 'm',
          },
          defaultSoil: { type: 'LOAMY', state: 'MOIST' },
        };
        const plotsPayload = plotsArr.map((p, i) => toUnityPlotPayload(p, i, plotsArr));

        const response = await Unity.uploadScene(Session.userId, farmPayload, plotsPayload);
        Session.farmId = response.farm_id;
        Session.plotIds = (response.plots || []).map(p => p.id);
        Session.save();

        // CRITICAL: builtFd.farmId was captured as null (Session.farmId was null when builtFd
        // was created in launch()). Update it now so handleLaunch gets the real farmId and
        // can post /dev/farm-context before Shell renders, preventing the black screen.
        builtFd.farmId = response.farm_id;

        // Attach each plot's real DB id back onto plotsArr (and therefore builtFd.plots, since
        // it's the same array reference) — needed for any feature that calls a /plots/{id}/...
        // endpoint later (e.g. logging an irrigation event from the Analytics page).
        (response.plots || []).forEach((dbPlot, i) => {
          if (plotsArr[i]) plotsArr[i].dbPlotId = dbPlot.id;
        });

        const plotIdentifiers = plotsArr.map(p => p.id);
        const computed = await waitForComputedData(Session.farmId, Session.userId, plotIdentifiers);
        const ready = !!computed;
        if (ready) builtFd.computed = computed;
        showApiStatus?.(ready ? 'Farm saved to server ✓' : 'Saved — still computing, check back shortly', ready ? 'ok' : 'pending');
      }
    } catch (e) {
      console.warn('[API] Farm save failed:', e.message);
      showApiStatus?.('Saved locally — backend offline', 'pending');
    }

    onLaunch(builtFd, setupSkipped);
  }

  function launch(overridePlots) {
    // overridePlots is passed by saveAndReturn() to avoid reading stale React state
    const activePlots = Array.isArray(overridePlots) ? overridePlots
                      : Array.isArray(plotsArr)     ? plotsArr
                      : [];
    const builtFd = {
      name: name || 'Ahmad',
      farm: farmName || 'Green Valley Farm',
      userId: Session.userId,
      farmId: Session.farmId,
      plots: activePlots,
      crop: activePlots.length ? activePlots[0].crop : crop,
      stage: activePlots.length ? activePlots[0].stage : 'Unknown',
      locationLabel: [activePlots[0]?.district, activePlots[0]?.country].filter(Boolean).join(', ') || null,
    };
    // DO NOT call setFd(builtFd) here — doing so immediately renders Shell before the
    // farm is saved, causing a black screen. setFd is called properly by handleLaunch()
    // at the end of submitFarmAndWait() once the backend save is complete.
    setStep('loading');

    const visualSteps = [
      { t: 'Fetching NASA climate data…', s: 'Connecting to NASA POWER API', p: 20, lst: 0 },
      { t: 'Loading soil composition…', s: 'Cross-referencing live soil moisture data', p: 42, lst: 1 },
      { t: 'Running growth-stage AI…', s: `Diagnosing ${plotsArr.length || 1} plot(s) with Random Forest`, p: 64, lst: 2 },
      { t: 'Building yield forecast…', s: 'Generating personalised recommendations', p: 84, lst: 3 },
      { t: 'Preparing your dashboard…', s: 'Almost ready — polishing the final touches!', p: 100, lst: 4 },
    ];

    const advanceVisual = (i) => {
      const st = visualSteps[i];
      setLoadTitle(st.t);
      setLoadSubtitle(st.s);
      setLoadProgress(st.p);
      setLoadStep(st.lst);
    };

    let visualStep = 0;
    advanceVisual(0);
    visualIntervalRef.current = setInterval(() => {
      visualStep++;
      if (visualStep < visualSteps.length) advanceVisual(visualStep);
      else clearInterval(visualIntervalRef.current);
    }, 900);

    submitFarmAndWait(builtFd);
  }

  useEffect(() => {
    return () => { if (visualIntervalRef.current) clearInterval(visualIntervalRef.current); };
  }, []);

  return (
    <div id="ob-wrap">
      <div className="obc" id="ob-inner">
        {step === 'auth' && <Auth onAuthed={authed} showApiStatus={showApiStatus} />}
        {step === 'checking' && (
          <div id="sld">
            <div className="ld">
              <div className="orb orb-logo">
                <Logo size="sm" />
              </div>
              <div style={{ position: 'relative', zIndex: 1, width: '100%' }}>
                <div className="ltit">Welcome back…</div>
                <div className="lsub">Checking for your existing farm</div>
              </div>
            </div>
          </div>
        )}
        <Welcome
          active={step === 1}
          name={name} setName={setName}
          farmName={farmName} setFarmName={setFarmName}
          onContinue={() => setStep(2)}
        />
        <Location
          active={step === 2}
          plot={plotFields} setPlot={setPlotFields}
          onBack={isResuming && onCancel ? onCancel : () => setStep(1)}
          backLabel={isResuming && onCancel ? 'My Plots' : undefined}
          onContinue={() => setStep(3)}
          onSaveChanges={ep ? saveAndReturn : null}
        />
        <Crop
          active={step === 3}
          crop={crop} setCrop={setCrop}
          plantDate={plantDate} setPlantDate={setPlantDate}
          onBack={() => setStep(2)}
          onContinue={() => setStep(4)}
          onSaveChanges={ep ? saveAndReturn : null}
        />
        <Diagnostic
          active={step === 4}
          plot={{ lat: plotFields.lat, lon: plotFields.lon, plantDate }}
          plantHeightCategory={plantHeightCategory} setPlantHeightCategory={setPlantHeightCategory}
          cropGreennessLevel={cropGreennessLevel} setCropGreennessLevel={setCropGreennessLevel}
          leafCanopyDensity={leafCanopyDensity} setLeafCanopyDensity={setLeafCanopyDensity}
          onBack={() => setStep(3)}
          onContinue={handleDiagnosticContinue}
          showApiStatus={showApiStatus}
          editingHasData={!!ep}
          onSaveChanges={ep ? saveAndReturn : null}
        />
        <Soil
          active={step === 5}
          soil={soil} setSoil={setSoil}
          onBack={() => setStep(4)}
          onSave={finishPlot}
          onDiscard={() => setStep(2)}
          onSaveChanges={ep ? saveAndReturn : null}
          isEditing={!!ep}
        />
        <Review
          active={step === 6}
          summary={plotSavedSummary}
          plotsArr={plotsArr}
          onAddAnother={addAnotherPlot}
          onLaunch={launch}
          onSkip={skipSetup}
          isResuming={isResuming}
          onDiscard={() => {
            // Remove the plot that was just added and go back to location step
            setPlotsArr(prev => prev.slice(0, -1));
            setStep(2);
          }}
        />
        <LoadingScreen
          active={step === 'loading'}
          step={loadStep}
          title={loadTitle}
          subtitle={loadSubtitle}
          progressPct={loadProgress}
        />
      </div>
    </div>
  );
}
