/**
 * Pipeline d'optimisation et de recadrage d'images pour CZ.Ceram.
 *
 * Parcourt `raw-images/<categorie>/`, ignore les dossiers commençant par `_` ou `.`
 * (ex. `_a-trier`), génère des fichiers WebP optimisés dans `public/images/catalog/` :
 *   - `<nom>-sm.webp` : vignette galerie 4:5 (600x750), recadrée avec `sharp.strategy.attention`
 *   - `<nom>-lg.webp` : version zoom desktop (largeur max 1600 px, ratio d'origine conservé)
 * Produit ensuite `src/data/catalog.json`.
 */

import fs from 'node:fs/promises';
import path from 'node:path';
import sharp from 'sharp';

const RAW_DIR = path.resolve('raw-images');
const PUBLIC_CATALOG_DIR = path.resolve('public', 'images', 'catalog');
const DATA_FILE = path.resolve('src', 'data', 'catalog.json');
const METADATA_FILE = path.resolve('src', 'data', 'pieces-metadata.json');

const IMAGE_EXTENSIONS = new Set(['.jpg', '.jpeg', '.png', '.webp', '.avif', '.tiff']);
const SM_WIDTH = 600;
const SM_HEIGHT = 750; // Ratio 4:5 portrait
const LG_MAX_WIDTH = 1600;
const WEBP_QUALITY = 82;

const CATEGORY_LABELS = {
  soliflores: 'Soliflores',
  bols: 'Bols',
  cylindres: 'Cylindres',
  vases: 'Vases',
  tasses: 'Tasses',
  assiettes: 'Assiettes',
  pichets: 'Pichets',
  sculptures: 'Sculptures',
};

function formatCategoryName(slug) {
  const normalized = slug.toLowerCase();
  if (CATEGORY_LABELS[normalized]) {
    return CATEGORY_LABELS[normalized];
  }
  return normalized
    .replace(/[-_]+/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function naturalSort(a, b) {
  return a.localeCompare(b, 'fr', { numeric: true, sensitivity: 'base' });
}

function sortCategoryEntries(files) {
  return [...files].sort((a, b) => {
    const aIsCover = path.parse(a).name.toLowerCase() === 'cover';
    const bIsCover = path.parse(b).name.toLowerCase() === 'cover';
    if (aIsCover && !bIsCover) return -1;
    if (!aIsCover && bIsCover) return 1;
    return naturalSort(a, b);
  });
}

function buildPieceTitle(categoryName, index, baseName) {
  if (baseName.toLowerCase() === 'cover') {
    return `${categoryName} — Pièce principale`;
  }
  return `${categoryName} — Pièce n° ${index + 1}`;
}

async function loadPieceMetadata() {
  try {
    const raw = await fs.readFile(METADATA_FILE, 'utf8');
    return JSON.parse(raw);
  } catch {
    return {};
  }
}

function enrichPieceInfo(id, categoryName, index, baseName, metadataMap) {
  const custom = metadataMap[id] || {};
  return {
    title: custom.title || buildPieceTitle(categoryName, index, baseName),
    description:
      custom.description ||
      `Pièce artisanale de la série ${categoryName.toLowerCase()}, façonnée à la main en petite série.`,
    technique: custom.technique || 'Tournage ou modelage en grès',
    glaze: custom.glaze || 'Émail minéral d’atelier',
    details: custom.details || 'Cuisson haute température',
  };
}

async function generateDemoCatalog() {
  const demoCategories = [
    { slug: 'soliflores', name: 'Soliflores', tones: ['#D9CFC1', '#C8BEB0'] },
    { slug: 'bols', name: 'Bols', tones: ['#CFC7BA', '#BFB5A5'] },
    { slug: 'cylindres', name: 'Cylindres', tones: ['#C4C9C2', '#AEB5AC'] },
  ];

  const pieceMetadata = await loadPieceMetadata();
  await fs.rm(PUBLIC_CATALOG_DIR, { recursive: true, force: true });
  await fs.mkdir(PUBLIC_CATALOG_DIR, { recursive: true });

  const categories = [];

  for (const cat of demoCategories) {
    const outDir = path.join(PUBLIC_CATALOG_DIR, cat.slug);
    await fs.mkdir(outDir, { recursive: true });
    const items = [];

    for (let i = 0; i < 2; i += 1) {
      const base = i === 0 ? 'cover' : `photo-${i + 1}`;
      const fill = cat.tones[i % cat.tones.length];
      const svg = `
        <svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1500" viewBox="0 0 1200 1500">
          <rect width="1200" height="1500" fill="#EFECE6"/>
          <rect x="260" y="340" width="680" height="820" rx="340" fill="${fill}"/>
          <text x="600" y="1340" text-anchor="middle" font-family="Georgia, serif" font-size="44" fill="#6E6A64">
            ${cat.name} (démo)
          </text>
        </svg>
      `;
      const buf = Buffer.from(svg);
      const smName = `${base}-sm.webp`;
      const lgName = `${base}-lg.webp`;

      const smMeta = await sharp(buf)
        .resize(SM_WIDTH, SM_HEIGHT, { fit: 'cover', position: sharp.strategy.attention })
        .webp({ quality: WEBP_QUALITY })
        .toFile(path.join(outDir, smName));

      const lgMeta = await sharp(buf)
        .resize({ width: LG_MAX_WIDTH, withoutEnlargement: true })
        .webp({ quality: WEBP_QUALITY })
        .toFile(path.join(outDir, lgName));

      const id = `${cat.slug}-${base}`;
      const info = enrichPieceInfo(id, cat.name, i, base, {});
      items.push({
        id,
        title: info.title,
        description: info.description,
        technique: info.technique,
        glaze: info.glaze,
        details: info.details,
        alt: `${cat.name} en grès artisanal — visuel de démonstration ${i + 1}`,
        sm: `images/catalog/${cat.slug}/${smName}`,
        lg: `images/catalog/${cat.slug}/${lgName}`,
        smWidth: smMeta.width,
        smHeight: smMeta.height,
        lgWidth: lgMeta.width,
        lgHeight: lgMeta.height,
        isCover: i === 0,
      });
    }

    categories.push({
      slug: cat.slug,
      name: cat.name,
      count: items.length,
      cover: items[0],
      items,
    });
  }

  return {
    generatedAt: new Date().toISOString(),
    demoMode: true,
    categories,
  };
}

async function optimizeCatalog() {
  let dirEntries = [];
  try {
    dirEntries = await fs.readdir(RAW_DIR, { withFileTypes: true });
  } catch {
    dirEntries = [];
  }

  const categoryDirs = dirEntries
    .filter((entry) => entry.isDirectory() && !entry.name.startsWith('_') && !entry.name.startsWith('.'))
    .map((entry) => entry.name)
    .sort(naturalSort);

  if (categoryDirs.length === 0) {
    console.log('[optimize-images] Aucun sous-dossier exploitable dans raw-images/ -> génération du mode démonstration.');
    const demoData = await generateDemoCatalog();
    await fs.mkdir(path.dirname(DATA_FILE), { recursive: true });
    await fs.writeFile(DATA_FILE, JSON.stringify(demoData, null, 2), 'utf8');
    console.log(`[optimize-images] Catalogue démo écrit dans ${path.relative(process.cwd(), DATA_FILE)}`);
    return;
  }

  const pieceMetadata = await loadPieceMetadata();
  await fs.rm(PUBLIC_CATALOG_DIR, { recursive: true, force: true });
  await fs.mkdir(PUBLIC_CATALOG_DIR, { recursive: true });

  const categories = [];

  for (const slug of categoryDirs) {
    const srcCatDir = path.join(RAW_DIR, slug);
    const files = (await fs.readdir(srcCatDir, { withFileTypes: true }))
      .filter((entry) => entry.isFile() && IMAGE_EXTENSIONS.has(path.extname(entry.name).toLowerCase()))
      .map((entry) => entry.name);

    if (files.length === 0) {
      continue;
    }

    const sortedFiles = sortCategoryEntries(files);
    const outCatDir = path.join(PUBLIC_CATALOG_DIR, slug);
    await fs.mkdir(outCatDir, { recursive: true });

    const categoryName = formatCategoryName(slug);
    const items = [];

    for (let i = 0; i < sortedFiles.length; i += 1) {
      const fileName = sortedFiles[i];
      const baseName = path.parse(fileName).name;
      const srcPath = path.join(srcCatDir, fileName);

      const smFile = `${baseName}-sm.webp`;
      const lgFile = `${baseName}-lg.webp`;
      const smPath = path.join(outCatDir, smFile);
      const lgPath = path.join(outCatDir, lgFile);

      // Vignette galerie 4:5 (600x750) centrée par attention, EXIF redressé puis supprimé.
      // Si la source est carrée ou paysage (ex. assiettes/bols 1:1), on prolonge légèrement
      // les marges haut/bas par copie des bords pour atteindre le ratio 4:5 sans rogner les anses/bords.
      const baseSharp = sharp(srcPath).rotate();
      const meta = await baseSharp.metadata();
      const srcW = meta.width || SM_WIDTH;
      const srcH = meta.height || SM_HEIGHT;

      let smInput = sharp(srcPath).rotate();
      if (srcW / srcH > SM_WIDTH / SM_HEIGHT + 0.02) {
        const neededH = Math.round((srcW * SM_HEIGHT) / SM_WIDTH);
        const padTotal = Math.max(0, neededH - srcH);
        const padTop = Math.floor(padTotal / 2);
        const padBottom = padTotal - padTop;
        const paddedBuf = await smInput
          .extend({
            top: padTop,
            bottom: padBottom,
            extendWith: 'copy',
          })
          .toBuffer();
        smInput = sharp(paddedBuf);
      }

      const smInfo = await smInput
        .resize(SM_WIDTH, SM_HEIGHT, {
          fit: 'cover',
          position: sharp.strategy.attention,
        })
        .webp({ quality: WEBP_QUALITY, effort: 4 })
        .toFile(smPath);

      // Version desktop/zoom : ratio d'origine conservé, largeur max 1600 px
      const lgInfo = await sharp(srcPath)
        .rotate()
        .resize({
          width: LG_MAX_WIDTH,
          withoutEnlargement: true,
        })
        .webp({ quality: WEBP_QUALITY, effort: 4 })
        .toFile(lgPath);

      const isCover = i === 0;
      const id = `${slug}-${baseName}`;
      const info = enrichPieceInfo(id, categoryName, i, baseName, pieceMetadata);
      items.push({
        id,
        title: info.title,
        description: info.description,
        technique: info.technique,
        glaze: info.glaze,
        details: info.details,
        alt: `${info.title} — ${info.glaze}`,
        sm: `images/catalog/${slug}/${smFile}`,
        lg: `images/catalog/${slug}/${lgFile}`,
        smWidth: smInfo.width,
        smHeight: smInfo.height,
        lgWidth: lgInfo.width,
        lgHeight: lgInfo.height,
        isCover,
      });

      console.log(
        `[OK] ${slug}/${fileName} -> ${smFile} (${smInfo.width}x${smInfo.height}), ${lgFile} (${lgInfo.width}x${lgInfo.height})`,
      );
    }

    categories.push({
      slug,
      name: categoryName,
      count: items.length,
      cover: items[0],
      items,
    });
  }

  if (categories.length === 0) {
    console.log('[optimize-images] Aucune image trouvée -> génération du mode démonstration.');
    const demoData = await generateDemoCatalog();
    await fs.mkdir(path.dirname(DATA_FILE), { recursive: true });
    await fs.writeFile(DATA_FILE, JSON.stringify(demoData, null, 2), 'utf8');
    return;
  }

  const catalog = {
    generatedAt: new Date().toISOString(),
    demoMode: false,
    categories,
  };

  await fs.mkdir(path.dirname(DATA_FILE), { recursive: true });
  await fs.writeFile(DATA_FILE, JSON.stringify(catalog, null, 2), 'utf8');
  console.log(
    `[optimize-images] Terminé : ${categories.length} catégories, ${categories.reduce((n, c) => n + c.count, 0)} pièces -> src/data/catalog.json`,
  );
}

optimizeCatalog().catch((err) => {
  console.error('[optimize-images] Erreur :', err);
  process.exit(1);
});
