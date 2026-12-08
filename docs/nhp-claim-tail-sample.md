# NHP claim filter: random sample from the tail

The tail is every Purpose or Risk sentence whose normalised form is **not** among the 300 most frequent of its kind in
[nhp-claim-candidates.md](nhp-claim-candidates.md). 50 Purpose and 50 Risk sentences drawn uniformly from the tail's
sentences (so a wording is drawn in proportion to how often it occurs), seed `20261125`, by
[`nhp-claim-tail-sample.py`](nhp-claim-tail-sample.py).

Labelled by Claude, 2026-11-25, with the codes and rules of the candidates checklist; to be reviewed. `xN` is how often
that normalised sentence occurs in the whole release.

## Result

| | sample | keep | drop | ⚑ |
|---|---|---|---|---|
| Purpose | 50 | 44 | 2 (4%) | 4: 3 `vague`, 1 `French` |
| Risk | 50 | 38 | 10 (20%) | 2: 1 `French`, 1 `split` (kept) |

Every Risk drop is one of the checklist's own groups (symptoms persist, eye contact, children, seals, poison control)
in a wording the checklist misses: a variant, or a word broken by a space (`reac h`, `pri or`) that the normaliser,
which only joins line breaks, does not repair.


## Purpose

tail 86,037 of 212,258 sentences.

| id | product | section | xN | sentence | verdict |
|---|---|---|---|---|---|
| P01 | DSP001086 | - | x1 | Source of essential amino acids, which are involved in protein synthesis and help decrease exercise-induced muscle breakdown. | keep |
| P02 | DSP031301 | - | x1 | It provides relief to symptoms such as: premature greying of the hair, dizziness, tinnitus and soreness and weakness of the lower back and knees. | keep |
| P03 | DSP049574 | - | x1 | Used for swollen painful hemorrhoids due to blood-heat. | keep |
| P04 | DSP061512 | - | x53 | Source of electrolytes. | ⚑ vague |
| P05 | DSP024119 | - | x1 | Protege contre la deterioration du cartilage. | ⚑ French |
| P06 | DSP004050 | - | x8 | Traditionally used to relieve stomach complaints such as nausea, cramping and flatulence. | keep |
| P07 | DSP056825 | - | x6 | Caffeine is used (temporarily) as a m ild diuretic. | keep |
| P08 | DSP042488 | - | x2 | U. tomentosa is used in Herbal Medicine to help relieve symptoms associated with osteoarthritis. | keep |
| P09 | DSP018149 | - | x83 | Used in Herbal Medicine as a nutritive tonic. | keep |
| P10 | DSP052567 | - | x1 | Helps to relieve bone and joint pain. | keep |
| P11 | DSP012887 | - | x40 | Increases [body/muscle/lean] [mass/size] when used in conjunction with a resistance training regimen. | keep |
| P12 | DSP029837 | - | x35 | Iron helps to form red blood cells and helps in their proper function. | keep |
| P13 | DSP068059 | - | x47 | Protease helps digest proteins. | keep |
| P14 | DSP049557 | - | x1 | Helps normal growth and development and helps prevent niacin deficiency. | keep |
| P15 | DSP006073 | - | x1 | With daily use, provides ongoing relief of Irritable Bowel Syndrom (IBS) symptoms such as abdominal discomfort, gas, a nd bloating. | keep |
| P16 | DSP066699 | - | x29 | Helps to maintain healthy hair, nails and/or skin. | keep |
| P17 | DSP069065 | - | x37 | Provides antioxidant for the maintenance of good health. | ⚑ vague |
| P18 | DSP031014 | - | x2 | For temporary relief from arthritis and painful neuralgia. | keep |
| P19 | DSP069507 | - | x1 | Helps to reduce symptoms of allergic rhinitis such as nasal discharge, sneezing, nasal congestion and itching. | keep |
| P20 | DSP004782 | - | x44 | Used in Traditional Chinese Medicine (TCM) to strengthen the body and tonify qi. | keep |
| P21 | DSP002822 | - | x41 | Used in Aromatherapy to he lp relieve joint and muscle pain associated with sprains, strains or rheumatoid arthritis. | keep |
| P22 | DSP067411 | - | x3 | Helps to assist in muscle cell repair after excercise. | keep |
| P23 | DSP028491 | - | x1 | Traditional Chinese medicine to calm the nerves, for palpitation, insomnia, eye films and hard to heal sores. | keep |
| P24 | DSP071303 | - | x42 | Used in Traditional Chinese Medicine (TCM) to reinforce qi, benefit the spleen and lung, relieve symptoms of thirst due to impairment of body fluids and internal heat. | keep |
| P25 | DSP062147 | - | x10 | An antioxidant formula providing cellular protection from harmful free radicals. | keep |
| P26 | DSP017722 | - | x18 | Helps reduce the symptoms of stress, such as fatigue, sleeplessness, irritability, and inability to concentrate. | keep |
| P27 | DSP067685 | - | x38 | Helps relieve symptoms of bone and joint pain. | keep |
| P28 | DSP008776 | - | x1 | (Traditionally) used in Herbal Medicine to help ease nervous tension (calminative). | keep |
| P29 | DSP023739 | - | x3 | To temporarily reduce aches and pain. | keep |
| P30 | DSP027495 | - | x7 | Traditionally used (in Western herbalism) to relieve digestive upsets/disturbances including flatulence, dyspepsia, spasm indigestion and naus ea. | keep |
| P31 | DSP047650 | - | x2 | Mullein has been used in traditional Western herbalism for earaches. | keep |
| P32 | DSP032656 | - | x2 | For adults & children over 2 years old. | drop · scope, not a purpose |
| P33 | DSP023770 | - | x3 | Traditionally used in Ayurvedic medicine as a laxative and tonic for the digestive tract. | keep |
| P34 | DSP038538 | - | x3 | Visibly reduce redness and pimple size in 12 hours. | keep |
| P35 | DSP038620 | - | x5 | Fights cavities/caries. | keep |
| P36 | DSP026563 | - | x1 | Supports muscle function. | keep |
| P37 | DSP064807 | - | x38 | Helps to reduce the risk of antibiotic-associated diarrhoea. | keep |
| P38 | DSP032732 | - | x79 | Provides live microorganisms that form part of a natural healthy gut flora. | keep |
| P39 | DSP002243 | - | x8 | Organotherapy & homeopathic preparation | drop · R4c |
| P40 | DSP032424 | - | x2 | Provides antioxidant effects for the maintenance of good health. | ⚑ vague |
| P41 | DSP069641 | - | x1 | Effective relief of cough and congestion due to cold, minor bronchial irritations, laryngitis, hoarseness, croupy cough, sore throat and minor irritations due to smoking, dust or air pollution. | keep |
| P42 | DSP067362 | - | x79 | Used in Herbal Medicine as a liver tonic. | keep |
| P43 | DSP048257 | - | x28 | Helps to promote sleep / used as a sleep aid. | keep |
| P44 | DSP041569 | - | x1 | Digestive EnzymeTo aid digestion. | keep (product type glued to "To aid digestion") |
| P45 | DSP050693 | - | x51 | (Traditionally) used in Herbal Medicine to help ease nervous tension (calmative). | keep |
| P46 | DSP012656 | - | x1 | Source of antioxidants Provide antioxidants that help protect cell againstfree radicals. | keep |
| P47 | DSP048649 | - | x22 | Helps relieve joint pain associated with osteoarthritis. | keep |
| P48 | DSP015572 | - | x1 | Helps the body to metabolize carbohydrates Helps the body to metabolize fats Helps the body to metabolize protein. | keep (three purposes glued, no stop between) |
| P49 | DSP022224 | - | x1 | Traditionally used in Western Herbalism for the treatment of diarrhea. | keep |
| P50 | DSP045264 | - | x38 | Helps to decrease bloating after high caloric, high fat meals. | keep |

## Risk

tail 121,360 of 279,435 sentences.

| id | product | section | xN | sentence | verdict |
|---|---|---|---|---|---|
| R01 | DSP033491 | Contra-Indications | x4 | This product is not effective on the scalp or nails. | drop · R4b, a statement about the product |
| R02 | DSP016609 | Cautions and Warnings | x1 | Consult a hea lth care practitioner prior to use if you are taking antidepressant medications. | keep |
| R03 | DSP047557 | Cautions and Warnings | x1 | Consult a health care practitioner prior to use if you are taking antiarrhythmic medications and/or blood thinners. | keep |
| R04 | DSP033411 | Cautions and Warnings | x2 | When using this product keep out of eyes, ears, and mouth. | drop · R4b |
| R05 | DSP004266 | Cautions and Warnings | x101 | Consumption with other caffeine-containing products (e. g. medications, coffee, tea, colas, cocoa, guarana, mate) is not recommended. | keep |
| R06 | DSP048777 | Contra-Indications | x2 | Contraindicated to people allergic to milk derivatives. | keep |
| R07 | DSP070203 | Cautions and Warnings | x12 | Discontinue use and consult a health care practitioner if rectal discomfort or a burning sensation occurs. | keep |
| R08 | DSP071188 | Cautions and Warnings | x3 | If you have symptoms of low estrogen (such as joint pain, mood changes, changes in libido, hot flashes, night sweats, vaginal dryness or irregular menstruations), consult a health care practitioner prior to use. | keep |
| R09 | DSP066879 | Cautions and Warnings | x4 | Do not use 7 days before or after surgery and/or if you have bleeding disorder. | keep |
| R10 | DSP057712 | Cautions and Warnings | x27 | If you suffer from a cardiovascular disease, consult your health care practitioner for use beyond 6 weeks. | keep |
| R11 | DSP051550 | Cautions and Warnings | x69 | If symptoms persist or worsen consult your healthcare practitioner. | drop · Q-A |
| R12 | DSP016638 | Cautions and Warnings | x4 | If irritation persists or spreads beyond the site of application, and/or if substantial improvement is not apparent within 6-8 weeks, consult a health care professional. | keep (names an adverse effect, irritation) |
| R13 | DSP024642 | Cautions and Warnings | x2 | Consult a healthcare practitioner prior to use if you have an autoimmune disorder. | keep |
| R14 | DSP037858 | Cautions and Warnings | x2 | Reduce dose or discontinue use if you experience persistent abdominal pain, cramps, spasms and/or diarrhea. | keep |
| R15 | DSP006522 | Contra-Indications | x17 | Do not use if you have impaired kidney function. | keep |
| R16 | DSP010703 | Cautions and Warnings | x1 | This product may cause milk gastrointestinal disturbance. | keep |
| R17 | DSP010313 | Cautions and Warnings | x23 | Consult a health care practitioner prior to use if you have a kidney disorder or if you are pregnant or breastfeeding. | keep |
| R18 | DSP041954 | Cautions and Warnings | x99 | Consumption with alcohol, other drugs and/or natural health products with sedative properties is not recommended. | keep |
| R19 | DSP053744 | Cautions and Warnings | x2 | Consult a health care practitioner prior to use if you are taking birth control pills or hormone replacement therapy. | keep |
| R20 | DSP030713 | Cautions and Warnings | x6 | If you are pregnant, nursing or taking any medications, consult your health care practitioner before use. | keep |
| R21 | DSP068568 | Cautions and Warnings | x12 | If you have a progressive systemic disease such as tuberculosis, collagenosis, multiple sclerosis, AIDS, or HIV infection, consult a health care practitioner prior to useIf you have an autoim mune disorder, consult a health care practitioner prior to useIf you | keep · ⚑ split (sentences glued, no space after the stop) |
| R22 | DSP054727 | Contra-Indications | x1 | Do not use if you have a history of systemic lupus erythematosus or high blood pressure. | keep |
| R23 | DSP064475 | Known Adverse Reactions | x5 | For women only: If you experience breast pain, discomfort and/or tenderness, discontinue use and consult a health care practitioner. | keep |
| R24 | DSP070509 | Cautions and Warnings | x111 | Consult a health care practitioner prior to use if you are taking antibiotics. | keep |
| R25 | DSP042015 | Cautions and Warnings | x1 | If experience insomnia, anxiety or headaches, discontinue use. | keep |
| R26 | DSP015681 | Cautions and Warnings | x74 | KEEP OUT OF EYES. | drop · R4b |
| R27 | DSP046088 | Cautions and Warnings | x9 | In case of accidental ingestion, seek professional assistance or contact a Poison Control Centre immed iately. | drop · R4a |
| R28 | DSP061623 | Cautions and Warnings | x1 | Consult a health care practitioner prior to use, if you are pregnant or breastfeeding and if symptoms worsen. | keep (pregnancy, with a Q-A clause) |
| R29 | DSP025261 | Cautions and Warnings | x3 | Keep in a cool, dry place out of reac h of children. | drop · R4a |
| R30 | DSP045186 | Cautions and Warnings | x1 | Exercise caution if operating heavy machinery or driving a motor vehilce within 2 hours of consumption. | keep |
| R31 | DSP055086 | Contra-Indications | x1 | Do not use of you have hypokalemia, high blood pressure, or a kidney or cardiovascular disorder. | keep |
| R32 | DSP052129 | Contra-Indications | x1 | Incompatible with Radix Aconite and allied drugs, Radix Euphorbiae Pekinensis, Flos Genkwa and Radix Kansui. | keep |
| R33 | DSP033743 | Cautions and Warnings | x12 | Discontinue use and consult a physician if symptoms of digestive upset (e. g. diarrhea) occur, worsen or persist beyond 3 days. | keep (digestive upset is an adverse effect) |
| R34 | DSP016613 | Cautions and Warnings | x47 | If you have stomach ulcers or excess stomach acid, consult a health care practitioner pri or to use. | keep |
| R35 | DSP036063 | Contra-Indications | x73 | Zinc supplementation can cause copper deficiency. | keep |
| R36 | DSP047227 | Cautions and Warnings | x2 | Discontinue use and consult a health care practitioner if me nstruation is delayed or absent, or if you experience increased menstrual bleeding time, or if you experience breast pain, discomfort and/or tenderness or if you are taking antidepressant medications | keep |
| R37 | DSP070823 | Contra-Indications | x28 | Do not consume if you are taking dec ongestant-containing cold preparations (i. e. phenylephrine or pseudoephedrine), products containing ephedra or ephedrine, or other medications which increase blood pressure. | keep |
| R38 | DSP023609 | Cautions and Warnings | x1 | Migraine prohylaxsis: Consult a health care practitioner if migraine frequency increases & associated nausea and vomiting persist or worsen. | drop · Q-A |
| R39 | DSP002636 | Cautions and Warnings | x1 | Some people may experience mild gastrointestinal disturbances such diarrhoea , abdominal pain, heartburn, nausea and vomiting; in which case, discontinue use. | keep |
| R40 | DSP055252 | Cautions and Warnings | x32 | Relief of symptoms related to non-complicated CVI: Consult a health care practitioner if symptoms worsen . | drop · Q-A |
| R41 | DSP001756 | Cautions and Warnings | x2 | Do not use if seal under lid is broken or missing. | drop · R4a |
| R42 | DSP015089 | Cautions and Warnings | x62 | If you have a history of cancer, consult a healthcare practitioner prior to use. | keep |
| R43 | DSP006642 | Cautions and Warnings | x91 | If symptoms persist and/or worsen after 7 days or re-occur within a few days, discontinue use and consult a health care practitioner. | drop · Q-A |
| R44 | DSP025143 | Contra-Indications | x1 | Do not use if you are pregnant or breastfeeding, or is you have gastric or duodenal ulcers. | keep |
| R45 | DSP009973 | Contra-Indications | x2 | Do not use if you have bradycardia (slow heart beat) or cardiac insufficiency. | keep |
| R46 | DSP060247 | Cautions and Warnings | x88 | Nausea, vomiting, and diarrhea have been known to occur, in which case discontinue use and consult a health care practitioner. | keep |
| R47 | DSP020611 | Known Adverse Reactions | x20 | If you experience symptoms of hypoglycaemia including feeling of anxiety, dizziness, tremor, sweating, nausea or headache, discontinue use and consult a health care practitioner. | keep |
| R48 | DSP065669 | Cautions and Warnings | x16 | Ne pas utiliser sur la peau éraflée ou abrasée. | ⚑ French |
| R49 | DSP039874 | Cautions and Warnings | x59 | Discontinue use and consult a health care practitioner if sympt oms of digestive upset occur, worsen, or persist beyond 3 days. | keep (digestive upset is an adverse effect) |
| R50 | DSP028316 | Cautions and Warnings | x1 | Consult a health care practitioner prior to use if you have a serious medical condition. | keep (a condition of the user, if generic) |
