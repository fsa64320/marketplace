---
name: analyse-document-fiscal
description: >
  Analyse un ou plusieurs documents fiscaux fournis (IFU, relevé fiscal SCPI,
  attestation assurance-vie, relevé PEA), extrait les montants, les consolide par
  case de la 2042 et produit une synthèse avec guide de saisie. Utiliser quand
  l'utilisateur partage ou mentionne un document fiscal reçu : "analyse mon IFU",
  "lis mon relevé fiscal SCPI", "que signifie cette case de mon IFU",
  "j'ai reçu un document de ma banque", "IFU Boursorama", "relevé Linxea",
  "attestation fiscale", "document Amundi", "relevé de situation",
  "synthèse fiscale de mes documents".
---

# Analyse de document fiscal

## Ce que ce skill fait

Il lit les documents fiscaux de l'utilisateur, en extrait chaque montant déclarable et le place dans la bonne case, sans jamais inventer de chiffre.

## Étapes

1. Si l'utilisateur mentionne un document sans le joindre, demande-le avant d'aller plus loin. Écarte les notices et guides de déclaration : ils n'ont pas de montants personnels.
2. Demande si le foyer loue un bien nu en direct quand un relevé SCPI est fourni et que tu ne le sais pas : le micro-foncier n'est possible que dans ce cas.
3. Lance l'extraction sur chaque PDF, depuis le dossier de ce skill, avec un même fichier `montants.json` placé dans un dossier temporaire hors du plugin et hors de tout dépôt :

   `python3 scripts/extraire_releve.py "IFU banque.pdf" --document "IFU banque, titulaire 1" --json /tmp/releves/montants.json`

   Ajoute `--regime micro` si le foyer est au micro-foncier. Relancer un document remplace ses montants.
4. Traite chaque sortie :
   - code 0 : compare chaque montant à la colonne « Ligne lue ». Le libellé doit être celui de la case, sinon rouvre le PDF à la page indiquée ;
   - « Cases imprimées sans montant » : ces cases sont vides sur le document. N'y mets jamais le montant d'une ligne voisine ;
   - « à trancher » ou ligne ⚠️ : rouvre le PDF à la page indiquée, choisis d'après le libellé, corrige `montants.json` et dis-le dans la réponse ;
   - code 3 : le document est scanné ou son texte est illisible. Ouvre-le avec l'outil de lecture, relève les cases à l'œil et ajoute-les à `montants.json`, un objet par montant : `{"document": "IFU banque B", "case": "2DC", "montant": 1200.50}`, avec `null` pour un montant illisible. Signale dans la réponse que ce document a été lu à l'œil.
5. Pour chaque document, note l'émetteur, le titulaire, l'année des revenus et le type. Relève aussi ce que le script ne lit pas : ventilation par pays (2047), valeur IFI des parts, attestation d'intérêts d'emprunt personnels. Les lignes `L111` à `L114` du script sont les totaux de la 2044 : reporte-les en 4BA sans 2044 si le foyer n'a que des SCPI.
6. Additionne les cases avec `python3 ../optimisation-fiscale/scripts/calcul_fiscal.py totaux --fichier /tmp/releves/montants.json`, reprends ses totaux et son détail, puis supprime `montants.json` : il contient des données personnelles. Pour une case « Incomplet », demande le montant à l'utilisateur. Une case absente de tous les documents vaut `0,00 €` avec le statut `— Non concerné`.
7. Applique le skill `verification-legislation` du plugin : il fixe l'année des revenus et produit la fiche de vérification qui donne chaque taux, seuil et numéro de case à utiliser. Passe-lui l'année de revenus relevée à l'étape 5.
8. Produis la réponse en suivant `assets/format-reponse.md` : les 12 blocs, dans l'ordre. Un bloc sans objet (2044, 2047, 2074, IFI, PEA) se réduit à sa phrase « non applicable ». Chiffre le bloc 11 avec les commandes `impot` et `capital` du même script ; omets-le si le revenu imposable ou le nombre de parts manque.
9. Formate chaque montant `X XXX,XX €` (espace pour les milliers, virgule décimale).
10. Termine toujours par le bloc 12 (mise en garde).

## Règles

- Distingue les deux mécanismes des revenus étrangers : crédit d'impôt égal à l'impôt français (4BL et 8TK) et exonération avec taux effectif (4EA). Les revenus 4EA ne sont pas imposés en France mais relèvent le taux appliqué aux autres revenus.
- Signale que 8TK et 4EA sont rarement pré-remplies.
- Tout taux, seuil ou numéro de case de ta réponse vient de la fiche de vérification, jamais de ta mémoire ni des exemples du gabarit.

## Ce que ce skill ne fait pas

- Le parcours complet de déclaration sur impots.gouv.fr, revenus salariaux et charges compris : c'est `guide-declaration`.
- Le choix entre régimes ou la recherche d'économies d'impôt : c'est `optimisation-fiscale`.
- Une question fiscale sans document à analyser : c'est `expert-fiscal-qa`.
