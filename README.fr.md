# Format DataJot

**Version 1.0 en préparation** · [English](README.md) · [Licence Apache-2.0](LICENSE)

Un fichier `.datajot` regroupe les données disponibles localement sur un appareil. Il conserve les mesures, les séries, leurs catégories et unités, les réglages de visualisation et les graphiques enregistrés. La lecture reste possible hors ligne, sans compte iCloud et sans l’application.

La spécification est en cours de définition. La prise en charge par l’application reste à valider.

## Retrouver ses mesures sans DataJot

1. Téléchargez [l’archive fictive Maison](examples/home.datajot). Renommez une copie en `Maison.zip` et ouvrez-la.
2. Ouvrez `series.json` dans un éditeur de texte et cherchez « Salon ». Le champ `measurementsFile` indique `measurements/room.jsonl`.
3. Chaque ligne représente une mesure. Les deux dernières contiennent la même date et la même température de 21,375 °C. Les deux saisies doivent être conservées.
4. Suivez `unitRef` dans `units.json`, puis la clé de stockage `unit` dans `subunits.json` pour retrouver le symbole de l’unité.

L’exemple contient aussi une série vide, une mesure sans série, des seuils, des réglages partagés et un graphique dont une source a disparu. Le [fichier CSV attendu](examples/measurements.csv) illustre la récupération des six mesures. Conservez l’archive complète pour préserver les liens et les réglages.

**L’archive est lisible en clair.** Gardez vos sauvegardes privées. Si la synchronisation est incomplète, des données peuvent exister uniquement sur un autre appareil. Une validation réussie vérifie la cohérence du fichier et ne garantit pas la présence de toutes les données du compte.

## Ressources techniques

- [Spécification de référence en anglais](specifications/1.0/README.md)
- [Dictionnaire des onze types de données](specifications/1.0/model.md)
- [Schéma JSON](specifications/1.0/schema.json)
- [Installation et utilisation du lecteur Python](README.md#validate-and-recover)
- [Licence Apache-2.0](LICENSE) pour la documentation, les exemples et les outils
