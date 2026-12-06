// Explicit local review option. Publication retains the institutional HTTPS/link policy.
export function portalLinks(config, localUrl = process.env.PORTAL_LOCAL_URL) {
  if (!localUrl) return {
    privatePortalUrl: config.privatePortalUrl,
    administrativePortalUrl: config.administrativePortalUrl,
    available: config.privatePortalUrl !== '/acceso' && config.privatePortalUrl !== '/acceso/',
  };
  let url;
  try { url = new URL(localUrl); } catch { throw new Error('PORTAL_LOCAL_URL no es un enlace local válido.'); }
  if (config.mode !== 'DEMO' || url.protocol !== 'http:' ||
      !['127.0.0.1', 'localhost'].includes(url.hostname) || url.username || url.password ||
      url.pathname !== '/portal/login/' || url.search || url.hash || /[\s\\]/.test(localUrl)) {
    throw new Error('PORTAL_LOCAL_URL solo admite el acceso local explícito en modalidad DEMO.');
  }
  return { privatePortalUrl: url.href, administrativePortalUrl: url.href, available: true };
}
