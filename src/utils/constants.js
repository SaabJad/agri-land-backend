// Soil type vocabulary offered at onboarding (Soil.jsx) — shared with any other soil dropdown
// (e.g. Settings' farm editor) so they stay in sync.
export const SOIL_TYPES = ['Clay loam', 'Sandy loam', 'Silty clay', 'Loamy sand'];

// The backend stores soil type as an uppercase, underscore-joined string (e.g. "SANDY_LOAM"),
// but SOIL_TYPES' own display values only capitalize the first word ("Sandy loam"). Comparing a
// raw backend value directly against SOIL_TYPES would never match, silently leaving edit-form
// dropdowns on their default option instead of the farm's actual saved soil type. Normalize both
// sides before comparing.
function normalizeSoilKey(s) {
  return (s || '').toUpperCase().replace(/[\s_]+/g, '_');
}

export function matchSoilType(rawType) {
  const key = normalizeSoilKey(rawType);
  return SOIL_TYPES.find(t => normalizeSoilKey(t) === key) || SOIL_TYPES[0];
}
