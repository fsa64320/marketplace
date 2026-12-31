---
name: optimisation-fiscale
description: >
  Compare les régimes fiscaux et chiffre les leviers légaux d'économie d'impôt
  adaptés à la situation de l'utilisateur : PFU ou barème, PER, déficit foncier,
  PEA, LMNP, dons, crédits d'impôt. Utiliser quand l'utilisateur cherche à payer
  moins d'impôt ou à choisir entre deux régimes : "optimiser ma fiscalité",
  "quel régime est le plus avantageux", "est-ce que je dois cocher la case 2OP",
  "PFU ou barème progressif", "réduire mes impôts", "placement défiscalisant",
  "PEA ou compte-titres", "LMNP réel ou micro", "SCI à l'IS ou à l'IR",
  "micro-foncier ou régime réel", "combien verser sur mon PER",
  "faire du déficit foncier pour baisser mes impôts".
---

# Optimisation fiscale

## Ce que ce skill fait

Il part de la situation réelle du foyer, retient les deux ou trois leviers qui s'y appliquent et chiffre l'économie de chacun.

## Étapes

1. Établis la situation : TMI (ou revenu imposable et nombre de parts), nature et montant des revenus du capital, revenus fonciers, versements PER possibles et, pour un PER, âge du souscripteur. Pose en une seule question ce qui manque ; sans TMI, ne chiffre rien.
2. Applique d'abord le skill `verification-legislation` du plugin : il fixe l'année des revenus et produit la fiche de vérification qui donne chaque taux, seuil et numéro de case à utiliser. Chiffre uniquement avec ses valeurs.
3. Retiens dans la liste ci-dessous uniquement les leviers qui s'appliquent au foyer, au plus trois.
4. Chiffre chaque levier retenu avec `scripts/calcul_fiscal.py`, jamais de tête. Lance-le depuis le dossier de ce skill ; `--annee` est l'année des revenus fixée à l'étape 2, `--revenu` le revenu net imposable du foyer sans les revenus étudiés. Ajoute `--couple` pour une imposition commune et `--parent-isole` pour la case T.

   | Question | Commande |
   |---|---|
   | Impôt et tranche du foyer | `python3 scripts/calcul_fiscal.py impot --annee 2026 --revenu 45000 --parts 1` |
   | PFU ou barème | `python3 scripts/calcul_fiscal.py capital --annee 2026 --revenu 45000 --parts 1 --dividendes 4000 --interets 0 --plus-values 0` |
   | Versement PER | `python3 scripts/calcul_fiscal.py per --annee 2026 --revenu 45000 --parts 1 --versement 2000 --plafond 5000 --age 40` |
   | Micro-foncier ou réel | `python3 scripts/calcul_fiscal.py foncier --annee 2026 --revenu 45000 --parts 1 --loyers 9000 --charges 3000 --interets 1000` (`--scpi-seules`, `--renovation-energetique` selon le cas) |
   | LMNP micro ou réel | `python3 scripts/calcul_fiscal.py meuble --annee 2026 --revenu 45000 --parts 1 --recettes 9000 --charges 3000 --amortissements 4000 --type longue_duree` |

   - Si la fiche de vérification donne une autre valeur que `baremes.json`, copie ce fichier hors du plugin, corrige la copie et passe-la avec `--baremes`.
   - Code de sortie 2 : une donnée est refusée ou l'année manque ; lis le message et corrige, ne calcule pas à sa place.
   - Reprends la ligne « Non pris en compte » dans les limites de ta réponse. Si le foyer est dans un de ces cas, dis que le chiffre ne vaut pas pour lui.
   - Pour un levier sans commande (PEA, SCI, dons), ou si tu ne peux pas exécuter Python, pose le calcul et signale qu'il est fait à la main.
5. Donne pour chaque levier l'action concrète : case, formulaire, date limite ou démarche.
6. Réponds dans ce format (les taux de l'exemple sont illustratifs).

**Situation** : TMI 30 %, 4 000 € de dividendes, 2 000 € de versements PER possibles.

| Levier | Calcul | Économie estimée | Action |
|---|---|---|---|
| Rester au PFU | barème : 720 € d'IR, moins 82 € de CSG déductible, soit 638 € ; PFU : 512 € | 126 € en restant au PFU | ne pas cocher 2OP |
| Versement PER | impôt avant versement moins impôt après, 2 000 € déductibles | 600 € | verser avant le 31/12, déclarer en 6NS |

**Limites** : estimation indicative, hors quotient familial et autres revenus ; consultez un expert-comptable pour une situation complexe.

## Leviers

1. **Option barème (2OP) ou PFU** : compare IR au barème (dividendes × 60 % × TMI, autres revenus × TMI) et IR au PFU (12,8 %) ; les PS sont dus dans les deux cas, mais au barème 6,8 points de CSG sont déductibles l'année suivante. L'option est globale pour l'année ; irrévocable jusqu'aux revenus 2025, elle peut être retirée après coup à partir des revenus 2026.
2. **PER** : versements déductibles dans la limite du plafond indiqué sur l'avis d'imposition ; économie = impôt avant versement moins impôt après versement. Ne la remplace pas par « versement × TMI », faux dès que la déduction fait changer de tranche. À partir de 70 ans, les versements faits depuis le 01/01/2026 ne sont plus déductibles : ne retiens pas ce levier. Rappelle la sortie imposée.
3. **Déficit foncier** : régime réel obligatoire ; imputation sur le revenu global dans la limite donnée par la fiche, hors intérêts d'emprunt ; les intérêts et le surplus se reportent dix ans sur les revenus fonciers. Le bien doit rester loué trois ans.
4. **PEA** : exonération d'IR après cinq ans, PS dus. Face au compte-titres, l'avantage porte sur l'IR et la capitalisation sans impôt.
5. **LMNP** : compare micro-BIC (abattement selon le type de location) et réel (charges et amortissements). Pour les exercices clos à partir de 2027, applique au réel le plafond d'amortissement de la fiche avant de comparer. Signale la réintégration des amortissements dans la plus-value à la revente.
6. **SCI à l'IS ou à l'IR** : l'IS permet l'amortissement et un taux réduit, mais la plus-value de cession est taxée sur la valeur nette comptable et les distributions supportent le PFU.
7. **Dons, emploi à domicile, garde d'enfants** : réduction ou crédit selon les taux de la fiche de vérification.

## Ce que ce skill ne fait pas

- L'explication d'un dispositif sans arbitrage à faire : c'est `expert-fiscal-qa`.
- La lecture des montants d'un IFU ou d'un relevé SCPI : c'est `analyse-document-fiscal`.
- La saisie de la déclaration case par case : c'est `guide-declaration`.
