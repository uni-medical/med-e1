#!/usr/bin/python3
"""Formula library behind the medref `medical_calculator` tool.

Every entry states its formula, the inputs it takes and the publication it comes from.  The
library is data plus small pure functions, so it can be extended without changing the server or
the tool: add an entry to FORMULAS.  A result is always returned with the formula text and the
source, so a session can see what was computed and where the definition comes from.

Only arithmetic and published score definitions are here.  No formula is a diagnosis: the
interpretation lines say what the number is, and point to the guideline for the decision.
"""
from __future__ import annotations

import json
import math
import re

FORMULAS: dict[str, dict] = {}


def formula(fid: str, title: str, inputs: dict[str, str], text: str, source: str,
            compute, interpret=None) -> None:
    FORMULAS[fid] = {'id': fid, 'title': title, 'inputs': inputs, 'formula': text,
                     'source': source, 'compute': compute, 'interpret': interpret}


def _num(inputs: dict, key: str) -> float:
    if key not in inputs:
        raise ValueError(f'missing input `{key}`')
    raw = inputs[key]
    try:
        v = float(raw)
    except (TypeError, ValueError):
        # A model often sends the value with its unit ("8 mmol/L", "4.5 mg/dL", "<1.0").
        # The number is what the formula computes on, and the unit is not a second input;
        # take the first signed decimal number and keep the unit in the echoed inputs.
        m = re.search(r'[-+]?\d+(?:\.\d+)?', str(raw or ''))
        if not m:
            raise ValueError(f'input `{key}` is not a number: {inputs[key]!r}')
        v = float(m.group(0))
    if not math.isfinite(v):
        raise ValueError(f'input `{key}` is not finite')
    return v


def _opt(inputs: dict, key: str, default: float) -> float:
    return _num(inputs, key) if key in inputs and inputs[key] not in (None, '') else default


def _yn(inputs: dict, key: str) -> int:
    v = inputs.get(key)
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return 1 if v else 0
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ('1', 'yes', 'y', 'true', 'present', 'positive', 'female', 'f', 'woman', 'women', 'male', 'm', 'man', 'men'):
            return 0 if t in ('male', 'm', 'man', 'men') else 1
        return 0
    return 0


# Shared by more than one formula.
def _scr_mg_dl(i) -> float:
    """Serum creatinine in mg/dL from either unit, with a message that names both units.

    The formula declares creatinine_mg_dl only, so when neither key is present the old message
    named the alternate branch's key (creatinine_umol_l) and a session read it as a second,
    undeclared input.  Say both units once, with the conversion.
    """
    if 'creatinine_mg_dl' in i:
        return _num(i, 'creatinine_mg_dl')
    if 'creatinine_umol_l' in i:
        return _num(i, 'creatinine_umol_l') / 88.4
    raise ValueError('missing input: send creatinine_mg_dl (mg/dL) or creatinine_umol_l '
                     '(micromol/L; 1 mg/dL = 88.4 micromol/L)')


# ------------------------------------------------------------------ the formulas, in registration order
# Each formula is a directory of its own (formulas/<name>/<id>.py with its README.md).  They are executed here, in
# this module's namespace and in this order, so FORMULAS lists them as the catalogue always has.
ORDER = [
    'bmi',
    'bsa-mosteller',
    'bsa-dubois',
    'ideal-body-weight',
    'egfr-ckd-epi-2021',
    'cockcroft-gault',
    'anion-gap',
    'corrected-sodium',
    'serum-osmolality',
    'osmolal-gap',
    'aa-gradient',
    'fena',
    'feurea',
    'winters-formula',
    'hba1c-eag',
    'ldl-friedewald',
    'mean-arterial-pressure',
    'cha2ds2-vasc',
    'has-bled',
    'curb65',
    'qsofa',
    'wells-dvt',
    'wells-pe',
    'child-pugh',
    'gcs',
    'test-performance',
    'treatment-effect',
    'meld-na',
    'corrected-calcium',
    'bun-creatinine-ratio',
    'anc',
    'fib4',
    'free-water-deficit',
    'transferrin-saturation',
    'qtc',
    'perc',
    'heart',
    'aims65',
    'alvarado',
    'audit-c',
    'cage',
    'lights-criteria'
]


def _load_formulas() -> None:
    from pathlib import Path
    here = Path(__file__).resolve().parent
    for name in ORDER:
        path = here / name / (name.replace('-', '_') + '.py')
        exec(compile(path.read_text(), str(path), 'exec'), globals())


_load_formulas()

# ------------------------------------------------------------------ dispatch
# The model-facing menu, the argument names it tends to send, and the way it names a formula
# all differ from the library's own ids.  These maps make the tool accept the common forms
# instead of failing a call the model cannot see how to fix.
FORMULA_ALIASES = {
    'curb': 'curb65', 'curb65': 'curb65',
    'egfr': 'egfr_ckd_epi_2021', 'ckdepi': 'egfr_ckd_epi_2021',
    'ckdepi2021': 'egfr_ckd_epi_2021', 'gfr': 'egfr_ckd_epi_2021',
    'cockcroftgault': 'cockcroft_gault', 'cockcroft': 'cockcroft_gault', 'cg': 'cockcroft_gault',
    'friedewald': 'ldl_friedewald', 'friedewaldldl': 'ldl_friedewald', 'ldl': 'ldl_friedewald',
    'ldlcholesterol': 'ldl_friedewald',
    'cha2ds2vasc': 'cha2ds2_vasc', 'chadsvasc': 'cha2ds2_vasc', 'hasbled': 'has_bled',
    'wells': 'wells_dvt', 'wellsdvt': 'wells_dvt', 'wellspe': 'wells_pe',
    'childpugh': 'child_pugh', 'qsofa': 'qsofa', 'gcs': 'gcs',
    'winters': 'winters_formula', 'wintersformula': 'winters_formula',
    'aagradient': 'aa_gradient', 'aa': 'aa_gradient', 'fena': 'fena', 'feurea': 'feurea',
    'map': 'mean_arterial_pressure', 'meanarterialpressure': 'mean_arterial_pressure',
    'aniongap': 'anion_gap', 'serumosmolality': 'serum_osmolality', 'osmolality': 'serum_osmolality',
    'osmolalgap': 'osmolal_gap', 'hba1c': 'hba1c_eag', 'eag': 'hba1c_eag',
    'ibw': 'ideal_body_weight', 'idealbodyweight': 'ideal_body_weight',
    'bmi': 'bmi', 'bsa': 'bsa_mosteller', 'bsamosteller': 'bsa_mosteller',
    'testperformance': 'test_performance', 'treatmenteffect': 'treatment_effect',
    'correctedsodium': 'corrected_sodium', 'curb65score': 'curb65',
    'testperformance2x2table': 'test_performance', '2x2table': 'test_performance',
    '2x2': 'test_performance', 'sensitivityspecificity': 'test_performance',
    'diagnostictest': 'test_performance', 'diagnostictestperformance': 'test_performance',
    'ppvnpv': 'test_performance', 'likelihoodratio': 'test_performance',
    # A model asked for one measure of a 2x2 table rather than the formula's name; the one
    # computed document reports every measure, so route the measure's own name to it.
    'sensitivity': 'test_performance', 'specificity': 'test_performance',
    'ppv': 'test_performance', 'npv': 'test_performance',
    'positivepredictivevalue': 'test_performance', 'negativepredictivevalue': 'test_performance',
    'diagnosticaccuracy': 'test_performance', 'accuracy': 'test_performance',
    'falsepositiverate': 'test_performance', 'falsenegativerate': 'test_performance',
    'effectsize': 'treatment_effect', 'nnt': 'treatment_effect', 'relativerisk': 'treatment_effect',
    'correctedqt': 'qtc', 'correctedqtinterval': 'qtc', 'qt': 'qtc', 'qtcinterval': 'qtc',
    'bazett': 'qtc', 'fridericia': 'qtc',
    'percr': 'perc', 'percrule': 'perc', 'pulmonaryembolismruleout': 'perc',
    'heartscore': 'heart', 'hear': 'heart',
    'aims': 'aims65', 'aims65score': 'aims65',
    'alvaradoscore': 'alvarado', 'appendicitisscore': 'alvarado',
    'auditc': 'audit_c', 'audit': 'audit_c', 'alcoholaudit': 'audit_c',
    'cagequestionnaire': 'cage',
    'lights': 'lights_criteria', 'lightscriteria': 'lights_criteria',
    'pleuralfluid': 'lights_criteria', 'exudate': 'lights_criteria',
}

INPUT_SYNONYMS = {
    'age': 'age_years', 'ageyears': 'age_years', 'years': 'age_years', 'ageyrs': 'age_years',
    'sbp': 'systolic_bp', 'systolic': 'systolic_bp', 'systolicbp': 'systolic_bp',
    'systolicbloodpressure': 'systolic_bp',
    'dbp': 'diastolic_bp', 'diastolic': 'diastolic_bp', 'diastolicbp': 'diastolic_bp',
    'scr': 'creatinine_mg_dl', 'creatinine': 'creatinine_mg_dl', 'creat': 'creatinine_mg_dl',
    'creatininelevel': 'creatinine_mg_dl', 'serumcreatinine': 'creatinine_mg_dl',
    'serumcreat': 'creatinine_mg_dl', 'creatinineumol': 'creatinine_umol_l',
    'creatinineumoll': 'creatinine_umol_l',
    # A value sent with its unit in the key ("scr_mg_dl", "creatinine_umol_l") is the same
    # input: without this, a session that sends scr_mg_dl is asked for the other branch's key.
    # The unit suffix is part of the name, not a different measure.
    'scrmgdl': 'creatinine_mg_dl', 'creatininemgdl': 'creatinine_mg_dl',
    'scrlevelmgdl': 'creatinine_mg_dl', 'creatinineumol_l': 'creatinine_umol_l',
    'scrumoll': 'creatinine_umol_l', 'scr_umol_l': 'creatinine_umol_l',
    'serumcreatinineumoll': 'creatinine_umol_l', 'creatinineumolperl': 'creatinine_umol_l',
    'tp': 'true_positive', 'truepositive': 'true_positive', 'truepositives': 'true_positive',
    'fp': 'false_positive', 'falsepositive': 'false_positive', 'falsepositives': 'false_positive',
    'fn': 'false_negative', 'falsenegative': 'false_negative', 'falsenegatives': 'false_negative',
    'tn': 'true_negative', 'truenegative': 'true_negative', 'truenegatives': 'true_negative',
    'height': 'height_cm', 'weight': 'weight_kg',
    'glucose': 'glucose_mg_dl', 'glucoselevel': 'glucose_mg_dl',
    'na': 'sodium', 'cl': 'chloride', 'hco3': 'bicarbonate', 'bicarb': 'bicarbonate',
    'bun': 'bun_mg_dl', 'bunmgdl': 'bun_mg_dl', 'bunlevel': 'bun_mg_dl',
    'hba1c': 'hba1c_percent', 'a1c': 'hba1c_percent',
    'tg': 'triglycerides', 'tc': 'total_cholesterol', 'chol': 'total_cholesterol',
    'platelets': 'platelets_k_ul', 'plateletcount': 'platelets_k_ul',
    'ast': 'ast_u_l', 'alt': 'alt_u_l', 'inr': 'inr',
    'sex': 'female', 'isFemale': 'female', 'isfemale': 'female',
    'male': 'male', 'confused': 'confusion', 'confusionpresent': 'confusion',
    'urea': 'urea_mmol_l', 'bunmmol': 'urea_mmol_l', 'rr': 'respiratory_rate',
    'respiratoryrate': 'respiratory_rate', 'resprate': 'respiratory_rate',
    'respirationrate': 'respiratory_rate', 'breathspermin': 'respiratory_rate',
    'breathsperminute': 'respiratory_rate', 'breathingrate': 'respiratory_rate',
    'temperature': 'temperature_c',
    'systolicpressure': 'systolic_bp', 'diastolicpressure': 'diastolic_bp',
    'qt': 'qt_ms', 'qtinterval': 'qt_ms', 'qtc': 'qt_ms',
    'hr': 'heart_rate', 'heartrate': 'heart_rate', 'pulse': 'heart_rate',
    'spo2': 'oxygen_saturation', 'o2sat': 'oxygen_saturation', 'oxygensaturation': 'oxygen_saturation',
    'sat': 'oxygen_saturation',
    'albumin': 'albumin_g_dl', 'serumalbumin': 'albumin_g_dl',
    'pleuralprotein': 'pleural_protein_g_dl', 'serumprotein': 'serum_protein_g_dl',
    'pleuralldh': 'pleural_ldh_u_l', 'serumldh': 'serum_ldh_u_l',
    'ldhupperlimit': 'upper_limit_ldh_u_l', 'ulnldh': 'upper_limit_ldh_u_l',
    'pao2': 'pao2_mmhg', 'pa_o2': 'pao2_mmhg', 'arterialpo2': 'pao2_mmhg',
    'pao2mmhg': 'pao2_mmhg', 'pao2mm': 'pao2_mmhg',
    'paco2': 'paco2_mmhg', 'pa_co2': 'paco2_mmhg', 'arterialpco2': 'paco2_mmhg',
    'paco2mmhg': 'paco2_mmhg',
    'pio2': 'pio2_mmhg', 'pi_o2': 'pio2_mmhg', 'inspiredpo2': 'pio2_mmhg',
    'pio2mmhg': 'pio2_mmhg', 'inspiredo2tension': 'pio2_mmhg',
    'r': 'respiratory_exchange_ratio', 'rer': 'respiratory_exchange_ratio',
    'rq': 'respiratory_exchange_ratio',
    'history': 'history_score', 'ecg': 'ecg_score', 'troponin': 'troponin_score',
    'riskfactors': 'risk_factors', 'riskfactornumber': 'risk_factors',
    'o2satpercent': 'oxygen_saturation', 'oxygen': 'oxygen_saturation',
}


def _key(s: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', str(s or '').lower())


def resolve_formula(fid: str) -> str:
    """The library id for an id, a title or a common short name; unambiguous prefix accepted."""
    raw = str(fid or '').strip()
    if raw in FORMULAS:
        return raw
    key = _key(raw)
    if not key:
        raise ValueError('give a formula id; call medical_calculator with no formula to list them')
    if key in FORMULA_ALIASES and FORMULA_ALIASES[key] in FORMULAS:
        return FORMULA_ALIASES[key]
    for fid2 in FORMULAS:
        if _key(fid2) == key:
            return fid2
    for fid2, f in FORMULAS.items():
        if _key(f['title']) == key:
            return fid2
    pref = [fid2 for fid2 in FORMULAS if _key(fid2).startswith(key)]
    if len(pref) == 1:
        return pref[0]
    pref = [fid2 for fid2, f in FORMULAS.items() if key in _key(f['title'])]
    if len(pref) == 1:
        return pref[0]
    # The model may name the measure by its words ("test performance 2x2 table").  Accept the
    # formula whose id and title contain every word it sent, when exactly one does.  The words
    # that name the *form* rather than the measure ("score", "criteria", "rule") are dropped: a
    # request for "Wells criteria PE" otherwise matched neither Wells formula, fell through to the
    # MDCalc fallback and returned the DVT page for a PE question.
    generic = {'score', 'scores', 'criteria', 'criterion', 'rule', 'rules', 'index', 'scale',
               'classification', 'calculator', 'for', 'and', 'the'}
    words = [t for t in re.split(r'[^a-z0-9]+', raw.lower())
             if len(t) > 1 and t not in generic]
    if len(words) > 1:
        def _has_all(f: dict) -> bool:
            blob = _key(f['id']) + ' ' + _key(f['title'])
            return all(w in blob for w in words)
        cands = [fid2 for fid2, f in FORMULAS.items() if _has_all(f)]
        if len(cands) == 1:
            return cands[0]
    # a misspelt id the model could not check ("cockscoft-gault"): accept a close one only
    import difflib
    close = difflib.get_close_matches(key, [_key(f) for f in FORMULAS], n=1, cutoff=0.82)
    if close:
        for fid2 in FORMULAS:
            if _key(fid2) == close[0]:
                return fid2
    raise ValueError(f'unknown formula `{fid}`; call medical_calculator with no formula to list them')


# The unit a model appends to an input name is not a different measure: "bicarbonate_meq_l"
# and "platelets_k_ul" are the formula's "bicarbonate" and "platelets".  Without this, a session
# is told an input is missing while it has sent it under the unit-suffixed name.
_UNIT_TAIL = re.compile(
    r'(?:^|[_\s-])(?:meq|mmol|umol|nmol|mol|mg|mcg|ug|iu|ku|ml|dl|cl|ul|mmhg|mm_hg|cm|kg|ms|'
    r'min|mins|hr|hrs|percent|pct|per|year|years|yrs?|day|days|sec|secs|[gluhsd])$', re.I)


def _unit_stripped(raw: str) -> list[str]:
    """The names left after stripping trailing unit suffixes, longest first."""
    out: list[str] = []
    cur = str(raw or '').strip()
    while True:
        nxt = _UNIT_TAIL.sub('', cur).strip(' _-')
        if not nxt or nxt == cur:
            break
        out.append(nxt)
        cur = nxt
    return out


def _canonical_input(key: str, declared: dict | None) -> str:
    """The library's name for an input a model sent, with its unit suffix and case folded in."""
    raw = str(key or '').strip()
    for cand in [raw] + _unit_stripped(raw):
        kk = _key(cand)
        # A model's key can carry a digit for a letter ('pa02' for PaO2, 'pacox' for PaCO2):
        # a bare unknown name then reads as a missing input although the value was sent.
        for variant in (kk, kk.replace('0', 'o'), kk.replace('1', 'l'),
                        kk.replace('0', 'o').replace('1', 'l')):
            if variant in INPUT_SYNONYMS:
                return INPUT_SYNONYMS[variant]
            if declared:
                for name in declared:
                    if _key(name) == variant:
                        return name
    # A near miss the substitutions do not cover ('pacox' for paco2): accept the one close
    # declared/synonym name, never a guess between two.
    import difflib
    known = {}
    for syn, target in INPUT_SYNONYMS.items():
        known[syn] = target
    if declared:
        for name in declared:
            known[_key(name)] = name
    close = difflib.get_close_matches(_key(raw), list(known), n=2, cutoff=0.8)
    if len(close) == 1:
        return known[close[0]]
    return key


def normalise_inputs(inputs, declared: dict | None = None) -> dict:
    """The inputs as an object with the library's names.

    A model sometimes sends the nested object as a JSON string; both forms are accepted.  The
    common alternate names (age, sbp, scr, ...) are mapped to the library's names, and the unit
    suffix a model appends ("bicarbonate_meq_l", "platelets_k_ul") is stripped before the name is
    matched, including against the formula's own declared inputs.
    """
    if inputs is None or inputs == '':
        return {}
    if isinstance(inputs, str):
        try:
            inputs = json.loads(inputs)
        except json.JSONDecodeError as e:
            raise ValueError(f'inputs is a string but not JSON ({e}); pass an object, e.g. {{"age_years":70}}')
    if not isinstance(inputs, dict):
        raise ValueError('inputs must be a JSON object of named inputs, e.g. {"age_years":70,"female":0}')
    out: dict = {}
    for k, v in inputs.items():
        # A model that has no value for an input sometimes sends it as null rather than leaving
        # it out.  A null is not a number and is not an answer: treat it as absent, so a formula
        # reports the one input it still needs instead of failing on the first null
        # (e.g. CURB-65 sent with urea_mmol_l and respiratory_rate null).
        if v is None or (isinstance(v, str) and not v.strip()):
            continue
        kk = _key(k)
        name = _canonical_input(k, declared)
        if name in ('female', 'male') and isinstance(v, str):
            # A model sends "M"/"F" or "male"/"female" where the formula declares a 0/1 flag.
            # Keep the meaning and store the boolean; echoing "female": "M" reads as female.
            v = v.strip().lower() in ('f', 'female', 'woman', 'girl', '1', 'true', 'yes', 'y')
            if name == 'male':
                name = 'female'
                v = not v
        out.setdefault(name, v)
    return out


def catalogue() -> list[dict]:
    return [{'formula': f['id'], 'title': f['title'], 'inputs': f['inputs'], 'source': f['source']}
            for f in FORMULAS.values()]


def compute(fid: str, inputs) -> dict:
    fid = resolve_formula(fid)
    f = FORMULAS[fid]
    inputs = normalise_inputs(inputs, f['inputs'])
    if not inputs and f['inputs']:
        # A session that names a formula and sends no values wants the formula and its inputs, not
        # a computed 0: describe it and ask for the values in the answer instead of an error
        # (an error for `anion_gap` called with no inputs would only cost the session a turn).
        return {'formula': fid, 'title': f['title'], 'formula_text': f['formula'],
                'source': f['source'], 'declared_inputs': f['inputs'],
                'note': 'No inputs were sent, so nothing was computed. Call again with the inputs '
                        'above as an object, e.g. ' + json.dumps({k: '<value>' for k in list(f['inputs'])[:3]})}
    try:
        out = f['compute'](inputs)
    except ValueError as e:
        accepted = ', '.join(f['inputs'])
        msg = str(e)
        hint = ''
        missing = re.search(r'missing input `([^`]+)`', msg)
        if missing:
            key = missing.group(1)
            alts = [a for a, target in INPUT_SYNONYMS.items() if target == key and a != key]
            if key == 'urea_mmol_l':
                hint = (' (send urea_mmol_l, or BUN as bun_mg_dl: urea mmol/L = BUN mg/dL / 2.8; '
                        'CURB-65 scores urea, not BUN)')
            elif key == 'bun_mg_dl':
                # `_curb` asks for BUN only after urea was absent; the CURB-65 declaration lists
                # urea_mmol_l, so name both units here or a session reads the error as asking for a
                # second, undeclared input.
                hint = (' (no urea was sent and CURB-65 scores urea: send urea_mmol_l, or BUN as '
                        'bun_mg_dl; urea mmol/L = BUN mg/dL / 2.8)')
            elif alts:
                hint = ' (also accepted: ' + ', '.join(alts[:6]) + ')'
        raise ValueError(f'{msg}{hint}. `{fid}` takes: {accepted}; '
                         f'you sent: {", ".join(inputs) or "nothing"}')
    res = {'formula': fid, 'title': f['title'], 'formula_text': f['formula'],
           'source': f['source'], 'inputs': inputs, 'results': out}
    if f['interpret']:
        try:
            res['interpretation'] = f['interpret'](out)
        except Exception:
            pass
    return res
