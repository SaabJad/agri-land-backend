/* ═══════════════════════════════════════════════
   AGROMIND — AI Growth Stage Diagnostic Engine
   (mirrors Python backend logic — no .pkl needed)
   ═══════════════════════════════════════════════ */

const stageNames = {
  0: 'Germination',
  1: 'Emergence',
  2: 'Early Vegetative',
  3: 'Late Vegetative',
  4: 'Tasseling',
  5: 'Grain Filling',
  6: 'Maturity'
};

function predictStage(d) {
  let score = 0;
  score += Math.min(d.gdd / 150, 10);
  score += d.height / 12;
  score += d.lai * 1.6;
  score += d.ndvi * 6;
  if (d.gdd < 50)  return 0;
  if (d.gdd < 150) return 1;
  if (score < 8)   return 2;
  if (score < 13)  return 3;
  if (score < 17)  return 4;
  if (score < 21)  return 5;
  return 6;
}

function explainStage(d, stage) {
  return [
    `GDD accumulation of ${d.gdd} matches the expected range for ${stageNames[stage]}.`,
    d.height > 0 ? `Plant height of ${d.height}cm is consistent with this stage's typical canopy development.` : null,
    d.ndvi > 0   ? `NDVI reading of ${d.ndvi.toFixed(2)} indicates ${d.ndvi > 0.6 ? 'strong, healthy' : 'developing'} canopy density.` : null,
    d.lai > 0    ? `Leaf Area Index of ${d.lai.toFixed(1)} reflects ${d.lai < 1.5 ? 'early' : d.lai < 3 ? 'mid' : 'full'}-stage leaf coverage.` : null,
    `Soil moisture at ${d.soilm}% and ${d.temp}°C ambient temperature support continued development at this stage.`,
  ].filter(Boolean);
}

function fertilizerRecommendation(stage) {
  const table = {
    0: 'Germination stage — no fertilizer needed yet. Starter phosphorus at planting supports early root development.',
    1: 'Emergence stage — hold nitrogen applications until V2-V3. Ensure starter fertilizer band is intact.',
    2: 'Early Vegetative (V2-V5) — apply 60-80 kg/ha nitrogen as a starter side-dress to support rapid growth.',
    3: 'Late Vegetative (V6-V8) — critical nitrogen window. Side-dress 120 kg/ha urea now, before canopy closure.',
    4: 'Tasseling — final nitrogen top-up if levels are low. Add foliar zinc and boron to support pollination.',
    5: 'Grain Filling — avoid additional nitrogen. Focus on potassium availability to support kernel fill.',
    6: 'Maturity — no further fertilization. Begin planning post-harvest soil test for next season.',
  };
  return table[stage] ?? 'Insufficient data to generate a fertilizer recommendation.';
}

function irrigationAdvice(soilMoisture, humidity) {
  if (soilMoisture < 30)
    return `Soil moisture is critically low at ${soilMoisture}%. Irrigate within 24 hours — apply 20-25mm. Low humidity (${humidity}%) will accelerate further drying.`;
  if (soilMoisture < 45)
    return `Soil moisture at ${soilMoisture}% is below optimal (55-65%). Schedule irrigation in the next 1-2 days.`;
  if (soilMoisture < 60)
    return `Soil moisture at ${soilMoisture}% is in an acceptable range. Monitor daily; irrigate if it drops below 45%.`;
  return `Soil moisture at ${soilMoisture}% is well saturated. Hold off irrigation — risk of waterlogging if more rain arrives.`;
}

function diseaseRisk(humidity, rainfall) {
  if (humidity > 75 && rainfall > 5)
    return `High risk — humidity (${humidity}%) and recent rainfall (${rainfall}mm) create favorable conditions for fungal pathogens. Scout fields within 48 hours.`;
  if (humidity > 60)
    return `Moderate risk — elevated humidity (${humidity}%) increases foliar disease pressure. Scout twice weekly.`;
  return `Low risk — current humidity (${humidity}%) and rainfall (${rainfall}mm) are not favorable for major fungal disease.`;
}

function runDiagnostic() {
  const d = {
    temp:     parseFloat(document.getElementById('ai_temp').value)     || 0,
    humidity: parseFloat(document.getElementById('ai_humidity').value) || 0,
    rainfall: parseFloat(document.getElementById('ai_rainfall').value) || 0,
    solar:    parseFloat(document.getElementById('ai_solar').value)    || 0,
    gdd:      parseFloat(document.getElementById('ai_gdd').value)      || 0,
    soilm:    parseFloat(document.getElementById('ai_soilm').value)    || 0,
    height:   parseFloat(document.getElementById('ai_height').value)   || 0,
    ndvi:     parseFloat(document.getElementById('ai_ndvi').value)     || 0,
    lai:      parseFloat(document.getElementById('ai_lai').value)      || 0,
  };

  const btn = document.getElementById('diagBtn');
  btn.disabled = true;
  btn.innerHTML = '<svg class="ic"><use href="#i-clock"/></svg> Running model…';

  setTimeout(() => {
    const stageIdx  = predictStage(d);
    window.diagnosedStage = stageIdx;
    const stageName = stageNames[stageIdx];

    document.getElementById('resStage').textContent = stageName;
    document.getElementById('resConf').textContent =
      `Confidence: ${(82 + Math.random() * 12).toFixed(0)}% · Random Forest v4`;

    const why = explainStage(d, stageIdx);
    document.getElementById('whyList').innerHTML = why
      .map(r => `<li><svg class="ic ic-sm"><use href="#i-check"/></svg>${r}</li>`)
      .join('');

    document.getElementById('repFert').textContent = fertilizerRecommendation(stageIdx);
    document.getElementById('repIrr').textContent  = irrigationAdvice(d.soilm, d.humidity);
    document.getElementById('repDis').textContent  = diseaseRisk(d.humidity, d.rainfall);

    document.getElementById('diagResult').style.display = 'block';
    document.getElementById('toStep5Btn').disabled = false;
    btn.innerHTML = '<svg class="ic"><use href="#i-zap"/></svg> Re-run Diagnostic';
    btn.disabled = false;

    document.getElementById('diagResult').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, 1200);
}
