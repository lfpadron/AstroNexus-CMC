import { defineConfig } from 'astro/config';
import { loadInstitution } from './src/lib/institution.mjs';

const institution = loadInstitution();

export default defineConfig({
  output: 'static',
  outDir: process.env.SITE_OUTPUT_DIR ?? './dist',
  publicDir: process.env.INSTITUTION_PUBLIC_DIR ?? './public',
  site: institution.mode === 'PUBLICATION' ? institution.domain.value : undefined,
  trailingSlash: 'always',
  i18n: { defaultLocale: 'es-MX', locales: ['es-MX'], routing: { prefixDefaultLocale: false } },
});
