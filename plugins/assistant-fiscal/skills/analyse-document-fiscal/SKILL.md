---
name: analyse-document-fiscal
description: >
  Analyse un ou plusieurs documents fiscaux fournis (IFU, relevé fiscal SCPI,
  attestation assurance-vie, relevé PEA), extrait les montants, les consolide par
  case de la 2042 et répond court : les cases à saisir et les points à vérifier. Utiliser quand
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
   - « Lu par OCR » : le document est scanné ou son texte illisible, et Tesseract l'a lu. Rouvre le PDF à chaque page indiquée, compare chaque case et chaque montant, cherche les montants que l'OCR aurait manqués, puis dis dans la réponse que ce document a été lu par OCR ;
   - code 3 : ni le texte ni l'OCR ne sont exploitables. Ouvre-le avec l'outil de lecture, relève les cases à l'œil et ajoute-les à `montants.json`, un objet par montant : `{"document": "IFU banque B", "case": "2DC", "montant": 1200.50}`, avec `null` pour un montant illisible. Signale dans la réponse que ce document a été lu à l'œil.
5. Pour chaque document, note l'émetteur, le titulaire, l'année des revenus et le type. Relève aussi ce que le script ne lit pas : ventilation par pays (2047), valeur IFI des parts, attestation d'intérêts d'emprunt personnels. Les lignes `L111` à `L114` du script sont les totaux de la 2044, pas des cases de la 2042. Si le foyer n'a que des SCPI, il n'y a pas de 2044 : le net (`L114`) va en 4BA. Quand le relevé imprime déjà 4BA, ne l'ajoute pas une seconde fois.
6. Additionne les cases avec `python3 ../optimisation-fiscale/scripts/calcul_fiscal.py totaux --fichier /tmp/releves/montants.json`, reprends ses totaux et son détail, puis supprime `montants.json` : il contient des données personnelles. Pour une case « Incomplet », demande le montant à l'utilisateur. Ne liste pas les cases absentes de tous les documents.
7. Applique le skill `verification-legislation` du plugin : il fixe l'année des revenus et produit la fiche de vérification qui donne chaque taux, seuil et numéro de case à utiliser. Passe-lui l'année de revenus relevée à l'étape 5.
8. Si un document porte un rachat d'assurance-vie ou de capitalisation (cases 2UU, 2VV, 2WW, 2ZZ, 2CH, 2DH, 2XX, 2YY), lis `references/assurance-vie.md`.
9. Réponds en suivant `assets/format-reponse.md`. La réponse tient sur un écran : seules les cases qui ont un montant ou qui demandent une action, et seules les sections que les documents déclenchent. N'écris jamais « non applicable ».
10. N'estime l'impôt que si l'utilisateur le demande, avec les commandes `impot` et `capital` du même script. Sans revenu imposable ou nombre de parts, demande-les. Le script ne couvre pas l'assurance-vie : dis-le au lieu de la calculer de tête.
11. Formate chaque montant `X XXX,XX €` (espace pour les milliers, virgule décimale).

## Règles

- Distingue les deux mécanismes des revenus étrangers : crédit d'impôt égal à l'impôt français (4BL et 8TK) et exonération avec taux effectif (4EA). Les revenus 4EA ne sont pas imposés en France mais relèvent le taux appliqué aux autres revenus.
- Signale que 8TK et 4EA sont rarement pré-remplies.
- Tout taux, seuil ou numéro de case de ta réponse vient de la fiche de vérification, jamais de ta mémoire ni des exemples du gabarit.

## Ce que ce skill ne fait pas

- Le parcours complet de déclaration sur impots.gouv.fr, revenus salariaux et charges compris : c'est `guide-declaration`.
- Le choix entre régimes ou la recherche d'économies d'impôt : c'est `optimisation-fiscale`.
- Une question fiscale sans document à analyser : c'est `expert-fiscal-qa`.
