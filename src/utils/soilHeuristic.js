/* Approximates soil pH, organic matter %, and soil type from simple, farmer-observable questions
   instead of asking for lab-grade numbers most farmers don't have. Standard field-observation
   rules of thumb:
   - Darker soil color correlates with higher organic matter, which buffers pH toward neutral.
   - Reddish color (iron oxide) is classically associated with more weathered, acidic soils.
   - Pale/grayish color often indicates calcareous or waterlogged-reduced conditions, alkaline-leaning.
   Always returned as a labeled range + a midpoint estimate — never presented as a precise reading. */

const PH_BY_COLOR = {
  dark: { range: [6.5, 7.0], soilMatter: [4, 6] },
  medium: { range: [6.0, 6.8], soilMatter: [2.5, 4] },
  light: { range: [6.0, 7.5], soilMatter: [1.5, 2.5] },
  reddish: { range: [5.0, 6.0], soilMatter: [1, 2] },
  pale: { range: [7.0, 8.0], soilMatter: [0.5, 1.5] },
};

const COMPOST_BONUS = {
  regular: 1,
  occasional: 0.3,
  rare: 0,
};

const SOIL_TYPE_BY_TEXTURE_DRAINAGE = {
  gritty: 'Sandy loam',
  smooth: 'Clay loam',
  sticky: 'Silty clay',
};

export const SOIL_COLOR_OPTIONS = [
  { value: 'dark', label: 'Dark brown / black', swatch: '#3b2a1d' },
  { value: 'medium', label: 'Medium brown', swatch: '#6b4a30' },
  { value: 'light', label: 'Light brown / tan', swatch: '#b08c63' },
  { value: 'reddish', label: 'Reddish', swatch: '#9c4a30' },
  { value: 'pale', label: 'Pale / grayish', swatch: '#c9c2b4' },
];

// No icon field — the label + sub text already say everything needed (e.g. "Gritty / sandy" +
// "Doesn't hold a shape when squeezed"); the previous custom texture/compost icon sets were
// flagged as hard to read and not liked visually, same call already made for canopy density.
export const SOIL_TEXTURE_OPTIONS = [
  { value: 'gritty', label: 'Gritty / sandy', sub: "Doesn't hold a shape when squeezed" },
  { value: 'smooth', label: 'Smooth & slightly sticky', sub: 'Loamy — holds a loose shape' },
  { value: 'sticky', label: 'Sticky & dense when wet', sub: 'Clay-like — holds shape firmly' },
];

export const SOIL_DRAINAGE_OPTIONS = [
  { value: 'fast', label: 'Drains in minutes after rain', icon: 'i-droplet', fill: 1 },
  { value: 'moderate', label: 'Takes a few hours to drain', icon: 'i-droplet', fill: 2 },
  { value: 'slow', label: 'Stays puddled / muddy for a day+', icon: 'i-droplet', fill: 3 },
];

export const COMPOST_OPTIONS = [
  { value: 'regular', label: 'Regularly (every season)' },
  { value: 'occasional', label: 'Occasionally' },
  { value: 'rare', label: 'Rarely / never' },
];

export function estimateSoilFromQuestionnaire({ color, texture, drainage, compostHistory }) {
  const colorData = PH_BY_COLOR[color] || PH_BY_COLOR.medium;
  const [phMin, phMax] = colorData.range;
  const phEstimate = Math.round(((phMin + phMax) / 2) * 10) / 10;

  const [omMin, omMax] = colorData.soilMatter;
  const bonus = COMPOST_BONUS[compostHistory] || 0;
  const organicMatterEstimate = Math.round(((omMin + omMax) / 2 + bonus) * 10) / 10;

  const suggestedSoilType = SOIL_TYPE_BY_TEXTURE_DRAINAGE[texture]
    || (drainage === 'fast' ? 'Loamy sand' : 'Clay loam');

  return {
    phRange: [phMin, phMax],
    phEstimate,
    organicMatterRange: [omMin, Math.round((omMax + bonus) * 10) / 10],
    organicMatterEstimate,
    suggestedSoilType,
  };
}
