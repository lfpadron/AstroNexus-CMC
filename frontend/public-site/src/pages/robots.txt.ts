import { loadInstitution } from '../lib/institution.mjs';

export const prerender = true;
export function GET() {
  const institution = loadInstitution();
  return new Response(institution.mode === 'DEMO' ? 'User-agent: *\nDisallow: /\n' : 'User-agent: *\nAllow: /\n', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
