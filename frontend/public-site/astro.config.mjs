import { defineConfig } from 'astro/config';

export default defineConfig({
  output: 'static',
  i18n: { defaultLocale: 'es-MX', locales: ['es-MX'], routing: { prefixDefaultLocale: false } },
});
