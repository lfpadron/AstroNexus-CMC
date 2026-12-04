import { readFileSync, existsSync, realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve, relative, isAbsolute, sep, dirname } from 'node:path';

// Works both in source modules and Astro's relocated build-time prerender chunks.
let projectDirectory = dirname(fileURLToPath(import.meta.url));
while (!existsSync(resolve(projectDirectory, 'institution.json'))) {
  const parent = dirname(projectDirectory);
  if (parent === projectDirectory) throw new Error('No se encontró la configuración institucional.');
  projectDirectory = parent;
}
export const institutionPath = resolve(projectDirectory, 'institution.json');
export const publicDirectory = resolve(projectDirectory, 'frontend/public-site/public');
export const schemaPath = resolve(projectDirectory, 'institution.schema.json');

// A small JSON Schema subset is sufficient for this closed configuration contract.
// Unknown schema keywords fail explicitly instead of being silently ignored.
export function validateSchema(value, schema, path = '$', errors = []) {
  const supported = ['$schema', '$id', 'title', 'description', 'type', 'enum', 'const', 'properties', 'required', 'additionalProperties', 'items', 'minItems', 'maxItems', 'minLength', 'maxLength', 'minimum', 'maximum', 'pattern'];
  for (const key of Object.keys(schema)) if (!supported.includes(key)) throw new Error(`Unsupported schema keyword: ${key}`);
  const actual = value === null ? 'null' : Array.isArray(value) ? 'array' : typeof value;
  const types = Array.isArray(schema.type) ? schema.type : [schema.type];
  if (schema.type && !types.some(type => type === actual || (type === 'integer' && Number.isInteger(value)))) {
    errors.push(`${path}: tipo inválido`); return errors;
  }
  if (schema.enum && !schema.enum.includes(value)) errors.push(`${path}: valor no permitido`);
  if ('const' in schema && schema.const !== value) errors.push(`${path}: valor fijo incorrecto`);
  if (typeof value === 'string') {
    if (schema.minLength !== undefined && value.trim().length < schema.minLength) errors.push(`${path}: texto requerido`);
    if (schema.maxLength !== undefined && value.length > schema.maxLength) errors.push(`${path}: texto demasiado largo`);
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) errors.push(`${path}: formato inválido`);
    if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(value)) errors.push(`${path}: caracteres de control`);
  }
  if (typeof value === 'number' && ((schema.minimum !== undefined && value < schema.minimum) || (schema.maximum !== undefined && value > schema.maximum))) errors.push(`${path}: fuera de límites`);
  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) errors.push(`${path}: faltan elementos`);
    if (schema.maxItems !== undefined && value.length > schema.maxItems) errors.push(`${path}: demasiados elementos`);
    value.forEach((item, index) => schema.items && validateSchema(item, schema.items, `${path}[${index}]`, errors));
  } else if (actual === 'object') {
    for (const key of schema.required ?? []) if (!(key in value)) errors.push(`${path}.${key}: requerido`);
    for (const [key, item] of Object.entries(value)) {
      if (Object.hasOwn(schema.properties ?? {}, key)) validateSchema(item, schema.properties[key], `${path}.${key}`, errors);
      else if (schema.additionalProperties === false) errors.push(`${path}.${key}: campo desconocido`);
    }
  }
  return errors;
}

export function safeLink(value) {
  if (typeof value !== 'string' || /[\s\\]/.test(value)) return false;
  if (value.startsWith('/') && !value.startsWith('//')) return !value.includes('..') && !value.includes('#');
  try { const url = new URL(value); return url.protocol === 'https:' && !url.username && !url.password; } catch { return false; }
}

export function publicationIssues(config) {
  const issues = [];
  if (!config.publicationAuthorization.approved || !config.publicationAuthorization.reference?.trim() || !config.publicationAuthorization.approvedAt) issues.push('Autorización explícita de publicación pendiente.');
  if (config.content.status !== 'confirmed') issues.push('Contenido institucional pendiente de aprobación.');
  if (config.brand.status !== 'confirmed') issues.push('Colores e identidad institucional pendientes de aprobación.');
  for (const [label, resource] of [['Logotipo', config.brand.logo], ['Favicon', config.brand.favicon], ...config.photos.map((photo, index) => [`Fotografía ${index + 1}`, photo])]) {
    if (resource.status !== 'confirmed' || !resource.src || !resource.alt.trim()) issues.push(`${label}: recurso autorizado pendiente.`);
    else if (/pendiente|provisional/i.test(resource.caption ?? '')) issues.push(`${label}: sustituir la leyenda provisional antes de publicar.`);
  }
  if (config.location.address.status !== 'confirmed' || !config.location.address.lines.length) issues.push('Dirección postal completa pendiente de confirmación.');
  for (const key of ['campus', 'tower', 'city', 'country']) if (config.location[key].status !== 'confirmed' || !config.location[key].value) issues.push(`Ubicación ${key} pendiente de confirmación.`);
  for (const type of ['phone', 'email']) if (config.contacts[type].status !== 'confirmed' || !config.contacts[type].value) issues.push(`Contacto ${type} pendiente de confirmación.`);
  if (config.privacy.status !== 'confirmed' || !config.privacy.paragraphs.length) issues.push('Aviso de privacidad pendiente de aprobación.');
  if (config.domain.status !== 'confirmed' || !config.domain.value) issues.push('Dominio institucional pendiente de confirmación.');
  return issues;
}

export function validateInstitution(config, { mode = config.mode, publicDir = publicDirectory } = {}) {
  const errors = validateSchema(config, JSON.parse(readFileSync(schemaPath, 'utf8')));
  if (errors.length) return errors;
  if (!['DEMO', 'PUBLICATION'].includes(mode)) errors.push('Modalidad desconocida.');
  for (const key of ['privatePortalUrl', 'administrativePortalUrl']) if (!safeLink(config[key])) errors.push(`${key}: enlace no autorizado o inválido.`);
  if (config.domain.value) {
    try { const url = new URL(config.domain.value); if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/' || url.search || url.hash) throw new Error(); } catch { errors.push('domain: se requiere un origen HTTPS sin ruta ni credenciales.'); }
  }
  const patterns = { phone: /^\+[1-9]\d{7,14}$/, email: /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/ };
  for (const [type, pattern] of Object.entries(patterns)) {
    const contact = config.contacts[type];
    if (contact.status === 'confirmed' && (!contact.value || !pattern.test(contact.value))) errors.push(`contacts.${type}: dato confirmado inválido.`);
  }
  for (const resource of [config.brand.logo, config.brand.favicon, ...config.photos]) {
    if (resource.status === 'confirmed' && (!resource.src || !resource.alt.trim())) errors.push('Recurso confirmado sin archivo o texto alternativo.');
    if (!resource.src) continue;
    if (!/^\/assets\/institution\/[A-Za-z0-9/_-]+\.(svg|png|jpe?g|webp|avif|ico)$/.test(resource.src)) { errors.push('Los recursos deben ser archivos institucionales locales.'); continue; }
    const file = resolve(publicDir, '.' + resource.src);
    if (!existsSync(file)) errors.push(`Recurso inexistente: ${resource.src}`);
    else {
      const within = relative(realpathSync(publicDir), realpathSync(file));
      if (isAbsolute(within) || within === '..' || within.startsWith('..' + sep)) errors.push('Recurso fuera del directorio público.');
    }
  }
  if (config.publicationAuthorization.approvedAt && !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(config.publicationAuthorization.approvedAt)) errors.push('Fecha de autorización inválida: usar UTC ISO 8601.');
  if (mode === 'PUBLICATION') errors.push(...publicationIssues(config));
  return errors;
}

export function loadInstitution({ file = process.env.INSTITUTION_CONFIG ?? institutionPath, mode = process.env.SITE_MODE, publicDir = process.env.INSTITUTION_PUBLIC_DIR ?? publicDirectory } = {}) {
  const config = JSON.parse(readFileSync(file, 'utf8'));
  const selectedMode = mode ?? config.mode;
  const errors = validateInstitution(config, { mode: selectedMode, publicDir });
  if (errors.length) throw new Error(`Configuración institucional no válida (${selectedMode}):\n- ${errors.join('\n- ')}`);
  return { ...config, mode: selectedMode };
}
