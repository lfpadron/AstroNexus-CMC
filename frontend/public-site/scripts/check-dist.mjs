import { readdirSync, readFileSync, statSync } from 'node:fs';
import { resolve, relative, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

export function inspectOutput(directory) {
  const findings = [];
  const files = [];
  function visit(path) {
    for (const name of readdirSync(path)) {
      const file = resolve(path, name);
      if (statSync(file).isDirectory()) visit(file);
      else {
        files.push({ path: relative(directory, file).replaceAll('\\', '/'), bytes: statSync(file).size });
        if (!['.html', '.css', '.svg', '.png', '.jpg', '.jpeg', '.webp', '.avif', '.ico', '.txt'].includes(extname(file))) findings.push(`Tipo de archivo no previsto: ${name}`);
        if (['.html', '.css', '.svg', '.txt'].includes(extname(file))) {
          const text = readFileSync(file, 'utf8');
          if (/DJANGO_SECRET_KEY|DATABASE_PASSWORD|POSTGRES_PASSWORD|BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|restore_check_|astronexus_owner|\.env(?:["'<\s]|$)|<form\b|<script\b/i.test(text)) findings.push(`Contenido privado o captura/script no permitido: ${name}`);
          if (/\b(?:src|href)=["'](?:https?:)?\/\//i.test(text) || /url\(["']?https?:/i.test(text)) findings.push(`Dependencia o enlace externo en DEMO: ${name}`);
        }
      }
    }
  }
  visit(directory);
  return { status: findings.length ? 'FAIL' : 'PASS', files, total_bytes: files.reduce((sum, file) => sum + file.bytes, 0), findings };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const result = inspectOutput(fileURLToPath(new URL('../dist/', import.meta.url)));
  console.log(JSON.stringify(result, null, 2));
  process.exitCode = result.findings.length ? 1 : 0;
}
