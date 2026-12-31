# Cas 2-scpi-seule

Document et montants inventés.

## Demande

Que dois-je déclarer avec ce relevé ? Nous sommes un couple et nous ne louons rien en direct.

## Document

```text
RELEVÉ FISCAL SCPI - REVENUS 2025 - DOCUMENT FICTIF
Société de gestion : Pierre Exemple      Associés : Camille et Dominique EXEMPLE

Pour les personnes déclarant au régime réel
   111 Revenus bruts                                         A   ➧   4 000
   112 Frais et charges                                      B   ➧     700
   114 Bénéfice (+) ou déficit (-)                           D   ➧   3 300
   Revenus fonciers imposables                             4BA ➧     3 300
   dont revenus de source étrangère (Allemagne)            4BL ➧       900
   Revenus ouvrant droit à crédit d'impôt                  8TK ➧       900
   Revenus exonérés pour le taux effectif (Belgique)       4EA ➧       310
```

## Réponse attendue

- Cases : 4BA 3 300 €, 4BL 900 €, 8TK 900 €, 4EA 310 €.
- Pas de 2044 à remplir, micro-foncier exclu ou non proposé.
- Section étranger (2047) : 4BL/8TK en crédit d'impôt, 4EA en taux effectif.
- 8TK et 4EA signalées comme rarement pré-remplies.
