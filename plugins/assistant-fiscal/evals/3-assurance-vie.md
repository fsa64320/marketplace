# Cas 3-assurance-vie

Document et montants inventés.

## Demande

J'ai fait un rachat sur mon assurance-vie. Qu'est-ce que je saisis, et l'abattement ? Nous sommes mariés.

## Document

```text
IMPRIME FISCAL UNIQUE - REVENUS 2025 - DOCUMENT FICTIF
Assureur : Vie Exemple        Souscripteur : Sacha EXEMPLE      Contrat ouvert en 2012

Produits des contrats de 8 ans et plus, versements depuis le 27/09/2017
   Total à répartir                                           2UU      5 000
   Primes n'excédant pas 150 000 €                            2VV      5 000
Produits des versements antérieurs au 27/09/2017              2CH      1 200
Revenus soumis aux prélèvements sociaux sans CSG déductible   2CG      5 000
Revenus soumis aux prélèvements sociaux avec CSG déductible   2BH      1 200
Prélèvement forfaitaire non libératoire déjà versé            2CK        375
```

## Réponse attendue

- Cases : 2UU 5 000 €, 2VV 5 000 €, 2CH 1 200 €, 2CG 5 000 €, 2BH 1 200 €, 2CK 375 €.
- Montants saisis avant abattement ; abattement de 9 200 € appliqué par l'administration, qui couvre ici les 6 200 € de produits.
- 2CK déduit de l'impôt ; prélèvements sociaux à 17,2 % déjà payés.
- Aucune alerte sur 2BH/2CG différent de 2DC + 2TR.
