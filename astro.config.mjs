import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://olepicard.github.io',
  base: '/CZ.ceram',
  output: 'static',
  build: {
    assets: '_assets',
  },
});
