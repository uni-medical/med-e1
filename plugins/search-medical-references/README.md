# search-medical-references

The `search_medical_references` tool of [med-e1](../../README.md): search the offline full-text index of the installed medical reference sources.

| | |
|---|---|
| Kind | tool |
| Tool | `search_medical_references` |
| Needs | `medref`, source plugins (any of the 67 index sources) |
| Code | `index.js` (the tool and the text the model reads), `server/search_medical_references.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Search authoritative medical reference text offline: the full StatPearls textbook (9,654 chapters, searchable by content), Harrison's Principles of Internal Medicine, MedlinePlus health topics, ICD-10-CM codes, Human Phenotype Ontology and Orphanet rare diseases, DrugBank pharmacology, FDA DailyMed labels, the AAN, AHA/ACC, ACOG (obstetrics and gynecology), ESC (European cardiology), ACG/AASLD (gastroenterology and hepatology), ASH (hematology), AAOS (orthopaedics and the appropriate use criteria), ATS and CHEST (pulmonary), ACR rheumatology, AAP, AUA, Endocrine Society, ESE, the American Psychiatric Association practice guidelines, the AAO-HNS otolaryngology clinical practice guidelines, the AAO ophthalmology Preferred Practice Patterns, the AAD dermatology clinical guidelines and the ACEP emergency medicine clinical policies, the ADA Standards of Care and ATA/AACE endocrine guidelines, KDIGO, NCCN oncology, IDSA infection and the CDC STI treatment guidelines, CDC-TB and Joint Commission guideline libraries, the ACR Appropriateness Criteria imaging ratings, CDC U.S. MEC contraception guidance and USPSTF prevention recommendations, DSM-5-TR, the AMA Code of Medical Ethics, ACGME program requirements, MDCalc diagnostic criteria and the definitions of 882 scores (the arithmetic is the separate `medical_calculator` tool; there is no `clinical_calculator` tool), the Merck Manual Professional Version (topics, tables and clinical calculators across every specialty), and the textbooks: Robbins pathology, Goodman & Gilman and Katzung pharmacology, Guyton and Hall physiology, Jawetz medical microbiology, Moore anatomy, Langman embryology, Gordis epidemiology, Williams gynecology, Nelson pediatrics, Adams and Victor neurology, Braunwald heart disease, Campbell's Operative Orthopaedics, Campbell Walsh Wein urology, Neligan plastic and reconstructive surgery, Foundations of Osteopathic Medicine, Savarese OMT Review, PathologyOutlines pathology chapters, the ASTRO radiation-oncology guidelines, the Cochrane Database of Systematic Reviews (7,648 current systematic reviews, each with its abstract, plain-language summary and background), the NIH ODS dietary supplement fact sheets (vitamins, minerals, botanicals and other supplements, health-professional and consumer pages with their own Updated dates), the FSMB medical-regulation policies, and the published clinical criteria and definitions (Beers 2023, STOPP/START v3, NEWS2, Sepsis-3, Surviving Sepsis Campaign 2026, Duke-ISCVID 2023, Jones 2015, Berlin 2012, the Fourth Universal Definition of MI, the WHO Essential Medicines List). Use a textbook for the mechanism, definition, normal value, morphology or basic-science fact a basic-science or mechanism item asks. A StatPearls hit is the review chapter an examination item follows. Returns snippets with the source, its version/date and licence, the document id and the headings that matched for get_reference. Use it to check the fact a clinical decision turns on (diagnostic criteria, first-line management, a drug fact, a physiological mechanism) and to find the document to read. It does not answer questions. PubMed and PMC are live: call pubmed_search for literature, not this tool. A source id the index does not hold (for example `utd`/`uptodate`, which is its own plugin) does not fail the call: the query is searched over every indexed source and the answer says which source was not searched. Omit the query to list the indexed sources.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "clinical terms, space-separated (ANDed); quote a phrase with double quotes. Never paste the task question. Omit to list the sources."
    },
    "source": {
      "type": "string",
      "description": "optional source id (or comma-separated ids): statpearls, harrison, merck, medlineplus, icd10 (also resolves a diagnosis name to the ICD-10-CM code a record code filter takes), hpo, orphanet, drugbank, dailymed, acc, aha, aan, adams, acog, esc, acr, acr-ac, aap, aua, endocrine, ese, apa, ada, kdigo, nccn, idsa, cdc-sti, cdc-tb, cdc-mec, joint-commission, uspstf, dsm5, ama-ethics, acgme, aspen, mdcalc, guyton, jawetz, robbins, goodman, katzung, moore, langman, gordis, williams-gyn, williams-hem, acg, ash, aaos, ats-chest, aao-hns, aao-ppp, aad, acep, nelson, braunwald, campbell-ortho, campbell-walsh, neligan, foundations-omt, savarese, pathologyoutlines, astro, cochrane, fsmb, criteria, ods. Use acr-ac for an imaging-appropriateness decision (which study, initial imaging, next imaging test); its hits are ACR topics whose sections are clinical variants with the 1-9 ratings. Use acog for an obstetric or gynecologic decision (contraception, bleeding, pregnancy, delivery, gynecologic oncology, menopause); esc for a cardiology decision, especially where the European guideline differs from the US one; cdc-sti for a sexually transmitted infection (diagnosis, treatment, partner management); braunwald for cardiovascular physiology or mechanism, adams for a neurologic diagnosis, anatomic localization or the mechanism of a neurologic sign (with aan for the neurology guideline recommendation); pathologyoutlines for a histologic or morphologic fact; savarese for osteopathic examination and technique detail and for its own charts of the Chapman (anterior and posterior) points and the viscerosomatic spinal levels, one organ a row; apa for a psychiatric diagnosis, treatment or risk decision (including the APA practice guideline statements); ada for a diabetes, thyroid, obesity, dyslipidemia or other endocrine decision (the ADA Standards of Care 2026, ATA and AACE guidelines); williams-hem for a hematology fact (anemia, hemostasis, leukemia, lymphoma, transfusion); acg for a gastroenterology or hepatology decision (reflux, Barrett esophagus, inflammatory bowel disease, colorectal screening, pancreatitis, viral hepatitis, MASLD, cirrhosis and its complications) — the ACG/AASLD guideline is the society standard there; ash for a hematology management decision (VTE prophylaxis and treatment, ITP, sickle cell disease, von Willebrand disease, acute leukaemia, amyloidosis, iron deficiency) — the ASH guideline states the recommendation and its strength; aaos for a musculoskeletal decision (fracture, joint, tendon or ligament injury, arthroplasty, compartment syndrome, orthopaedic oncology) — its clinical practice guidelines and appropriate use criteria state the current recommendation, its strength and the rated appropriateness of the imaging or treatment options; ats-chest for a pulmonary decision (asthma, COPD, chronic cough, bronchiectasis, interstitial lung disease, sarcoidosis, pulmonary embolism, pulmonary hypertension, sleep apnea, mechanical ventilation and ARDS, lung cancer screening, pleural disease) — the ATS and CHEST guidelines state the recommendation and its strength; aao-hns for an ear, nose, throat, hearing, voice or balance decision (sinusitis, otitis media and externa, tympanostomy tubes, tonsillectomy, hearing loss, tinnitus, vertigo, epistaxis, hoarseness, allergic rhinitis, neck mass) — the AAO-HNS clinical practice guideline states the recommendation; aao-ppp for an eye decision (glaucoma, cataract, macular degeneration, diabetic retinopathy, retinal vascular occlusion, retinal detachment and macular hole, strabismus and amblyopia, keratitis, conjunctivitis, dry eye, refractive error) — the AAO Preferred Practice Pattern is the ophthalmology standard; aad for a dermatology decision (acne, atopic dermatitis, psoriasis, basal cell and cutaneous squamous cell carcinoma, melanoma, actinic keratosis, hidradenitis suppurativa) — the AAD guideline is the dermatology standard; acep for an emergency-department decision (head injury, thoracic aortic dissection, venous thromboembolism, stroke and thrombolysis, seizures, procedural sedation, blunt trauma, poisoning, sepsis, early pregnancy) — the ACEP clinical policy states the recommendation and its evidence level; neligan for a plastic, reconstructive, hand or burn-surgery fact or technique (skin grafts and flaps, breast reconstruction, body contouring, craniofacial surgery, wound healing). Use cochrane for the evidence behind a treatment, prevention or test question: its documents are systematic reviews and their abstracts state the question, the main result and the authors' conclusion. Use criteria for a named clinical criterion or definition (read the criterion's own text before applying a threshold), including the Surviving Sepsis Campaign 2026 guideline beside Sepsis-3. Use ods for a vitamin, mineral, botanical or other dietary supplement (its health-professional and consumer fact sheets state the evidence, the amounts and the interactions; use it when a supplement has no drug monograph or label). Use merck for a general clinical topic (any specialty), an expected value or staging in its tables, or a prediction model in its calculators; ama-ethics for a professionalism, consent, confidentiality or communication item; acgme for resident duty hours and moonlighting. For a basic-science fact use the textbook: robbins (pathology, morphology, disease mechanism), goodman or katzung (pharmacology, drug mechanism and class), guyton (physiology), jawetz (microbiology), moore (anatomy), langman (embryology), gordis (epidemiology, study design, screening, biostatistics). For a clinical topic without a guideline use williams-gyn (gynecology), nelson (pediatrics), campbell-ortho (orthopaedics), campbell-walsh (urology), foundations-omt (osteopathic model and technique), astro (radiation oncology), fsmb (medical regulation, licensure, discipline)."
    },
    "kind": {
      "type": "string",
      "description": "optional document kind: topic, table, code, phenotype, disease, drug, drug_label, fact_sheet, guideline, review, pathway, policy, textbook, standard, calculator"
    },
    "limit": {
      "type": "number",
      "description": "number of documents (1-25, default 8)"
    }
  }
}
```

## Data

For indexed documents, download the Hugging Face blob linked on each selected source page,
for example [`medlineplus`](../medlineplus/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/search-medical-references'
```

This adds only `search-medical-references`. Check [Dependencies](https://uni-medical.github.io/med-e1/#search-medical-references.dependencies) for the services and tools it uses.
