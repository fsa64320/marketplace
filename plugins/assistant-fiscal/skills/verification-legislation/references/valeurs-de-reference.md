# Valeurs de référence

| Revenus couverts | Déclaration | Dernière vérification |
|---|---|---|
| 2025 | 2026 | 2026-12-31 (barème : 2026-10-18) |
| 2026 | 2027 | 2026-12-31 |

Ces valeurs sont un point de départ, jamais une réponse. Le skill `verification-legislation` les confirme, ou les remplace, pour l'année demandée avant tout usage. Prends la colonne de l'année des revenus, pas celle de la déclaration.

## Barème de l'impôt sur le revenu (par part)

| Taux | Revenus 2025 | Revenus 2026 |
|---|---|---|
| 0 % | jusqu'à 11 600 € | jusqu'à 11 855 € |
| 11 % | de 11 601 € à 29 579 € | de 11 856 € à 30 230 € |
| 30 % | de 29 580 € à 84 577 € | de 30 231 € à 86 438 € |
| 41 % | de 84 578 € à 181 917 € | de 86 439 € à 185 919 € |
| 45 % | au-delà de 181 917 € | au-delà de 185 919 € |

Sources : revenus 2025, loi n° 2026-103 (loi de finances 2026), OpenFisca `impot_revenu.bareme_ir_depuis_1945.bareme` au 01/01/2025 ; revenus 2026, loi n° 2026-1330 du 30/12/2026 (loi de finances 2027), economie.gouv.fr « Particuliers : ce qui change au 1er janvier 2027 ».

## Prélèvements sociaux (PS) et PFU

| Revenu | PS revenus 2025 | PS revenus 2026 | PFU (12,8 % + PS) |
|---|---|---|---|
| Dividendes, intérêts | 17,2 % | 18,6 % | 30 % en 2025, 31,4 % en 2026 |
| Plus-values mobilières | 18,6 % | 18,6 % | 31,4 % |
| Location meublée non professionnelle (LMNP) | 18,6 % | 18,6 % | — |
| Revenus fonciers (location nue), plus-values immobilières | 17,2 % | 17,2 % | — |
| Assurance-vie, PEL / CEL | 17,2 % | 17,2 % | selon le contrat |

Origine : LFSS 2026, art. 12, CSG de 9,2 % à 10,6 %. La hausse vise les revenus du patrimoine dès 2025 et les produits de placement depuis le 01/01/2026, hors exclusions des deux dernières lignes. La CSG déductible reste à 6,8 points.

Sources : impots.gouv.fr, brochure pratique 2026, « Nouveautés » ; service-public.gouv.fr, fiche F2329. Pour la LMNP 2025, le taux se déduit de la règle de la brochure (revenu du patrimoine, absent des exclusions) ; F2329 ne donne le taux que pour 2026.

## Option barème pour les revenus du capital (case 2OP)

Globale pour l'année ; abattement de 40 % sur les dividendes seulement au barème ; 6,8 points de CSG déductibles l'année suivante. Intéressante en général si la TMI est de 0 % ou 11 %.

Irrévocable jusqu'aux revenus 2025. À partir des revenus 2026, le contribuable peut y renoncer après coup, dans le délai de réclamation (loi de finances 2026, art. 126 ; CGI, art. 200 A). L'année de départ vient de la presse spécialisée : **à confirmer** sur une source officielle.

## Plafonds et seuils

| Dispositif | Revenus 2025 | Revenus 2026 |
|---|---|---|
| Micro-foncier | revenus fonciers bruts ≤ 15 000 €, abattement 30 % | inchangé |
| Déficit foncier imputable sur le revenu global | 10 700 € par an ; 21 400 € avec rénovation énergétique | inchangé, majoration prolongée jusqu'au 31/12/2027 |
| PER, plafond de déduction des versements | 10 % des revenus professionnels 2024, de 4 637 € à 37 094 € | 10 % des revenus professionnels 2025, de 4 710 € à 37 680 € |
| PER, report des plafonds non utilisés | 3 ans | 5 ans |
| PER, versements à partir de 70 ans | déductibles | non déductibles |
| Micro-BIC location meublée longue durée | 50 %, recettes ≤ 77 700 € | 50 %, recettes ≤ 83 600 € |
| Micro-BIC meublé de tourisme classé, chambres d'hôtes | 50 %, recettes ≤ 77 700 € | 50 %, recettes ≤ 83 600 € |
| Micro-BIC meublé de tourisme non classé | 30 %, recettes ≤ 15 000 € | inchangé |
| Dons | 66 % (limite 20 % du revenu imposable) ; 75 % pour l'aide aux personnes en difficulté jusqu'à 2 000 € | inchangé |
| Frais de scolarité (collège, lycée, supérieur) | réduction de 61 €, 153 €, 183 € | supprimée |
| Abattement de 10 % sur les pensions | plafond de 4 439 € par foyer | plafond de 1 000 € par foyer, anciennes règles maintenues pour certains retraités non imposables |

Valeurs non revérifiées pour les revenus 2026 :

| Dispositif | Valeur |
|---|---|
| IFI | patrimoine immobilier net taxable > 1 300 000 € |
| PEA / PEA-PME | 150 000 € / 225 000 € cumulés ; exonération d'IR après 5 ans |
| Emploi à domicile | crédit 50 %, dépenses ≤ 12 000 € (majorations possibles) |
| Garde d'enfant de moins de 6 ans hors domicile | crédit 50 %, dépenses ≤ 3 500 € par enfant |
| Service des impôts | 0809 401 401 |

## Règles d'application

- **Micro-foncier et SCPI** : un foyer qui ne détient que des parts de SCPI est exclu du micro-foncier ; il doit aussi louer un bien nu en direct. Avec des SCPI seules, pas de 2044 : le revenu net, diminué des intérêts d'emprunt personnels, va en 4BA (notice 2044 de 2026).
- **Déficit foncier** : les intérêts d'emprunt ne s'imputent que sur les revenus fonciers des dix années suivantes. Le plafond de 21 400 € suppose un passage de la classe E, F ou G à A, B, C ou D, et ne vaut qu'à hauteur des travaux éligibles (loi de finances 2026, art. 47 ; décret n° 2026-1062).
- **LMNP au réel** : amortissements déduits réintégrés dans la plus-value à la revente (cessions depuis le 15/02/2025). Pour les exercices clos à partir de 2027, donc hors revenus 2026 : amortissement plafonné à 2,5 % et 10 000 € par an, ou 1,5 % et 5 000 € en meublé de tourisme ; plus de report des amortissements non déduits, sauf les anciens, déductibles jusqu'au 31/12/2036 (loi de finances 2027).

## À vérifier chaque année

- Loi de finances et LFSS de l'année de déclaration : barème, taux de PS, plafonds, dispositifs créés ou supprimés.
- Notice de la déclaration 2042 de l'année : intitulé et numéro des cases (2DC, 2TS, 2BH, 2CA, 4BL, 8TK, 4EA…). Celle des revenus 2026 paraît au printemps 2027.
- Dispositifs à date d'échéance : déficit foncier majoré (31/12/2027), réductions d'impôt temporaires.
