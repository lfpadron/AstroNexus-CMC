import { loadInstitution } from '../src/lib/institution.mjs';

try {
  const config = loadInstitution({ mode: process.argv[2] ?? process.env.SITE_MODE });
  console.log(`Configuración ${config.mode}: válida. Esto no constituye autorización institucional ni despliegue.`);
} catch (error) { console.error(error.message); process.exitCode = 1; }
