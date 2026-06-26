/* ═══════════════════════════════════════════════
   AGROMIND — AI Growth Stage Diagnostic (Real API: /ml/preview/growth-stage)
   Ported near-verbatim from js/diagnostic.js. Pure logic — no DOM coupling.
   ═══════════════════════════════════════════════ */

export const stageNames = {
  0: 'Germination',
  1: 'Emergence',
  2: 'Early Vegetative',
  3: 'Late Vegetative',
  4: 'Tasseling',
  5: 'Grain Filling',
  6: 'Maturity',
};

export function explainStage(preview) {
  const g = preview.growth, a = preview.agronomy;
  return [
    `Cumulative GDD of ${a.cumulativeGdd} matches the expected range for ${g.stage}.`,
    `NDVI of ${a.ndvi.toFixed(2)} and LAI of ${a.lai.toFixed(1)} (estimated from your plant
      height/greenness/density selections) are consistent with this stage.`,
    `Model confidence: ${Math.round(g.confidence * 100)}% (${g.model_used === 'ml' ? 'Random Forest classifier' : 'rule-based fallback — model unavailable'}).`,
  ];
}

export function fertilizerRecommendation(stage) {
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

export function irrigationAdvice(soilMoisturePct, humidity) {
  if (soilMoisturePct < 30)
    return `Soil moisture is critically low at ${soilMoisturePct.toFixed(0)}%. Irrigate within 24 hours — apply 20-25mm. Low humidity (${humidity}%) will accelerate further drying.`;
  if (soilMoisturePct < 45)
    return `Soil moisture at ${soilMoisturePct.toFixed(0)}% is below optimal (55-65%). Schedule irrigation in the next 1-2 days.`;
  if (soilMoisturePct < 60)
    return `Soil moisture at ${soilMoisturePct.toFixed(0)}% is in an acceptable range. Monitor daily; irrigate if it drops below 45%.`;
  return `Soil moisture at ${soilMoisturePct.toFixed(0)}% is well saturated. Hold off irrigation — risk of waterlogging if more rain arrives.`;
}

export function diseaseRisk(humidity, rainfall) {
  if (humidity > 75 && rainfall > 5)
    return `High risk — humidity (${humidity}%) and recent rainfall (${rainfall}mm) create favorable conditions for fungal pathogens. Scout fields within 48 hours.`;
  if (humidity > 60)
    return `Moderate risk — elevated humidity (${humidity}%) increases foliar disease pressure. Scout twice weekly.`;
  return `Low risk — current humidity (${humidity}%) and rainfall (${rainfall}mm) are not favorable for major fungal disease.`;
}
