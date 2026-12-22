/**
 * medical-calculator: the `medical_calculator` tool of med-e1.
 *
 * Compute one of 42 published clinical formulas and scores, with the formula text and its source.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'medical-calculator'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function calcText(d) {
  if (d.not_computed) {
    const lines = [`${d.formula}: not one of the formulas this library computes. ` +
      'The published score/criteria from MDCalc are below; sum the points it lists and read its thresholds.']
    for (const doc of d.mdcalc || []) {
      lines.push('', `=== ${doc.title} [${doc.id}]`)
      if (doc.url) lines.push(`url: ${doc.url}`)
      for (const s of doc.sections || []) lines.push('', `## ${s.heading}`, s.text)
    }
    if (d.note) lines.push('', d.note)
    return lines.join('\n')
  }
  if (d.formulas) {
    const lines = ['Available formulas (pass inputs as an object; an object of these names):']
    for (const f of d.formulas) {
      const inputs = Object.entries(f.inputs || {}).map(([k, v]) => `${k} (${v})`).join(', ')
      lines.push(`- ${f.formula}: ${f.title} — inputs: ${inputs}`)
    }
    return lines.join('\n')
  }
  if (d.declared_inputs) {
    const inputs = Object.entries(d.declared_inputs).map(([k, v]) => `${k} (${v})`).join(', ')
    const lines = [`${d.title} (${d.formula})`, `inputs: ${inputs}`,
      `formula: ${d.formula_text}`, `source: ${d.source}`]
    if (d.note) lines.push('', d.note)
    return lines.join('\n')
  }
  const r = d.results || {}
  const lines = [`${d.title} (${d.formula})`,
    `inputs: ${JSON.stringify(d.inputs)}`,
    `results: ${JSON.stringify(r)}`,
    `formula: ${d.formula_text}`,
    `source: ${d.source}`]
  if (d.interpretation) lines.push(`interpretation: ${d.interpretation}`)
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'medical-calculator', path: fileURLToPath(new URL('./server/medical_calculator.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'medical_calculator',
    description: 'Compute a published clinical formula or score and return the result, the formula text and its ' +
      'source; when the name is not one of the computed formulas it returns the published criteria ' +
      '(the points and thresholds) for that score instead of an error — MDCalc\'s when MDCalc holds the ' +
      'score, otherwise the indexed clinical criteria and definitions (NEWS2, Beers, STOPP/START, ' +
      'Sepsis-3, and the rest). Computes: body size and renal ' +
      'function (BMI, BSA, ideal body weight, CKD-EPI 2021 eGFR, Cockcroft-Gault), ' +
      'electrolytes and acid-base (anion gap, corrected sodium, osmolality, osmolal gap, A-a gradient, FENa, ' +
      'FEUrea, Winter\'s formula), labs (HbA1c-eAG, Friedewald LDL, MAP, corrected calcium, transferrin saturation), ' +
      'liver and haematology (MELD-Na, FIB-4, BUN:creatinine ratio, ANC), fluids (free water deficit), ' +
      'scores (CHA2DS2-VASc, HAS-BLED, CURB-65, qSOFA, Wells DVT, Wells PE, Child-Pugh, GCS, corrected QT, ' +
      "PERC, HEART, AIMS65, Alvarado, AUDIT-C, CAGE, Light's criteria) and study measures (test " +
      'performance from a 2x2 table, effect size). Formula ids and common short names are accepted. A rule that ' +
      'is a disjunction (Light\'s criteria) answers from the criteria the inputs allow and asks only for what is ' +
      'still needed to exclude the alternative; its result names the criteria met. An item-based score ' +
      'whose case lacks an item (CURB-65 without urea or respiratory rate, qSOFA with only the respiratory rate) returns the points the case ' +
      'supports, the missing items and the range they could add, with the interpretation; the A-a gradient ' +
      'accepts FiO2 as a fraction or a percentage or the inspired O2 tension (PiO2) directly, takes the ' +
      'respiratory exchange ratio R, and, with no PaCO2 sent, computes at the normal 40 mm Hg and says so. Call with no ' +
      'formula to list the computed ones; call with a formula and no inputs to read its formula text, its inputs and ' +
      'its source without computing anything; a score outside that list (an ACR/EULAR criterion, a decision rule) ' +
      'returns its MDCalc criteria and points, or the indexed published criterion when MDCalc does not hold it.',
    parameters: {
      formula: { type: 'string', description: 'formula id or common name (e.g. curb65, CURB-65, egfr, cockcroft-gault); omit to list all' },
      inputs: { type: 'json', description: 'object of named inputs, e.g. {"age_years":72,"confusion":0,"respiratory_rate":32,"systolic_bp":112,"diastolic_bp":68,"bun_mg_dl":28}. Pass an object, not a string; the common short names (age, sbp, scr) are mapped, and an input name may carry its unit (bicarbonate_meq_l, platelets_k_ul, age_year) or a value may be text with its unit ("8 mmol/L"). Omit unknown inputs or pass null. Missing required inputs are listed in the error. CURB-65 can return a score range with missing items. Supply urea in mmol/L as urea_mmol_l or blood urea nitrogen in mg/dL as bun_mg_dl.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      if (!args.formula) {
        return calcText(await call('/catalogue', {}, exec))
      }
      return calcText(await call('/calculate', { formula: args.formula, inputs: args.inputs || {} }, exec))
    },
  }))
}
