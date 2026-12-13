# CZ.Ceram — Site vitrine de céramique artisanale

Site statique minimaliste conçu avec **Astro** et **Sharp**, prêt pour un déploiement gratuit sur **GitHub Pages** (`https://olepicard.github.io/CZ.ceram`).

## Structure du projet

- `raw-images/` : photos sources classées par catégorie (`soliflores/`, `vases/`, `bols/`, `assiettes/`, `cylindres/`). Les dossiers commençant par `_` (ex. `_a-trier/`) sont ignorés lors de la génération du site.
- `scripts/optimize-images.mjs` : génère automatiquement les vignettes 4:5 (`-sm.webp`, 600 px) et les vues zoom haute définition (`-lg.webp`, max 1600 px) dans `public/images/catalog/`, puis met à jour `src/data/catalog.json`.
- `src/data/exhibitions.json` : agenda des marchés de potiers, expositions et points de vente.
- `src/pages/` : pages du site (`index.astro`, `creations/[category].astro`, `atelier.astro`, `expositions.astro`, `contact.astro`, `mentions-legales.astro`).

---

## Ajouter de nouvelles photos

1. Placez vos nouvelles photos (`.jpg`, `.png`, `.webp`) dans le sous-dossier correspondant de `raw-images/` (ou créez un nouveau sous-dossier en minuscules sans accents ni espaces, ex. `raw-images/tasses/`).
   - Nommez `cover.jpg` la photo représentative d'une catégorie (sinon la première image par ordre alphabétique est choisie automatiquement).
2. Exécutez l'optimisation :
   ```bash
   npm run optimize
   ```
3. Prévisualisez le résultat localement :
   ```bash
   npm run dev
   ```

*(Astuce : si vous partez de photos en vrac dans `photos-vrac/`, le script Python `crop_catalog.py` est également présent pour préparer les recadrages vers `raw-images/`.)*

---

## Personnaliser vos informations

- **Nom / Coordonnées / SIRET** : complétez les champs `[Prénom Nom]`, `[Numéro SIRET]`, `[Adresse]`, `[Email]` dans `src/pages/mentions-legales.astro` et `src/pages/contact.astro`.
- **Instagram** : remplacez `[compte-instagram]` dans `src/components/Footer.astro` et `src/pages/contact.astro`.
- **Formulaire de contact** : créez une clé gratuite sur [Web3Forms](https://web3forms.com) et remplacez `[VOTRE_CLE_WEB3FORMS]` dans `src/pages/contact.astro` (ou utilisez votre URL Formspree).
- **Expositions & points de vente** : éditez directement `src/data/exhibitions.json`.

---

## Publier sur GitHub Pages

Le dépôt contient le workflow `.github/workflows/deploy.yml` : à chaque `git push` sur la branche `main`, GitHub Actions exécute `npm run build` (optimisation des images + génération Astro) et déploie le site sur GitHub Pages.

Commandes locales pour publier une mise à jour :

```bash
npm run optimize
git add .
git commit -m "Mise à jour du catalogue"
git push
```

Dans les réglages du dépôt GitHub (**Settings → Pages**), vérifiez simplement que **Source** est réglé sur **GitHub Actions**.
