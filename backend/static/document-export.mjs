const XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
export const MAX_BYTES = 25 * 1024 * 1024;

export function validatePackage(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.length < 22 || view.getUint32(0, true) !== 0x04034b50) return false;
  let end = bytes.length - 22;
  while (end >= Math.max(0, bytes.length - 65557) && view.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0 || view.getUint32(end, true) !== 0x06054b50 || end + 22 + view.getUint16(end + 20, true) !== bytes.length) return false;
  let offset = view.getUint32(end + 16, true);
  const names = new Set();
  const count = view.getUint16(end + 10, true);
  if (!count || count > 2000 || view.getUint16(end + 4, true) || view.getUint16(end + 6, true)) return false;
  for (let index = 0; index < count; index++) {
    if (offset + 46 > end || view.getUint32(offset, true) !== 0x02014b50) return false;
    const length = view.getUint16(offset + 28, true);
    const next = offset + 46 + length + view.getUint16(offset + 30, true) + view.getUint16(offset + 32, true);
    if (next > end) return false;
    names.add(new TextDecoder().decode(bytes.subarray(offset + 46, offset + 46 + length)));
    offset = next;
  }
  return offset === end && ['[Content_Types].xml', 'xl/workbook.xml', 'xl/worksheets/sheet1.xml'].every(name => names.has(name));
}

export async function receiveWorkbook(response, origin) {
  if (!response.ok || response.redirected || new URL(response.url).origin !== origin ||
      response.headers.get('Content-Type')?.split(';')[0] !== XLSX ||
      !response.headers.get('Content-Disposition')?.startsWith('attachment;') ||
      !/^[a-f0-9]{64}$/.test(response.headers.get('X-Export-SHA256') || '') || !response.body) {
    throw new Error('Export unavailable');
  }
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES) throw new Error('Export limit');
      chunks.push(value);
    }
  } catch (error) {
    await reader.cancel();
    throw error;
  } finally { reader.releaseLock(); }
  const blob = new Blob(chunks, { type: XLSX });
  const bytes = new Uint8Array(await blob.arrayBuffer());
  if (!validatePackage(bytes)) throw new Error('Invalid workbook');
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), byte => byte.toString(16).padStart(2, '0')).join('');
  if (digest !== response.headers.get('X-Export-SHA256')) throw new Error('Incomplete workbook');
  return blob;
}

export function bindExport(form) {
  const message = form.querySelector('[data-export-status]');
  const button = form.querySelector('button[type="submit"]');
  let busy = false;
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || !form.checkValidity()) return;
    busy = true;
    message.textContent = '';
    message.setAttribute('role', 'status');
    message.textContent = 'Generando reporte Excel…';
    button.disabled = true;
    form.setAttribute('aria-busy', 'true');
    const controller = new AbortController();
    const deadline = setTimeout(() => controller.abort(), 45000);
    let objectUrl;
    try {
      const action = new URL(form.getAttribute('action') || location.href, location.href);
      if (action.origin !== location.origin) throw new Error('Invalid action');
      const response = await fetch(action, { method: 'POST', mode: 'cors', credentials: 'same-origin', referrerPolicy: 'no-referrer', cache: 'no-store', body: new FormData(form), signal: controller.signal });
      const blob = await receiveWorkbook(response, location.origin);
      objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = 'lectura-documental.xlsx';
      document.body.append(link);
      link.click();
      link.remove();
      message.textContent = 'Reporte Excel generado correctamente.';
    } catch {
      message.setAttribute('role', 'alert');
      message.textContent = 'No se pudo generar y verificar el reporte. Revise los filtros, sus permisos y su conexión antes de volver a intentarlo.';
    } finally {
      clearTimeout(deadline);
      if (objectUrl) setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
      form.removeAttribute('aria-busy');
      button.disabled = false;
      busy = false;
    }
  });
}

if (typeof document !== 'undefined') document.querySelectorAll('[data-document-export]').forEach(bindExport);
