/**
 * Préfixe une route ou ressource avec la `base` configurée dans `astro.config.mjs`
 * pour garantir le bon fonctionnement sur GitHub Pages (ex. /CZ.ceram/...).
 */
export function withBase(path: string): string {
  const base = import.meta.env.BASE_URL.replace(/\/+$/, '');
  const clean = path.replace(/^\/+/, '');
  return clean ? `${base}/${clean}` : `${base}/`;
}
