# NHP claim-filter candidates

Tick `[x]` every sentence that is **not** a purpose or a risk (it goes on the NHP filter list). Leave real
purposes and cautions unticked. A `⚑` marks a case whose rule is not decided yet; see
[Open cases](#open-cases).

Each line: occurrences · products · (risk only) its most common section · sentence (normalised) · a sample
product (`DSP…`, look it up in `DSP.csv` for the text as printed).

## How these were found

- **Source data:** `datasets/iDISK2.0/Data/Entity/DSP.csv`, iDISK 2.0, the 71,364 products with an `NHP_ID`; their `Purpose` and
  `Risk` are Health Canada licence text.
- **Script:** [`docs/nhp-claim-candidates.py`](nhp-claim-candidates.py). It refuses to overwrite an existing
  output file, so this checklist's ticks are safe.

Steps:

1. **Cut** Risk at `|` into sections, with the header before the first `:` (spec 0010 § Sentences), and
   cut each Purpose and each section body into sentences after `.` `!` `?` followed by an uppercase letter
   or `(`.
2. **Normalise** for counting: join a line break inside a word (`functio\nn`), lowercase, any run of
   non-alphanumerics becomes one space. Numbers are kept, so `for use beyond 3 months` and
   `… 6 months` are separate lines.
3. **Count** each sentence (occurrences, and distinct products) and keep the top 300 of each kind.

## Pre-ticked by Claude (2026-11-25), reviewed by the user (Purpose 2026-11-26, Risk accepted as pre-ticked 2026-12-09)

Ticks and flags were made by reading each line, not by a script; the user reviews them. The code after a line says why:

| code | meaning | rule |
|---|---|---|
| `R4c` | a product type, names no effect: "homeopathic medicine", "vitamin mineral supplement", "workout supplement" | rulebook R4c |
| `R4a` | true of any product: children, seals, storage, flammable, poison control, practitioner dispensing | rulebook R4a |
| `R4b` | describes the product or how to apply it, no caution: allergen lines, eye contact, rinse, do not swallow | rulebook R4b |
| `Q-A` | no condition of the user, or only one about the product's effect: "if symptoms persist or worsen", "if laxative effect does not occur within seven days", "for external use only", "use only as directed" | spec 0009 Q-A |
| `empty` | no content: "none", "n a", a fragment that only points back ("in such a case discontinue use") | |

Kept as risks although frequent: dose limits ("do not exceed recommended dose", a `def.risk` example), duration limits
("for prolonged use consult…"), "for adult use only", allergy lines, and every caution tied to pregnancy, a medication or a
disease.

## The user's notes as rules (2026-11-26)

The user's review notes on the Purpose lines, turned into rules and applied by Claude to all 600 lines:

| code | rule, from the note on | applied |
|---|---|---|
| `U1` | what the product or ingredient **is** is not a purpose; what it is **for** is (lines "a factor in…", "an antioxidant for…"). Drop a bare description: "provides antioxidants", "source of probiotics", "an antioxidant" | 7 lines ticked |
| `U1 keep` | the same rule: "… for the maintenance of good health" keeps, its purpose is good health; "athletic support" says what it is for | 30 lines kept, the `vague` and `topic` flags resolved |
| `U2` | an absorption claim is dropped when the product's ingredients are what is absorbed (line "absorption and use of calcium and phosphorus") | not applied, see ⚑ `absorption` |
| `U3` | "helps to prevent X deficiency" is dropped when the product is X (line "vitamin b6 deficiency"). Checked on the single-ingredient products: for each of the 15 lines nearly all are X or a form of X | 15 lines ticked (incl. the user's B6 tick). "prevent iron deficiency anaemia" kept: it names a disease |
| `U4` | the purpose may need condensing ("reduce the risk of osteoporosis", "weight management"): a task for the later NER/relation step, not the screen | no ticks changed |

Also fixed while checking: "there is enough iron in this package to seriously harm a child" ticked `R4a`, like
"there is enough drug in this package…".

## Open cases

**Decided 2026-12-09** (spec 0010 grilling, Q5, Q6, Q14):

- `absorption`: the 4 lines are **kept** (unticked); dropping absorption of the product's own ingredient is the
  relation step's, as in spec 0009 Q-E.
- `role`: the 8 lines are **kept**; the role names a function (`supports` → `Function`, spec 0013 round 2).
- `French`: left out of `nhp_screen.txt`. French licences have no English twin; French sentences skip the list and
  are kept with `screen = "check"`.
- `split`: left out of `nhp_screen.txt`; the cutter's `e. g.` / `St.` exception no longer makes these fragments.

The flags below are kept as the record of what was asked.

Flagged `⚑`, left unticked until decided:

- ⚑ `absorption`: "helps in the absorption and use of calcium / phosphorus" (4 lines; two ticked by the user). By
  `U2` it drops only when the product holds what is absorbed, but the single-ingredient products carrying it are
  Vitamin D (290 of 328, 559 of 604, 202 of 207, 22 of 25; the rest mostly cod liver oil): it is vitamin D's claim to
  help absorb calcium. Rulebook 03-rules line 102 ("an ingredient that helps absorb other things" = neither) would
  still drop it.
- ⚑ `role`: an ingredient's role in the body with no "for": "source of amino acids involved in muscle protein
  synthesis", "l arginine is a non essential amino acid that is involved in protein synthesis", "source of fungal
  polysaccharides with immunomodulating properties" (8 lines). Under `U1` the first half is a description; whether the
  role ("involved in muscle protein synthesis") counts as what it is for is not decided.
- ⚑ `French`: a French caution whose English version is usually on the same licence. Dropping it needs that checked.
- ⚑ `split`: a fragment left by the sentence cutter at `e. g.` or `St.` ("if you have an immune compromised
  condition e g"). The content is a real risk; the fix is in the cutter (spec 0010 § Sentences), not this list.

## Purpose

212,258 sentences, 35,465 distinct; these 300 cover 126,221 (59.5%).

- [ ] 6,406 · 6,393 · a factor in the maintenance of good health · DSP000002 · `U1 keep`(the purpose is the good health, this can be trasslated as maintains good health, so the next one)
- [ ] 3,684 · 3,666 · an antioxidant for the maintenance of good health · DSP000002 · `U1 keep` (description of the produc or the ingredient is not a purpose, like an antioxidant, but what it is for is a purpose)
- [ ] 3,206 · 3,183 · helps the body to metabolize carbohydrates fats and proteins · DSP000044
- [ ] 2,831 · 2,781 · helps in connective tissue formation · DSP000007
- [ ] 2,698 · 2,678 · helps in tissue formation · DSP000026
- [ ] 2,474 · 2,471 · helps in wound healing · DSP000186
- [x] 2,472 · 2,472 · homeopathic medicine · DSP000143 · `R4c`
- [ ] 2,468 · 2,401 · helps in the development and maintenance of bones and teeth · DSP000036
- [ ] 2,265 · 2,236 · helps to form red blood cells · DSP000026
- [x] 2,205 · 2,205 · remedy product preparation based on the theory of traditional chinese medicine · DSP000054 · `R4c`
- [ ] 2,170 · 2,170 · source of antioxidants for the maintenance of good health · DSP000104 · `U1 keep`
- [ ] 2,168 · 2,162 · calcium intake when combined with sufficient vitamin d a healthy diet and regular exercise may reduce the risk of developing osteoporosis · DSP000036 (here the purpose should be reduce the risk of osteor) 
- [ ] 2,073 · 2,067 · source of omega 3 fatty acids for the maintenance of good health · DSP000021 · `U1 keep`
- [ ] 2,040 · 1,998 · helps to maintain immune function · DSP000007
- [ ] 1,976 · 1,973 · helps in the absorption and use of calcium and phosphorus · DSP000036 · ⚑ `absorption`  (this type is excluded in dsld claims when ingredients are these and claims just says helps the absorption of these.) 
- [ ] 1,833 · 1,822 · helps to maintain proper muscle function · DSP000072
- [ ] 1,812 · 1,810 · helps in the development and maintenance of bones cartilage teeth and gums · DSP000044
- [ ] 1,653 · 1,647 · helps normal growth and development · DSP000113
- [ ] 1,616 · 1,611 · provides antioxidants for the maintenance of good health · DSP000003 · `U1 keep`
- [x] 1,591 · 1,590 · provides antioxidants · DSP000032 · `U1`
- [ ] 1,464 · 1,462 · provides support for healthy glucose metabolism · DSP000024
- [ ] 1,443 · 1,440 · helps to maintain healthy skin · DSP000007
- [ ] 1,138 · 1,135 · helps in the development and maintenance of bones · DSP000192
- [ ] 1,102 · 1,099 · helps to maintain eyesight skin membranes and immune function · DSP000013
- [ ] 1,055 · 1,053 · helps support cognitive health and or brain function · DSP000022
- [ ] 1,029 · 1,029 · helps to maintain and or support cardiovascular health · DSP000003
- [ ] 997 · 994 · helps in the development and maintenance of night vision · DSP000044
- [ ] 957 · 957 · helps the body to metabolize fats · DSP000171
- [ ] 944 · 938 · helps the body to metabolize proteins · DSP000171
- [ ] 938 · 938 · helps in the function of the thyroid gland · DSP000263
- [x] 907 · 906 · workout supplement · DSP000024 · `R4c`
- [ ] 902 · 900 · helps maintain support cardiovascular health · DSP000098
- [x] 848 · 848 · homeopathic remedy · DSP000168 · `R4c`
- [ ] 848 · 845 · helps to produce and repair connective tissue · DSP000294
- [ ] 828 · 825 · helps in the development and maintenance of teeth · DSP000192
- [ ] 826 · 826 · athletic support · DSP000024 · `U1 keep`
- [x] 814 · 812 · source of probiotics · DSP000629 · `U1`
- [ ] 811 · 811 · helps to relieve joint pain associated with osteoarthritis · DSP000203
- [ ] 798 · 794 · helps to form red blood cells and helps in their proper function · DSP000217
- [ ] 763 · 763 · source of eicosapentaenoic acid epa and docosahexaenoic acid dha for the maintenance of good health · DSP000021 · `U1 keep`
- [ ] 710 · 710 · helps the body to metabolize carbohydrates · DSP000007
- [ ] 642 · 614 · helps to maintain the body s ability to metabolize nutrients · DSP001195
- [ ] 618 · 618 · helps the body to metabolize fats and proteins · DSP000186
- [ ] 578 · 572 · source of amino acids involved in muscle protein synthesis · DSP000024 · ⚑ `role`
- [ ] 575 · 574 · source of protein for the maintenance of good health · DSP000122 · `U1 keep`
- [x] 570 · 570 · combination of traditional chinese medicine ingredients · DSP000101 · `R4c`
- [ ] 568 · 564 · assists in the building of lean muscle tissue mass when combined with regular weight resistance training and a healthy balanced diet · DSP000093
- [ ] 543 · 543 · source of essential fatty acids for the maintenance of good health · DSP000253 · `U1 keep`
- [ ] 534 · 533 · helps support intestinal gastrointestinal health · DSP000339
- [x] 532 · 532 · m dicament hom opathique · DSP040480 · `R4c`
- [x] 531 · 531 · source of antioxidants · DSP000024 · `U1`
- [x] 529 · 529 · helps to prevent vitamin d deficiency · DSP000036 · `U3`
- [ ] 525 · 525 · helps to support liver function · DSP000484
- [ ] 524 · 524 · helps to support peripheral circulation · DSP000026
- [ ] 519 · 519 · source of antioxidant s provides antioxidant s that help s fight protect cell against reduce the oxidative effect of the oxidative damage caused by cell damage caused by free radicals · DSP003338
- [ ] 512 · 512 · source of protein which helps build and repair body tissues · DSP000122
- [ ] 512 · 511 · could promote a favorable gut flora · DSP000339
- [ ] 506 · 506 · helps to protect against the deterioration of cartilage · DSP000008
- [x] 501 · 500 · digestive enzyme · DSP000183 · `R4c`
- [ ] 469 · 467 · helps normal growth · DSP000233
- [ ] 443 · 443 · helps temporarily to relieve fatigue to promote endurance and to enhance motor performance · DSP000113
- [ ] 441 · 441 · helps to reduce serum triglycerides triacylglycerols · DSP000022
- [x] 429 · 426 · helps to prevent vitamin b12 deficiency · DSP000048 · `U3`
- [ ] 421 · 421 · helps to enhance memory in adults · DSP000026
- [ ] 418 · 416 · helps to relieve pain associated with osteoarthritis of the knee · DSP000203
- [ ] 393 · 392 · helps to reduce the risk of neural tube defects when taken daily prior to becoming pregnant and during early pregnancy · DSP000294
- [ ] 379 · 379 · could be a complement to a healthy lifestyle that incorporates a calorie reduced diet and regular physical activity for individuals involved in a weight management program · DSP000099 (this insanly long sentence basically just says that the pupose is weight loss/management, take in consideration how NER can correctly reconize this)
- [ ] 375 · 375 · helps the body to metabolize carbohydrates proteins and fats · DSP000026
- [ ] 373 · 373 · used in herbal medicine as supportive therapy for the promotion of healthy glucose levels · DSP000018
- [x] 361 · 361 · vitamin mineral supplement · DSP000135 · `R4c`
- [ ] 361 · 361 · helps in the development and maintenance of cartilage · DSP000589
- [ ] 354 · 353 · helps in the absorption and use of calcium · DSP000015 · ⚑ `absorption`
- [ ] 354 · 338 · source of an antioxidant for the maintenance of good health · DSP001195 · `U1 keep`
- [x] 350 · 350 · source of antioxidant s provides antioxidant s · DSP002818 · `U1`
- [x] 343 · 343 · product manufactured based on traditional chinese medicine theory · DSP000147 · `R4c`
- [ ] 340 · 340 · to be used with a program of reduced intake of dietary calories and increased physical activity if possible to help in weight management · DSP000113
- [ ] 335 · 335 · source of vitamin a to help maintain eyesight skin membranes and immune function · DSP000263
- [ ] 334 · 334 · digestive aid · DSP000419
- [x] 332 · 332 · helps to prevent vitamin c deficiency · DSP000311 · `U3`
- [ ] 327 · 327 · helps increase the total sleep time aspect of sleep quality in people suffering from sleep restriction or altered sleep schedule e g shift work and jet lag · DSP000238
- [ ] 324 · 324 · helps support the development of the brain eyes and nerves in children up to 12 years of age · DSP000098
- [ ] 322 · 321 · helps temporarily to promote alertness and wakefulness and to enhance cognitive performance · DSP000417
- [ ] 321 · 320 · source of essential amino acids involved in muscle protein synthesis · DSP000092 · ⚑ `role`
- [ ] 320 · 320 · used in herbal medicine to help enhance physical capacity performance in cases of physical stress · DSP000026
- [ ] 320 · 320 · helps to reduce the risk of developing cataracts · DSP000242
- [ ] 315 · 315 · helps prevent sunburn · DSP000142
- [ ] 311 · 311 · helps in the normal function of the immune system · DSP002833
- [ ] 308 · 308 · helps to improve macular pigment optical density · DSP000269
- [x] 307 · 307 · helps to prevent vitamin b6 deficiency · DSP000026 · `U3` (i assume the product is b6, in such case this doesnt count as a purpose)
- [ ] 307 · 287 · helps to build strong bones and teeth · DSP005423
- [ ] 305 · 305 · helps re set the body s sleep wake cycle aspect of the circadian rhythm · DSP000238
- [ ] 301 · 300 · helps in the development and maintenance of bones and teeth especially in childhood adolescence and young adulthood · DSP000891
- [ ] 298 · 298 · helps to temporarily promote relaxation · DSP000473
- [ ] 297 · 297 · helps in the development and maintenance of bones cartilage teeth and or gums · DSP001195
- [ ] 296 · 280 · source of an antioxidant that helps to a fight b protect cells against c reduce the oxidative effect of the oxidative damage caused by cell damage caused by free radicals · DSP006765
- [ ] 295 · 295 · a factor in maintaining healthy cartilage and or joint health · DSP000008
- [ ] 294 · 294 · helps in the absorption and use of phosphorus · DSP000015 · ⚑ `absorption`
- [ ] 293 · 291 · source of an antioxidant that decreases the adverse effects of free radicals on normal physiological functions · DSP001195
- [ ] 289 · 289 · helps in collagen formation to maintain healthy bones cartilage teeth and or gums · DSP006765
- [ ] 285 · 284 · antioxidant for the maintenance of good health · DSP000437 · `U1 keep`
- [ ] 282 · 282 · source of fungal polysaccharides with immunomodulating properties · DSP000235 · ⚑ `role`
- [ ] 279 · 279 · l arginine is a non essential amino acid that is involved in protein synthesis · DSP000493 · ⚑ `role`
- [ ] 279 · 279 · source of an antioxidant that helps to reduce free radicals and lipid oxidation in body tissues · DSP001195
- [ ] 279 · 259 · helps to maintain normal metabolism of iron · DSP004254
- [ ] 277 · 277 · source of vitamin a to help in the development and maintenance of night vision · DSP000263
- [ ] 277 · 267 · source of an electrolyte for the maintenance of good health · DSP007308 · `U1 keep`
- [ ] 273 · 273 · provides live microorganisms that temporarily modify gut flora · DSP000462
- [ ] 268 · 268 · helps the body to metabolize carbohydrates and fats · DSP000024
- [ ] 265 · 265 · source of essential amino acids for the maintenance of good health · DSP000478 · `U1 keep`
- [ ] 263 · 263 · helps support cardiovascular health · DSP000170
- [ ] 261 · 261 · helps to support emotional aspects of sexual health · DSP000152
- [x] 260 · 260 · homeopathic preparation · DSP001944 · `R4c`
- [ ] 256 · 256 · helps maintain healthy blood pressure levels · DSP000170
- [ ] 255 · 249 · helps in energy metabolism and tissue formation · DSP006644
- [ ] 249 · 248 · helps to support eye health in conditions associated with sunlight damage such as cataracts and age related macular degeneration · DSP000269
- [ ] 249 · 249 · helps in the process of normal cell division · DSP005423
- [ ] 247 · 247 · helps to enhance cognitive function in adults · DSP000026
- [ ] 247 · 247 · helps to promote healthy mood balance · DSP000098
- [ ] 246 · 246 · helps to maintain good health · DSP000241 · `U1 keep`
- [ ] 244 · 244 · provitamin a to help maintain eyesight skin membranes and immune function · DSP000565
- [ ] 243 · 241 · helps to maintain normal dna synthesis · DSP002833
- [ ] 239 · 237 · source of branched chain amino acids bcaas which are involved in protein synthesis · DSP000105 · ⚑ `role`
- [ ] 239 · 239 · used in herbal medicine to help relieve the urologic symptoms e g weak urine flow incomplete voiding frequent daytime and night time urination associated with mild to moderate benign prostatic hyperplasia · DSP000169
- [x] 238 · 238 · helps to prevent vitamin e deficiency · DSP000125 · `U3`
- [ ] 238 · 238 · helps in collagen formation · DSP000405
- [x] 237 · 237 · multi vitamin mineral supplement · DSP000669 · `R4c`
- [ ] 232 · 231 · helps to maintain normal electrolyte balance · DSP012157
- [ ] 230 · 230 · adequate calcium and vitamin d throughout life as part of a healthy diet along with physical activity may help prevent bone loss osteoporosis in peri and postmenopausal women in later life · DSP001498
- [ ] 229 · 229 · helps to reduce the time it takes to fall asleep sleep onset latency aspect of sleep quality in people with delayed sleep phase disorder · DSP000009
- [ ] 229 · 229 · helps to maintain proper muscle function including the heart muscle · DSP001133
- [ ] 228 · 228 · helps to assist in muscle cell repair after exercise · DSP000497
- [ ] 227 · 224 · used in herbal medicine to help relieve premenstrual symptoms · DSP000404
- [ ] 226 · 225 · probiotics that temporarily modify gut flora · DSP000912
- [ ] 225 · 224 · helps to maintain eyesight in conditions associated with sunlight damage such as cataracts and age related macular degeneration · DSP000242
- [ ] 225 · 225 · helps in the development and maintenance of gums · DSP000589
- [x] 225 · 225 · digestive enzymes · DSP000692 · `R4c`
- [ ] 224 · 224 · helps to maintain cognitive functions · DSP002833
- [ ] 222 · 213 · helps in energy metabolism and in tissue formation · DSP002833
- [ ] 221 · 221 · source of vitamin a for the maintenance of good health · DSP000565 · `U1 keep`
- [ ] 220 · 218 · helps in energy production · DSP004254
- [ ] 215 · 215 · helps to reduce the frequency of migraine headaches and associated nausea and vomiting when taken as a prophylactic · DSP000379
- [ ] 215 · 214 · helps to maintain normal acid base metabolism · DSP002833
- [ ] 213 · 213 · provitamin a for the maintenance of good health · DSP000565 · `U1 keep`
- [ ] 211 · 211 · helps digest proteins · DSP000419
- [ ] 211 · 211 · provitamin a to help in the development and maintenance of night vision · DSP000471
- [x] 210 · 209 · helps to prevent thiamine deficiency · DSP000441 · `U3`
- [ ] 209 · 208 · adequate calcium and vitamin d throughout life as part of a healthy diet along with physical activity may reduce the risk of developing osteoporosis in peri and postmenopausal women in later life · DSP001498
- [x] 207 · 207 · helps to prevent biotin deficiency · DSP000233 · `U3`
- [ ] 206 · 205 · source of omega 6 fatty acids for the maintenance of good health · DSP000353 · `U1 keep`
- [ ] 206 · 206 · helps support cognitive health brain function · DSP000520
- [ ] 201 · 200 · traditionally used in herbal medicine to help relieve sore throat and or other mouth and throat infections · DSP000104
- [ ] 199 · 199 · used in herbal medicine to support the immune system · DSP000235
- [ ] 199 · 199 · helps to maintain healthy hair nail mucous membranes and or skin · DSP002833
- [ ] 198 · 198 · helps lower blood total and ldl cholesterol · DSP000492
- [x] 195 · 195 · source of provides antioxidants · DSP002250 · `U1`
- [ ] 193 · 193 · antioxidant for the maintenance of eye health · DSP000269
- [ ] 189 · 189 · helps to reduce joint pain associated with osteoarthritis · DSP000158
- [ ] 187 · 187 · source of epa and dha for the maintenance of good health · DSP000994 · `U1 keep`
- [ ] 184 · 184 · used in herbal medicine to help improve mental and or physical performance after periods of mental and or physical exertion · DSP000081
- [ ] 184 · 184 · helps in energy metabolism in the body · DSP006765
- [ ] 183 · 183 · helps to prevent and or reduce the effects of jet lag e g daytime fatigue sleep disturbance for people travelling by plane easterly across two or more time zones · DSP000009
- [ ] 183 · 182 · source of eicosapentaenoic acid epa and or docosahexaenoic acid dha for the maintenance of good health · DSP000190 · `U1 keep`
- [ ] 183 · 183 · could help to temporarily increase satiety feeling of fullness · DSP000342
- [x] 183 · 182 · helps to prevent pantothenic acid deficiency · DSP000441 · `U3`
- [ ] 183 · 183 · helps maintain healthy cholesterol levels · DSP000492
- [x] 182 · 178 · helps to prevent niacin deficiency · DSP001254 · `U3`
- [ ] 182 · 180 · helps to maintain normal red blood cells · DSP002833
- [ ] 181 · 181 · traditionally used in herbal medicine as a diuretic · DSP000039
- [x] 181 · 181 · vitamin supplement · DSP000233 · `R4c`
- [ ] 181 · 181 · source of alpha linolenic acid ala for the maintenance of good health · DSP000353 · `U1 keep`
- [x] 181 · 180 · helps to prevent riboflavin deficiency · DSP000441 · `U3`
- [ ] 181 · 181 · helps to relieve the symptoms and shorten the duration of upper respiratory tract infections · DSP000467
- [ ] 178 · 178 · temporarily relieves aches and pains of muscles and joints associated with one or more of the following simple backache lumbago strains and sprains involving muscles tendons and or ligaments and arthritis · DSP000050
- [ ] 174 · 173 · used in herbal medicine to help relieve digestive disturbances dyspepsia · DSP000017
- [ ] 173 · 172 · helps to prevent iron deficiency anaemia · DSP000447
- [ ] 172 · 167 · helps to relieve joint pain associated with osteoarthritis of the knee · DSP000008
- [ ] 171 · 171 · for the maintenance of good health · DSP000400 · `U1 keep`
- [ ] 171 · 171 · helps to maintain normal muscle function · DSP004254
- [ ] 170 · 170 · may help to support a modest reduction in fat mass when used with a program of reduced intake of dietary calories and increased physical activity · DSP000136
- [ ] 169 · 169 · helps in the maintenance of bones · DSP000117
- [ ] 165 · 165 · used in herbal medicine for the short term relief of occasional constipation · DSP000028
- [ ] 165 · 165 · helps to maintain healthy bones hair nail and or skin · DSP004254
- [ ] 164 · 162 · helps support fat metabolism · DSP000531
- [ ] 163 · 162 · used in herbal medicine as a hepatoprotectant liver protectant · DSP000030
- [x] 162 · 160 · helps to prevent iron deficiency · DSP000565 · `U3`
- [ ] 162 · 161 · helps in energy metabolism tissue formation and bone development · DSP012157
- [ ] 161 · 161 · helps the body to metabolize proteins fats and carbohydrates · DSP000921
- [x] 158 · 158 · vitamin and mineral supplement · DSP000412 · `R4c`
- [ ] 157 · 157 · may help to support a modest improvement to body composition when used with a program of reduced intake of dietary calories and increased physical activity · DSP000525
- [ ] 155 · 155 · used in herbal medicine to help s support cognitive function and or reduce mental fatigue in cases of mental stress · DSP000026
- [ ] 155 · 155 · supportive therapy in the treatment of upper respiratory tract infections e g common colds · DSP000467
- [x] 154 · 154 · helps to prevent zinc deficiency · DSP000186 · `U3`
- [ ] 154 · 153 · helps support cognitive health and brain function · DSP000994
- [x] 153 · 152 · antioxidant · DSP000627 · `U1`
- [ ] 152 · 152 · helps to support healthy mood balance during menopause · DSP000236
- [ ] 152 · 152 · helps the body metabolize carbohydrates fats and proteins · DSP000898
- [ ] 151 · 151 · helps restore plasma glutamine levels depleted after periods of physical stress e g prolonged exhaustive exercise · DSP000497
- [ ] 150 · 150 · traditionally used in herbal medicine to help maintain a healthy immune system · DSP000018
- [ ] 150 · 150 · used in herbal medicine as a tonic to help relieve general debility and or to aid during convalescence · DSP000081
- [ ] 150 · 150 · helps support immune system health after periods of physical stress · DSP000497
- [ ] 150 · 150 · helps to support normal early development of the fetal brain and spinal cord · DSP009807
- [ ] 149 · 149 · helps to support normal early fetal development · DSP009807
- [ ] 148 · 148 · used in herbal medicine as a capillary blood vessel protectant · DSP000560
- [ ] 147 · 147 · used in herbal medicine to help maintain a healthy immune system · DSP000174
- [ ] 145 · 145 · used in aromatherapy to help relieve colds cough · DSP001402
- [ ] 144 · 144 · excellent source of protein which helps build and repair body tissues · DSP000092
- [x] 144 · 143 · helps to prevent folate deficiency · DSP000441 · `U3`
- [ ] 143 · 143 · helps to support cognitive health and or brain function · DSP000151
- [ ] 143 · 142 · provitamin a to help in the development and maintenance of bones and teeth · DSP000565
- [ ] 142 · 142 · source of an amino acid s involved in muscle protein synthesis · DSP001125 · ⚑ `role`
- [ ] 141 · 141 · improves strength power performance in repetitive bouts of brief highly intense physical activity e g sprints jumping resistance training by increasing muscle intramuscular creatine phosphocreatine energy levels · DSP000214
- [ ] 141 · 141 · helps support digestive system health after periods of physical stress · DSP000497
- [ ] 140 · 140 · used in herbal medicine to help maintain cardiovascular health in adults · DSP000376
- [ ] 140 · 140 · helps relieve the daytime fatigue associated with jet lag · DSP000581
- [ ] 139 · 139 · helps prevent new acne pimples from forming · DSP000202
- [ ] 139 · 139 · helps in the normal development and maintenance of bones and teeth · DSP002249
- [x] 137 · 137 · an antioxidant · DSP000437 · `U1`
- [ ] 137 · 137 · helps to relieve the pain associated with osteoarthritis of the knee · DSP000522
- [ ] 137 · 137 · helps to reduce the time it takes to fall asleep sleep onset latency aspect of sleep quality in people with delayed sleep phase syndrome · DSP000581
- [ ] 137 · 137 · helps to maintain normal blood glucose levels · DSP002833
- [ ] 137 · 136 · helps in the process of normal regulation of cell division and specialisation · DSP004254
- [ ] 136 · 136 · increases fat free body muscle lean mass size when used in conjunction with a resistance training regimen · DSP000341
- [ ] 135 · 135 · helps to promote healthy glucose metabolism · DSP000003
- [ ] 135 · 135 · traditionally used in herbal medicine to help relieve flatulent dyspepsia carminative · DSP000030
- [ ] 135 · 133 · helps keep skin clear of new acne pimples · DSP000707
- [ ] 134 · 134 · excellent source of protein which helps build antibodies · DSP000092
- [x] 134 · 133 · helps to prevent chromium deficiency · DSP000113 · `U3`
- [ ] 134 · 134 · used in aromatherapy as a nervine calmative · DSP001404
- [ ] 133 · 132 · helps to support prostate health · DSP000169
- [ ] 132 · 131 · traditionally used in herbal medicine as a hepatoprotectant liver protectant · DSP000049
- [ ] 132 · 132 · aids in the muscle recovery process by reducing muscle tissue damage associated with a resistance training regimen · DSP000487
- [ ] 132 · 132 · probiotic that contributes to a natural healthy gut flora · DSP001719
- [ ] 131 · 131 · helps in the absorption and use of calcium and phosphorous · DSP000412 · ⚑ `absorption`
- [ ] 131 · 131 · helps support muscle tissue repair in individuals involved in resistance training · DSP000487
- [ ] 131 · 131 · source of an antioxidant that protects the fat in body tissues from oxidation · DSP006765
- [ ] 128 · 127 · used in herbal medicine to help s to support liver function · DSP000049
- [ ] 128 · 128 · helps to relieve symptoms related to non complicated chronic venous insufficiency cvi such as sensation of swelling heaviness and tingling of the legs · DSP000625
- [ ] 128 · 128 · used in herbal medicine to help reduce elevated blood lipid levels hyperlipidaemia in adults · DSP001712
- [ ] 127 · 127 · used in herbal medicine to aid digestion · DSP000030
- [ ] 127 · 127 · source of branched chain amino acids for the maintenance of good health · DSP000340 · `U1 keep`
- [ ] 127 · 127 · source of vitamin a to help in the development and maintenance of bones and teeth · DSP000565
- [ ] 127 · 127 · source of antioxidant for the maintenance of good health · DSP002510 · `U1 keep`
- [x] 126 · 126 · vitamin supplement mineral supplement vitamin mineral supplement multi vitamin multi mineral or multi vitamin mineral · DSP000083 · `R4c`
- [ ] 125 · 125 · source of carbohydrates to support energy production · DSP000072
- [ ] 125 · 124 · excellent source of protein for the maintenance of good health · DSP000481 · `U1 keep`
- [ ] 125 · 125 · helps to maintain healthy mucous membranes · DSP006765
- [ ] 124 · 124 · helps to maintain normal function of the thyroid gland · DSP006765
- [ ] 123 · 123 · used in herbal medicine to help relieve joint pain associated with osteoarthritis · DSP000969
- [ ] 122 · 122 · traditionally used in herbal medicine as a stimulant laxative · DSP000028
- [x] 120 · 120 · multi vitamin supplement · DSP000310 · `R4c`
- [x] 120 · 118 · helps to prevent vitamin a deficiency · DSP001326 · `U3`
- [ ] 119 · 118 · in conjunction with conventional therapy helps to reduce the pain of rheumatoid arthritis in adults · DSP000151
- [ ] 117 · 115 · source of an essential amino acid s involved in muscle protein synthesis · DSP000772 · ⚑ `role`
- [ ] 117 · 117 · protects teeth from acid wear erosion · DSP001286
- [ ] 117 · 115 · source of vitamin s mineral s vitamin s and mineral s a factor factors in the maintenance of good health · DSP006765 · `U1 keep`
- [ ] 115 · 115 · helps maintain cardiovascular health · DSP002632
- [ ] 113 · 113 · source of linoleic acid for the maintenance of good health · DSP000356 · `U1 keep`
- [ ] 113 · 113 · helps reverse the tooth decay process at the earliest stage before it can become a cavity · DSP001286
- [ ] 113 · 111 · source of an antioxidant that helps protect against oxidative stress · DSP004254
- [ ] 113 · 113 · helps to reduce the risk of neural tube defects when taken daily at least three months prior to becoming pregnant and during early pregnancy · DSP011540
- [ ] 112 · 112 · used temporarily as a mild diuretic · DSP000417
- [ ] 112 · 111 · source of vitamin s mineral s vitamin s and mineral s to support biological functions which play a key role in the maintenance of good health · DSP006765 · `U1 keep`
- [ ] 110 · 110 · traditionally used in herbal medicine as a sleep aid in cases of restlessness or insomnia due to mental stress · DSP000041
- [x] 110 · 110 · mineral supplement · DSP000730 · `R4c`
- [ ] 109 · 109 · used in herbal medicine to promote s bowel movement by direct action on the large intestine · DSP000028
- [ ] 109 · 108 · source of vitamin s mineral s vitamin s and mineral s a factor factors in normal growth and development · DSP006765
- [ ] 108 · 108 · source of eicosapentaenoic acid epa docosahexaenoic acid dha and docosapentaenoic acid dpa for the maintenance of good health · DSP000331 · `U1 keep`
- [ ] 106 · 106 · magnesium helps to maintain proper muscle function · DSP000118
- [ ] 106 · 106 · traditionally used in herbal medicine as a nutritive tonic · DSP000544
- [ ] 106 · 106 · kills harmful bacteria or germs · DSP000547
- [ ] 106 · 106 · helps to maintain joint health · DSP000770
- [ ] 106 · 105 · a source of antioxidants for the maintenance of good health · DSP000861 · `U1 keep`
- [ ] 106 · 106 · used in herbal medicine to help relieve symptoms associated with menopause such as hot flushes · DSP001143
- [ ] 106 · 106 · used in aromatherapy to help relieve headache · DSP001402
- [ ] 106 · 106 · used in aromatherapy to help relieve joint muscle pain associated with sprain strain rheumatoid arthritis · DSP001407
- [ ] 105 · 105 · used in herbal medicine to help fight off infections especially of the upper respiratory tract · DSP002271
- [ ] 104 · 104 · helps support and maintain a healthy digestive system · DSP000322
- [ ] 104 · 104 · used in herbal medicine to help relieve joint inflammation · DSP003329
- [ ] 103 · 103 · temporarily protects and helps relieve minor skin irritation and itching · DSP000004
- [ ] 103 · 103 · provides live microorganisms to benefit health and or to confer a health benefit · DSP000835
- [ ] 103 · 103 · helps support emotional aspects of sexual health · DSP001401
- [ ] 103 · 103 · traditionally used in herbal medicine to help prevent recurrent urinary tract infections utis · DSP001688
- [ ] 102 · 102 · used in herbal medicine as a bulk forming laxative · DSP000161
- [ ] 102 · 102 · traditionally used in herbal medicine to help relieve the symptoms associated with upper respiratory tract infections and catarrhal conditions · DSP000198
- [ ] 102 · 102 · helps to maintain healthy cartilage · DSP000770
- [ ] 102 · 102 · helps to maintain normal production of thyroid hormones · DSP004254
- [ ] 101 · 101 · used in herbal medicine to help support cognitive function and or reduce mental fatigue in cases of mental stress · DSP000205
- [ ] 101 · 101 · used as a sleep aid · DSP000823
- [ ] 101 · 101 · traditionally used in ayurveda for memory enhancement · DSP005409
- [x] 100 · 99 · sunscreen · DSP000142 · `R4c`
- [ ] 100 · 100 · source of fiber for the maintenance of good health · DSP000322 · `U1 keep`
- [x] 99 · 99 · multi vitamin and multi mineral supplement · DSP004254 · `R4c`
- [ ] 98 · 98 · source of an amino acid involved in muscle protein synthesis · DSP000026 · ⚑ `role`
- [ ] 98 · 98 · helps to produce red blood cells · DSP000241
- [ ] 98 · 98 · used in herbal medicine as a hormone normaliser to help stabilise menstrual cycle irregularities · DSP000536
- [ ] 98 · 97 · helps in the maintenance of bones and teeth · DSP001686
- [ ] 98 · 98 · factor in the building of healthy cartilage · DSP001980
- [ ] 98 · 98 · traditionally used in ayurveda as rasayana rejuvenative tonic · DSP007914
- [ ] 97 · 97 · traditionally used in herbal medicine to help relieve digestive upset disturbances including lack of appetite nausea digestive spasms indigestion dyspepsia and flatulent colic carminative · DSP000239
- [ ] 97 · 96 · used in aromatherapy as a carminative antispasmodic for symptomatic relief of digestive discomfort · DSP001404

## Risk

279,435 sentences, 51,317 distinct; these 300 cover 158,075 (56.6%).

- [x] 10,187 · 10,173 · Cautions and Warnings · consult a health care practitioner if symptoms persist or worsen · DSP000025 · `Q-A`
- [ ] 7,747 · 7,735 · Cautions and Warnings · consult a health care practitioner prior to use if you are pregnant or breastfeeding · DSP000003
- [ ] 7,084 · 7,061 · Contra-Indications · do not use if you are pregnant or breastfeeding · DSP000000
- [x] 6,432 · 6,410 · Cautions and Warnings · keep out of reach of children · DSP000002 · `R4a`
- [ ] 3,305 · 3,297 · Contra-Indications · if you are pregnant or breastfeeding do not use this product · DSP000054
- [ ] 3,218 · 3,214 · Cautions and Warnings · if you are taking prescription medications consult a health care practitioner prior to use · DSP000054
- [x] 2,732 · 2,729 · Cautions and Warnings · consult a health care practitioner if symptoms worsen · DSP000081 · `Q-A`
- [ ] 2,676 · 2,673 · Cautions and Warnings · if you are pregnant or breastfeeding consult a health care practitioner prior to use · DSP000008
- [x] 2,604 · 2,599 · Cautions and Warnings · for external use only · DSP000004 · `Q-A`
- [ ] 2,481 · 2,477 · Cautions and Warnings · consult a health care practitioner prior to use if you have diabetes · DSP000019
- [ ] 2,412 · 2,412 · Cautions and Warnings · consult a health care practitioner before use if you are pregnant or breastfeeding · DSP000062
- [ ] 2,254 · 2,249 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking blood thinners · DSP000000
- [x] 2,190 · 2,188 · Cautions and Warnings · consult a health care practitioner if symptoms persist · DSP000029 · `Q-A`
- [ ] 2,176 · 2,173 · Contra-Indications · do not use if pregnant or breastfeeding · DSP000093
- [x] 1,887 · 1,886 · Cautions and Warnings · if symptoms persist or worsen or if new symptoms develop consult a health care practitioner · DSP000054 · `Q-A`
- [ ] 1,801 · 1,799 · Known Adverse Reactions · hypersensitivity e g allergy has been known to occur in which case discontinue use · DSP000043
- [x] 1,778 · 1,777 · Cautions and Warnings · if symptoms persist or worsen consult a health care practitioner · DSP000017 · `Q-A`
- [ ] 1,498 · 1,495 · Contra-Indications · do not use if you are allergic to plants of the asteraceae compositae daisy family · DSP000016
- [ ] 1,464 · 1,462 · Known Adverse Reactions · hypersensitivity allergy is known to occur in which case discontinue use · DSP000016
- [ ] 1,346 · 1,345 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking blood pressure medication · DSP000379
- [x] 1,326 · 1,324 · Cautions and Warnings · if symptoms persist or worsen or if new symptoms develop discontinue use and consult a health care practitioner · DSP001435 · `Q-A`
- [ ] 1,223 · 1,219 · Known Adverse Reactions · some people may experience drowsiness · DSP000031
- [ ] 1,187 · 1,180 · Known Adverse Reactions · hypersensitivity allergy has been known to occur in which case discontinue use · DSP000025
- [x] 1,049 · 1,046 · Cautions and Warnings · avoid contact with eyes · DSP000004 · `R4b`
- [ ] 1,025 · 1,025 · Cautions and Warnings · ensure to drink enough fluid before during and after exercise · DSP000024
- [ ] 1,025 · 1,025 · Contra-Indications · do not use if you are taking health products that affect blood coagulation e g blood thinners clotting factor replacements acetylsalicylic acid ibuprofen fish oils vitamin e as this may increase the risk of spontaneous bleeding · DSP000026
- [ ] 967 · 966 · Contra-Indications · do not use if you are pregnant · DSP000031
- [ ] 953 · 952 · Cautions and Warnings · consult a health care practitioner prior to use if you have an iron deficiency · DSP000106
- [ ] 951 · 949 · Known Adverse Reactions · some people may experience insomnia anxiety or headaches in which case discontinue use · DSP000026
- [ ] 947 · 940 · Known Adverse Reactions · hypersensitivity such as allergy has been known to occur in which case discontinue use · DSP000017
- [ ] 940 · 940 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking medications for diabetes high blood pressure or seizures · DSP000072
- [ ] 926 · 924 · Known Adverse Reactions · exercise caution if operating heavy machinery driving a motor vehicle or involved in activities requiring mental alertness · DSP000031
- [ ] 881 · 881 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking blood thinners or digoxin · DSP000018
- [x] 880 · 879 · Cautions and Warnings · keep out of the reach of children · DSP000033 · `R4a`
- [x] 880 · 879 · Cautions and Warnings · there is enough drug in this package to seriously harm a child · DSP000217 · `R4a`
- [x] 869 · 868 · Cautions and Warnings · if seal around cap is broken or missing do not use · DSP000272 · `R4a`
- [ ] 868 · 862 · Known Adverse Reactions · people sensitive to nicotinic acid may experience flushing of the skin that is generally mild and transient · DSP000401
- [ ] 845 · 844 · Cautions and Warnings · consult a health care practitioner prior to use if you are breastfeeding · DSP000031
- [ ] 812 · 810 · Cautions and Warnings · consult a health care practitioner prior to use if you have a liver disorder or develop symptoms of liver trouble such as abdominal pain dark urine or jaundice · DSP000106
- [ ] 812 · 804 · Contra-Indications · if you have an immune compromised condition e g · DSP000322 · ⚑ `split`
- [ ] 811 · 810 · Cautions and Warnings · this product is not intended as a substitute for sleep · DSP000072
- [ ] 797 · 797 · Cautions and Warnings · if you have diabetes consult a health care practitioner prior to use · DSP000034
- [ ] 775 · 772 · Contra-Indications · aids lymphoma patients undergoing long term corticosteroid treatment do not use this product · DSP000322
- [ ] 735 · 735 · Cautions and Warnings · consult a health care practitioner prior to use if you are following a low protein diet · DSP000024
- [x] 725 · 724 · Cautions and Warnings · if symptoms persist or worsen consult your health care practitioner · DSP012761 · `Q-A`
- [ ] 709 · 709 · Cautions and Warnings · for adult use only · DSP000002
- [ ] 653 · 651 · Cautions and Warnings · consumption with alcohol other drugs or natural health products with sedative properties is not recommended · DSP000033
- [ ] 652 · 650 · Known Adverse Reactions · zinc supplementation can cause a copper deficiency · DSP000186
- [ ] 641 · 641 · Cautions and Warnings · consult a health care practitioner prior to use if you are pregnant · DSP000030
- [x] 635 · 635 · Cautions and Warnings · consulter un praticien de soins de sant si les sympt mes persistent ou s aggravent · DSP003282 · `Q-A`
- [ ] 631 · 629 · Known Adverse Reactions · hypersensitivity such as allergy has been known to occur in which case discontinue use immediately · DSP000104
- [ ] 621 · 618 · Cautions and Warnings · consumption with alcohol other medications or natural health products with sedative properties is not recommended · DSP000009
- [ ] 609 · 606 · Cautions and Warnings · consult a health care practitioner prior to use if you have stomach ulcers or excess stomach acid · DSP000030
- [ ] 592 · 592 · Cautions and Warnings · consulter un praticien de soins de sant avant d en faire l usage si vous tes enceinte ou si vous allaitez · DSP000188 · ⚑ `French`
- [ ] 585 · 583 · Cautions and Warnings · if you are taking blood thinners consult a health care practitioner prior to use · DSP000236
- [ ] 584 · 582 · Contra-Indications · aids lymphoma patients undergoing long term corticosteroid treatment · DSP000200
- [ ] 582 · 581 · Cautions and Warnings · if symptoms of digestive upset e g diarrhea occur worsen or persist beyond 3 days discontinue use and consult a health care practitioner · DSP000446
- [ ] 577 · 575 · Cautions and Warnings · consumption with natural health products e g bitter orange extract synephrine octopamine ephedra or other drugs e g ephedrine which increase blood pressure is not recommended · DSP000072
- [ ] 570 · 567 · Cautions and Warnings · if irritation persists consult a health care practitioner · DSP000202
- [ ] 568 · 567 · Cautions and Warnings · may result in weight gain · DSP000090
- [ ] 567 · 565 · Cautions and Warnings · consult a health care practitioner prior to use if you have gallstones or a bile duct obstruction · DSP000030
- [ ] 550 · 549 · Known Adverse Reactions · may cause mild gastrointestinal disturbances · DSP000131
- [ ] 544 · 542 · Cautions and Warnings · if you are pregnant or breastfeeding consult a healthcare practitioner before using this product · DSP000105
- [ ] 538 · 538 · Cautions and Warnings · consult a health care practitioner prior to use if you have a liver disorder · DSP000016
- [ ] 532 · 530 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking antidepressant medications · DSP000033
- [ ] 515 · 513 · Known Adverse Reactions · some people may experience mild gastrointestinal bloating constipation or indigestion · DSP000263
- [x] 512 · 510 · Cautions and Warnings · keep away from children · DSP001211 · `R4a`
- [ ] 508 · 508 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking lithium · DSP000072
- [ ] 506 · 504 · Known Adverse Reactions · hypersensitivity has been known to occur in which case discontinue use · DSP000050
- [ ] 504 · 504 · Cautions and Warnings · if you are pregnant or breastfeeding consult your health care practitioner prior to use · DSP002045
- [ ] 500 · 500 · Cautions and Warnings · consult a health care practitioner if you are pregnant or breastfeeding · DSP000348
- [ ] 491 · 489 · Cautions and Warnings · consumption with other caffeine containing products e g medications coffee tea colas cocoa guarana mat is not recommended · DSP000072
- [ ] 478 · 477 · Cautions and Warnings · if you have fever vomiting bloody diarrhoea or severe abdominal pain consult a health care practitioner prior to use · DSP000339
- [ ] 477 · 477 · Cautions and Warnings · consult a health care practitioner prior to use if you are allergic to bee products poplar tree products or balsam of peru · DSP000104
- [ ] 474 · 472 · Known Adverse Reactions · if you experience nausea dizziness headache or an allergic reaction discontinue use · DSP000240
- [ ] 466 · 466 · Contra-Indications · do not use if you have high blood pressure · DSP000081
- [ ] 465 · 464 · Known Adverse Reactions · hypersensitivity such as an allergy has been known to occur in which case discontinue use · DSP000028
- [x] 457 · 457 · Cautions and Warnings · consult a healthcare practitioner if symptoms persist or worsen · DSP000378 · `Q-A`
- [x] 456 · 455 · Cautions and Warnings · if accidental ingestion occurs seek urgent medical attention or contact a poison control center · DSP000240 · `R4a`
- [ ] 445 · 444 · Contra-Indications · do not use if you have an immune compromised condition e g · DSP000263 · ⚑ `split`
- [x] 435 · 434 · Cautions and Warnings · consult a health care practitioner if sleeplessness persists continuously for more than 3 weeks chronic insomnia · DSP000041 · `Q-A`
- [ ] 435 · 435 · Contra-Indications · if you are pregnant or breast feeding do not use this product · DSP000627
- [x] 434 · 433 · Cautions and Warnings · if overdose or accidental ingestion occurs call a poison control center immediately · DSP000033 · `R4a`
- [ ] 434 · 433 · Cautions and Warnings · consult a health care practitioner prior to use if you have a kidney disorder · DSP000105
- [ ] 419 · 419 · Contra-Indications · if you are pregnant do not use this product · DSP000097
- [ ] 403 · 403 · Contra-Indications · if you are pregnant breastfeeding do not use this product · DSP001225
- [ ] 397 · 395 · Contra-Indications · do not use if you have difficulty swallowing · DSP000161
- [ ] 396 · 395 · Known Adverse Reactions · some people may experience gastrointestinal discomfort such as diarrhea · DSP000093
- [ ] 391 · 389 · Cautions and Warnings · consult a health care practitioner prior to use if you have high blood pressure glaucoma and or detrusor instability overactive bladder syndrome · DSP000072
- [ ] 390 · 390 · Cautions and Warnings · consult a health care practitioner prior to use if you have a history of kidney stones · DSP000715
- [x] 387 · 387 · Cautions and Warnings · if swallowed get medical help or contact a poison control center right away · DSP000142 · `R4a`
- [ ] 385 · 378 · Cautions and Warnings · stop use and seek medical attention immediately if you experience dizziness confusion muscle weakness or pain abnormal heart beat and or difficulty breathing · DSP000017
- [ ] 383 · 382 · Cautions and Warnings · consult a health care practitioner prior to use to exclude a diagnosis of prostate cancer · DSP000106
- [x] 383 · 382 · Cautions and Warnings · there is enough iron in this package to seriously harm a child · DSP000441 · `R4a`
- [ ] 371 · 371 · Cautions and Warnings · if you have epilepsy or asthma consult a health care practitioner prior to use · DSP000240
- [ ] 369 · 368 · Contra-Indications · do not use if you have had a heart attack myocardial infarction · DSP000093
- [x] 364 · 364 · Cautions and Warnings · if symptoms worsen consult a health care practitioner · DSP000008 · `Q-A`
- [ ] 361 · 361 · Cautions and Warnings · consult a health care practitioner prior to use if you have any type of acute infection · DSP000081
- [ ] 355 · 355 · Known Adverse Reactions · some people may experience diarrhoea · DSP000162
- [ ] 344 · 342 · Cautions and Warnings · discontinue use and consult a health care practitioner if symptoms of digestive upset e g diarrhoea occur worsen or persist beyond 3 days · DSP000263
- [ ] 344 · 343 · Known Adverse Reactions · nausea vomiting and diarrhoea have been known to occur in which case discontinue use and consult a health care practitioner · DSP000263
- [ ] 342 · 342 · Cautions and Warnings · avoid prolonged exposure to sunlight ultraviolet light uv or uv therapy · DSP000043
- [ ] 341 · 339 · Known Adverse Reactions · may cause temporary gas and or bloating · DSP000161
- [ ] 338 · 337 · Contra-Indications · do not use if you are taking thiazide diuretics cardiac glycosides corticosteroids stimulant laxatives or other medications which may aggravate electrolyte imbalance · DSP000174
- [ ] 337 · 335 · Cautions and Warnings · consult a health care practitioner prior to use if you have a liver disorder or develop symptoms of liver trouble · DSP000097
- [ ] 332 · 332 · Contra-Indications · do not use if you have hypokalemia high blood pressure or a kidney or cardiovascular disorder · DSP000032
- [x] 330 · 328 · Cautions and Warnings · rinse with water to remove · DSP000142 · `R4b`
- [x] 327 · 326 · Cautions and Warnings · use only as directed · DSP000093 · `Q-A`
- [ ] 325 · 325 · Cautions and Warnings · reduce dose or discontinue use if you experience abdominal pain cramps spasms and or diarrhoea · DSP000028
- [ ] 321 · 321 · Cautions and Warnings · if you are breastfeeding consult a health care practitioner prior to use · DSP000099
- [ ] 314 · 312 · Known Adverse Reactions · hypersensitivity is known to occur in which case discontinue use · DSP000046
- [x] 311 · 311 · Cautions and Warnings · when using this product keep out of eyes · DSP000142 · `R4b`
- [ ] 309 · 307 · Cautions and Warnings · consult a health care practitioner prior to use if you have faecal impaction or symptoms such as abdominal pain nausea vomiting or fever · DSP000028
- [ ] 308 · 308 · Cautions and Warnings · take a few hours before or after taking other medications · DSP001043
- [ ] 306 · 306 · Cautions and Warnings · consult a healthcare practitioner prior to use if you are pregnant or breastfeeding · DSP000429
- [ ] 305 · 302 · Cautions and Warnings · discontinue use if excessive skin irritation develops or increases · DSP000202
- [ ] 305 · 305 · Contra-Indications · do not use if you have scleroderma · DSP000207
- [ ] 303 · 302 · Known Adverse Reactions · diuretic effect may occur · DSP000130
- [ ] 300 · 297 · Known Adverse Reactions · rashes and or burning discomfort have been known to occur in which case discontinue use · DSP000050
- [ ] 300 · 299 · Contra-Indications · if you have a milk allergy do not use this product · DSP000092
- [x] 300 · 299 · Cautions and Warnings · avoid contact with eyes if contact occurs rinse thoroughly with water · DSP000202 · `R4b`
- [x] 299 · 298 · Cautions and Warnings · consult a health care practitioner if your cardiovascular condition worsens · DSP000093 · `Q-A`
- [x] 299 · 298 · Cautions and Warnings · do not use if safety seal is broken · DSP002385 · `R4a`
- [x] 298 · 298 · Cautions and Warnings · for health care practitioner dispensing only · DSP000147 · `R4a`
- [ ] 295 · 295 · Cautions and Warnings · consult a health care practitioner immediately if you experience chest pain vomiting or difficulty in swallowing or breathing after taking this product · DSP000161
- [x] 293 · 289 · Known Adverse Reactions · in such a case discontinue use · DSP000094 · `empty`
- [ ] 289 · 288 · Cautions and Warnings · consult a health care practitioner prior to use if you have an auto immune disorder · DSP000263
- [ ] 284 · 284 · Known Adverse Reactions · rare allergic reactions have been known to occur in which case discontinue use · DSP000009
- [x] 284 · 283 · Cautions and Warnings · flammable · DSP000547 · `R4a`
- [x] 282 · 279 · Cautions and Warnings · this product contains milk by products derivatives · DSP000122 · `R4b`
- [ ] 280 · 279 · Cautions and Warnings · if you have high blood pressure consult a health care practitioner prior to use · DSP000096
- [ ] 277 · 276 · Known Adverse Reactions · some people may experience gastrointestinal upset · DSP000136
- [ ] 274 · 274 · Known Adverse Reactions · mild gastrointestinal symptoms nausea vomiting or cramping have been known to occur in which case discontinue use · DSP000009
- [ ] 274 · 273 · Cautions and Warnings · john s wort antidepressants pain killers over the counter cough and cold medication containing dextromethorphan anti nausea medication and anti migraine medication · DSP000113 · ⚑ `split`
- [ ] 269 · 269 · Known Adverse Reactions · if you experience irritability or insomnia discontinue use · DSP000043
- [x] 268 · 268 · Cautions and Warnings · if contact occurs rinse thoroughly with water · DSP003384 · `R4b`
- [ ] 267 · 266 · Contra-Indications · discontinue use if you develop symptoms of liver trouble · DSP000017
- [ ] 267 · 267 · Contra-Indications · do not take if you are pregnant or breastfeeding · DSP000340
- [ ] 263 · 262 · Cautions and Warnings · these may include but are not limited to l tryptophan s adenosylmethionine same st · DSP000207 · ⚑ `split`
- [ ] 261 · 261 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking antiplatelet medication or blood thinners · DSP000545
- [x] 260 · 260 · Cautions and Warnings · if this occurs only one product should be used unless directed by a health care practitioner · DSP000202 · `empty`
- [ ] 259 · 258 · Cautions and Warnings · discontinue use if skin irritation develops or increases · DSP000116
- [ ] 257 · 257 · Known Adverse Reactions · some people may experience diarrhea nausea vomiting and abdominal pain · DSP000113
- [ ] 255 · 255 · Known Adverse Reactions · some people may experience mild gastrointestinal disturbances such as diarrhoea abdominal pain heartburn nausea and vomiting in which case discontinue use · DSP000417
- [ ] 254 · 252 · Cautions and Warnings · consult a health care practitioner prior to use if you suffer from a cardiovascular disease and are attempting an increase in physical activity · DSP000118
- [ ] 253 · 252 · Cautions and Warnings · using other topical acne products at the same time or immediately following use of this product may increase dryness or irritation of the skin · DSP000202
- [ ] 253 · 253 · Cautions and Warnings · consult a health care practitioner prior to use if you have cancer · DSP000736
- [x] 251 · 250 · Cautions and Warnings · if symptoms persist continuously for more than 4 weeks chronic insomnia consult your health care practitioner · DSP000238 · `Q-A`
- [ ] 250 · 250 · Cautions and Warnings · if you have liver or kidney disease consult a health care practitioner prior to use · DSP000340
- [x] 249 · 249 · Cautions and Warnings · store in airtight container protected from light · DSP000692 · `R4a`
- [ ] 247 · 247 · Contra-Indications · if you have bipolar disorder or bipolar spectrum disorder do not use this product · DSP000043
- [ ] 245 · 245 · Contra-Indications · do not use if you have diabetes mellitus in which blood sugar is difficult to regulate · DSP000161
- [ ] 244 · 242 · Cautions and Warnings · discontinue use and consult a health care practitioner if you show signs of weakness oral ulcers or abdominal pain accompanied by severe muscle pain or if you experience skin changes · DSP000113
- [ ] 244 · 244 · Cautions and Warnings · do not use on damaged or broken skin · DSP000142
- [ ] 240 · 240 · Contra-Indications · do not use if you have cvd diabetes metabolic syndrome or insulin resistance · DSP000136
- [ ] 238 · 237 · Cautions and Warnings · do not apply to wounds or damaged skin · DSP000251
- [ ] 237 · 237 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking thiazide diuretics corticosteroids licorice root or other medications or health products which may aggravate electrolyte imbalance · DSP000028
- [ ] 235 · 234 · Cautions and Warnings · consult a health care practitioner prior to use if you have gallstones · DSP000096
- [x] 235 · 233 · Cautions and Warnings · if contact occurs flush eyes with water · DSP000547 · `R4b`
- [ ] 234 · 234 · Cautions and Warnings · consumption with alcohol other medications or health products with sedative properties is not recommended · DSP000041
- [x] 232 · 232 · Cautions and Warnings · if symptoms persist consult a health care practitioner · DSP000001 · `Q-A`
- [ ] 232 · 232 · Cautions and Warnings · if you suffer from an immune system disorder e g · DSP000235 · ⚑ `split`
- [x] 229 · 228 · Cautions and Warnings · store in a cool dry place · DSP001010 · `R4a`
- [ ] 227 · 227 · Cautions and Warnings · for prolonged use consult a health care practitioner · DSP000208
- [ ] 227 · 226 · Cautions and Warnings · consult a health care practitioner prior to use if you have a history of non melanoma skin cancer · DSP000941
- [ ] 225 · 225 · Contra-Indications · if you are pregnant or breastfeeding do not use · DSP000651
- [ ] 224 · 223 · Cautions and Warnings · ensure to adequately hydrate before during and after exercise · DSP000025
- [ ] 224 · 223 · Contra-Indications · do not drive or use machinery for 5 hours after taking melatonin · DSP000291
- [ ] 223 · 223 · Cautions and Warnings · if you are taking one of the following medications consult a health care practitioner prior to use anticoagulant anticonvulsant blood pressure medications immunosuppressive medications sedative hypnotic or psychotropic medications or steroids · DSP000238
- [ ] 222 · 221 · Known Adverse Reactions · may cause a flushing tingling and or prickling sensation of the skin in which case reduce the dose · DSP000105
- [ ] 222 · 220 · Cautions and Warnings · consult a health care practitioner prior to use if you have a renal kidney disease or if you are following a low protein diet · DSP000660
- [ ] 221 · 221 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking carbidopa or drugs supplements with serotonergic activity · DSP000609
- [ ] 220 · 220 · Known Adverse Reactions · hypersensitivity allergy can occur in which case discontinue use · DSP000828
- [ ] 219 · 219 · Cautions and Warnings · if you are pregnant or breastfeeding consult a healthcare practitioner prior to use · DSP000251
- [ ] 219 · 214 · Contra-Indications · if you have broken irritated or sensitive skin do not use this product · DSP001402
- [ ] 218 · 218 · Cautions and Warnings · if you have liver or kidney disease or if you have been instructed to follow a low protein diet consult a health care practitioner prior to use · DSP000215
- [ ] 218 · 217 · Contra-Indications · do not use if you are pregnant or breast feeding · DSP000581
- [ ] 215 · 215 · Cautions and Warnings · consult a health care practitioner prior to use if you have cardiovascular disease or diabetes · DSP000424
- [ ] 214 · 214 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking medications which inhibit peristaltic movement e g opioids loperamide · DSP000446
- [ ] 214 · 211 · Contra-Indications · do not use if you have a history of systemic lupus erythematosus · DSP000446
- [ ] 213 · 213 · Known Adverse Reactions · hypersensitivity such as allergy has been known to occur following inhaled and or ingested psyllium in which case discontinue use · DSP000161
- [ ] 213 · 213 · Cautions and Warnings · consult health care practitioner for prolonged use · DSP024899
- [ ] 212 · 211 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking hormone containing medications such as progesterone preparations oral contraceptives or hormone replacement therapy · DSP000404
- [ ] 212 · 212 · Contra-Indications · if you are pregnant or breastfeeding do not use unless directed by your health care practitioner · DSP028062
- [ ] 210 · 210 · Known Adverse Reactions · this product may cause mild gastrointestinal disturbances · DSP000092
- [ ] 210 · 210 · Cautions and Warnings · consult a health care practitioner prior to use if you have symptoms such as abdominal pain nausea vomiting or fever as these could be signs of abnormal constrictions of the gastrointestinal tract diseases of the oesophagus and or the superior opening of the stomach cardia potential or existing intestinal blockage paralysis of the intestine megacolon faecal impaction inflamed bowel or appendicitis · DSP000161
- [ ] 209 · 207 · Known Adverse Reactions · headaches heartburn bloating and hypersensitivity e g allergy have been known to occur in which case discontinue use · DSP000183
- [ ] 209 · 209 · Contra-Indications · do not use if you are experiencing nausea fever vomiting bloody diarrhoea or severe abdominal pain · DSP000835
- [ ] 208 · 207 · Cautions and Warnings · if you are taking hormone replacement therapy hrt or birth control pills consult a health care practitioner prior to use · DSP000144
- [ ] 207 · 207 · Cautions and Warnings · if you are taking antidepressant medication consult a health care practitioner prior to use · DSP000096
- [ ] 207 · 206 · Cautions and Warnings · consult your health care practitioner prior to use if you are taking medication for cardiovascular diseases erectile dysfunction and or blood thinners · DSP000118
- [ ] 206 · 204 · Contra-Indications · do not use if you have a bile duct obstruction · DSP000016
- [ ] 206 · 206 · Cautions and Warnings · if you are taking antidepressants consult a health care practitioner prior to use · DSP000169
- [x] 206 · 205 · Cautions and Warnings · do not swallow · DSP000790 · `R4b`
- [ ] 206 · 206 · Cautions and Warnings · consumption of goldenseal with alcohol other medications and or natural health products with sedative properties is not recommended · DSP001037
- [ ] 205 · 205 · Cautions and Warnings · if you have allergy to latex or fruits such as avocado banana chestnut passion fruit fig melon mango kiwi pineapple peach and tomato consult a health care practitioner prior to use · DSP000113
- [ ] 202 · 202 · Cautions and Warnings · consult a health care practitioner prior to use if you have a kidney disorder and or diabetes · DSP000024
- [ ] 201 · 201 · Cautions and Warnings · ensure you are up to date on mammograms and gynaecological evaluations prior to use · DSP000097
- [ ] 200 · 200 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking blood thinners or protease inhibitors · DSP000019
- [ ] 199 · 199 · Known Adverse Reactions · hypersensitivity allergy has been known to occur with shellfish if this occurs discontinue use · DSP000021
- [ ] 195 · 191 · Cautions and Warnings · if those symptoms occur discontinue use and consult a health care practitioner · DSP000024 · ⚑ `split`
- [ ] 191 · 189 · Cautions and Warnings · if symptoms of digestive upset e g diarrhoea occur worsen or persist beyond 3 days discontinue use and consult a health care practitioner · DSP000263
- [x] 191 · 190 · Cautions and Warnings · keep away from open flame and sources of heat · DSP000547 · `R4a`
- [ ] 186 · 186 · Known Adverse Reactions · exercise caution if operating heavy machinery driving a motor vehicle or involved in activities requiring mental alertness within 2 hours of consumption · DSP000323
- [ ] 186 · 183 · Cautions and Warnings · consult a health care practitioner prior to use if your goal is to achieve weight loss · DSP000525
- [x] 186 · 185 · Cautions and Warnings · if symptoms persist or worsen or if new symptoms develop discontinue use and consult a health care practitioner or traditional chinese medicine practitioner · DSP011418 · `Q-A`
- [ ] 185 · 184 · Cautions and Warnings · not intended for use by persons under 18 · DSP000906
- [ ] 183 · 183 · Cautions and Warnings · if you have a gastrointestinal lesion ulcer are taking an anticoagulant blood thinner anti inflammatory or antibiotic or are having surgery consult a health care practitioner prior to use · DSP000427
- [ ] 183 · 181 · Cautions and Warnings · discontinue use and consult a health care practitioner if irritation develops · DSP000547
- [ ] 182 · 182 · Cautions and Warnings · consult a health care practitioner for prolonged use · DSP009490
- [ ] 180 · 180 · Known Adverse Reactions · hypersensitivity allergy has been known to occur to acai or plants of the arecaeae family · DSP000094
- [ ] 179 · 179 · Cautions and Warnings · if you have one of the following conditions consult a health care practitioner prior to use asthma cardiovascular disease chronic kidney disease depression diabetes or hypoglycaemia hormonal disorder immune system disease liver disease migraine or seizure disorders · DSP000238
- [ ] 178 · 178 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking cardiac glycosides such as digitalis digoxin or blood pressure medication · DSP000019
- [ ] 178 · 177 · Known Adverse Reactions · some people may experience diarrhea · DSP000975
- [ ] 176 · 176 · Cautions and Warnings · avoid exposure of applied area s to the sun · DSP000240
- [ ] 176 · 176 · Contra-Indications · do not use if you are taking immunosuppressive drugs · DSP000386
- [ ] 175 · 174 · Cautions and Warnings · if you suffer from any psychological disorder and or condition such as frequent anxiety or depression consult a healthcare practitioner prior to use · DSP000169
- [x] 175 · 96 · Known Adverse Reactions · none · DSP003975 · `empty`
- [ ] 174 · 174 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking immunosuppressants · DSP000328
- [ ] 174 · 174 · Contra-Indications · if you have heart disease high or low blood pressure kidney or liver disorder diabetes or edema swelling of hands face and feet or are taking products containing diuretics do not use · DSP000824
- [ ] 173 · 172 · Known Adverse Reactions · may cause digestive problems · DSP000072
- [ ] 172 · 171 · Cautions and Warnings · consult a health care practitioner prior to use if you have a kidney disorder or are taking cardiac medications such as cardiac glycosides or antiarrhythmic medications · DSP000046
- [ ] 172 · 172 · Contra-Indications · do not use if you are experiencing a sudden change in bowel habits that has persisted for more than 2 weeks undiagnosed rectal bleeding or failure to defaecate following the use of another laxative product · DSP000161
- [ ] 171 · 171 · Cautions and Warnings · consult a health care practitioner for use beyond 6 weeks · DSP000968
- [ ] 170 · 170 · Contra-Indications · do not use if you currently have or previously had breast cancer and or breast tumours or if you have a predisposition to breast cancer as indicated by an abnormal mammogram and or biopsy or a family member with breast cancer · DSP000097
- [ ] 170 · 170 · Cautions and Warnings · if you are taking prescription medication consult a healthcare practitioner prior to use as resveratrol may alter the effectiveness of these medications · DSP001143
- [x] 169 · 168 · Cautions and Warnings · consult a health care practitioner if symptoms worsen or if laxative effect does not occur within seven days · DSP000515 · `Q-A`
- [x] 168 · 168 · Cautions and Warnings · do not use if seal is broken · DSP001116 · `R4a`
- [ ] 168 · 167 · Cautions and Warnings · if you have serious or major conditions any type of acute infection deficiency or excess consult a health care practitioner prior to use · DSP007554
- [x] 167 · 166 · Cautions and Warnings · consult a health care practitioner if migraine frequency increases and associated nausea and vomiting persist or worsen · DSP000379 · `Q-A`
- [ ] 167 · 166 · Cautions and Warnings · if you have a gastrointestinal lesion ulcer are taking an anticoagulant blood thinner or an anti inflammatory or are having surgery consult a health care practitioner prior to use · DSP000529
- [ ] 166 · 163 · Cautions and Warnings · do not use if pregnant or nursing · DSP001035
- [ ] 165 · 165 · Cautions and Warnings · consult a health care practitioner prior to use if you have liver or kidney disease or if you have been instructed to follow a low protein diet · DSP000263
- [ ] 165 · 165 · Cautions and Warnings · if you are taking prescription medication consult a health care practitioner prior to use as resveratrol may alter the effectiveness of these medications · DSP000737
- [ ] 163 · 163 · Cautions and Warnings · if you have a liver disease a kidney disease or a seizure disorder consult a healthcare practitioner prior to use · DSP000324
- [x] 160 · 160 · Cautions and Warnings · consult a healthcare practitioner if symptoms worsen or last for more than 7 days · DSP000213 · `Q-A`
- [x] 160 · 160 · Cautions and Warnings · do not bandage · DSP000251 · `R4b`
- [x] 160 · 159 · Cautions and Warnings · if symptoms persist or worsen discontinue use and consult a health care practitioner · DSP000742 · `Q-A`
- [ ] 160 · 160 · Cautions and Warnings · folate supplementation can mask a vitamin b12 deficiency · DSP001889
- [ ] 159 · 159 · Known Adverse Reactions · loose stools flatulence diarrhea and abdominal discomfort have been reported · DSP000113
- [x] 159 · 159 · Cautions and Warnings · avoid contact with the eyes · DSP000547 · `R4b`
- [x] 155 · 83 · Contra-Indications · n a · DSP001286 · `empty`
- [ ] 154 · 153 · Known Adverse Reactions · some people may experience constipation diarrhoea and or vomiting · DSP000788
- [ ] 154 · 154 · Cautions and Warnings · avoid using two 2 hours prior to or until four 4 hours after taking other medications · DSP000941
- [ ] 152 · 152 · Cautions and Warnings · if rash occurs discontinue use and consult a health care practitioner · DSP000142
- [ ] 150 · 150 · Cautions and Warnings · consult a health care practitioner prior to use if you are obese or have cardiovascular disease cvd risk factors e g high blood pressure high cholesterol and or triglycerides · DSP000525
- [ ] 149 · 149 · Known Adverse Reactions · hypersensitivity has been known to occur · DSP000777
- [x] 148 · 148 · Cautions and Warnings · avoid contact with eyes and mucous membranes · DSP000121 · `R4b`
- [ ] 147 · 147 · Contra-Indications · do not use if you are allergic to anethole or plants of the apiaceae carrot family · DSP000016
- [ ] 146 · 146 · Cautions and Warnings · do not exceed recommended dose · DSP000897
- [ ] 145 · 145 · Cautions and Warnings · if you are taking any other medications or natural health products consult a health care practitioner prior to use as black pepper piperine may alter their effectiveness · DSP000417
- [ ] 145 · 145 · Cautions and Warnings · do not exceed recommended dosage · DSP000861
- [ ] 143 · 143 · Cautions and Warnings · allergic reactions have been known to occur in which case discontinue use · DSP000883
- [ ] 143 · 143 · Cautions and Warnings · consult a health care practitioner prior to use if you have a hormonal disorder diabetes liver or kidney disease cerebral palsy seizure disorders migraine depression and or hypertension or if you are taking blood pressure or sedative hypnotic medications · DSP001535
- [ ] 142 · 142 · Cautions and Warnings · discontinue use and consult a health care practitioner if you experience breast pain discomfort and or tenderness or if you experience a recurrence of menstruation and or uterine spotting · DSP000097
- [ ] 142 · 142 · Known Adverse Reactions · if you experience chest pain vomiting or difficulty swallowing or breathing after taking the product seek immediate medical attention · DSP000113
- [ ] 142 · 142 · Known Adverse Reactions · laxative effect may occur in which case discontinue use · DSP000272
- [ ] 140 · 140 · Cautions and Warnings · consult a health care practitioner prior to use if you have nausea fever vomiting bloody diarrhoea or severe abdominal pain · DSP000263
- [ ] 140 · 140 · Cautions and Warnings · consult a health care practitioner prior to use if you have cardiovascular disease · DSP000427
- [ ] 140 · 140 · Cautions and Warnings · discontinue use if allergic reaction occurs · DSP001517
- [ ] 139 · 139 · Known Adverse Reactions · hypersensitivity allergy may occur in which case discontinue use · DSP000106
- [ ] 138 · 138 · Cautions and Warnings · if you are taking immunosuppressants consult a health care practitioner prior to use · DSP000791
- [ ] 138 · 138 · Cautions and Warnings · do not exceed the recommended daily dose · DSP001031
- [x] 136 · 136 · Cautions and Warnings · consult a health care practitioner if symptoms worsen or persist · DSP000016 · `Q-A`
- [ ] 136 · 135 · Cautions and Warnings · if you have liver or gall bladder diseases and or intestinal obstruction consult a health care practitioner prior to use · DSP000129
- [ ] 136 · 136 · Cautions and Warnings · if you have nausea fever vomiting bloody diarrhoea or severe abdominal pain consult a health care practitioner prior to use · DSP000263
- [ ] 135 · 135 · Contra-Indications · do not use if you have liver or gall bladder disorders and or bowel obstruction · DSP003503
- [x] 135 · 135 · Cautions and Warnings · consult a traditional chinese medicine practitioner or your health care practitioner if symptoms persist or worsen · DSP012319 · `Q-A`
- [ ] 134 · 133 · Cautions and Warnings · caffeine has been shown to reduce blood flow to the heart muscle during exercise which might lead to cardiovascular complications such as chest pain and irregular heartbeat even in healthy individuals · DSP000024
- [ ] 134 · 133 · Cautions and Warnings · consult a health care practitioner prior to use if you have depression and or related diseases · DSP000148
- [ ] 133 · 132 · Cautions and Warnings · if you have kidney stones consult a health care practitioner prior to use · DSP000279
- [ ] 133 · 132 · Cautions and Warnings · consult a health care practitioner prior to use if you are undergoing hormone replacement therapy hrt or taking birth control medication · DSP000446
- [ ] 132 · 132 · Contra-Indications · according to tcm do not use in cases of yin deficiency with heat signs heat excess or in the absence of significant qi deficiency · DSP002867
- [ ] 132 · 132 · Cautions and Warnings · consult a health care practitioner prior to use if you are taking other medications · DSP003586
- [ ] 131 · 131 · Cautions and Warnings · consult a health care practitioner prior to use if you have high blood pressure · DSP000059
- [ ] 131 · 130 · Contra-Indications · do not exceed the recommended dose · DSP000998
- [ ] 130 · 130 · Cautions and Warnings · if you have a progressive systemic disease such as tuberculosis collagenosis multiple sclerosis aids and or hiv infection consult a health care practitioner prior to use · DSP000113
- [ ] 130 · 130 · Contra-Indications · do not use with other potassium containing supplements or with potassium containing salt substitutes · DSP003291
- [ ] 128 · 128 · Cautions and Warnings · crohn s disease myasthenia gravis multiple sclerosis rheumatoid arthritis systemic lupus erythematosus hiv aids etc or if you are taking immunosuppressants consult a health care practitioner prior to use · DSP000316
- [x] 128 · 126 · Cautions and Warnings · this product has come into contact with milk and soy · DSP000462 · `R4b`
- [ ] 128 · 128 · Cautions and Warnings · if rash or irritation occurs discontinue use · DSP003079
- [ ] 127 · 127 · Contra-Indications · if you are taking antibiotics do not use this product · DSP000279
- [x] 127 · 127 · Cautions and Warnings · do not use if the cap or seal is damaged · DSP000355 · `R4a`
- [ ] 126 · 126 · Cautions and Warnings · if you have fever vomiting bloody diarrhea or severe abdominal pain consult a health care practitioner prior to use · DSP000951
- [ ] 125 · 125 · Cautions and Warnings · if you experience sweating paleness chills headache dizziness and or confusion discontinue use and consult a healthcare practitioner as these may be symptoms of serious low blood sugar · DSP001899
- [ ] 125 · 125 · Cautions and Warnings · consulter un praticien de la sant avant l usage si vous souffrez de maladie du foie d pilepsie · DSP042042 · ⚑ `French`
- [x] 125 · 125 · Cautions and Warnings · ne pas laisser la port e des enfants · DSP042042 · `R4a`
- [ ] 124 · 123 · Contra-Indications · do not use if you have abnormal constrictions of the gastrointestinal tract potential or existing intestinal blockage atonic bowel appendicitis inflammatory colon disease e g · DSP000028
- [ ] 123 · 123 · Known Adverse Reactions · hypersensitivity allergy has been known to occur in such a case discontinue use · DSP000446
- [ ] 123 · 123 · Cautions and Warnings · consult a health care practitioner before use if you are pregnant or breastfeeding consult a health care practitioner if symptoms persist or worsen · DSP017381
- [ ] 122 · 121 · Cautions and Warnings · consult a health care practitioner prior to use if you have stomach ulcers or inflammation · DSP000024
- [ ] 122 · 121 · Contra-Indications · if you are taking nitroglycerin do not use this product · DSP000279
- [ ] 122 · 122 · Cautions and Warnings · consult a health care practitioner prior to use if you have blood pressure problems · DSP002966
- [x] 121 · 121 · Cautions and Warnings · discontinue use and consult a health care practitioner if symptoms persist or worsen · DSP000263 · `Q-A`
- [ ] 121 · 121 · Cautions and Warnings · if you have an autoimmune disorder consult a health care practitioner prior to use · DSP000791
- [ ] 119 · 119 · Cautions and Warnings · if you are pregnant of breastfeeding consult a health care practitioner prior to use · DSP000236
- [ ] 119 · 119 · Cautions and Warnings · discontinue use and consult a health care practitioner if you experience breast pain discomfort and or tenderness · DSP001210
- [ ] 119 · 119 · Contra-Indications · do not use product during pregnancy and breastfeeding · DSP013009
- [x] 118 · 118 · Cautions and Warnings · external use only · DSP000240 · `Q-A`
- [ ] 118 · 118 · Cautions and Warnings · consult a health care practitioner prior to use if you are pregnant or breast feeding · DSP000526
