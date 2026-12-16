// T-Rex Estudio: every box (activated or cancelled) and the ones waiting.
import type { APIRoute } from 'astro';
import { isAdmin, json, pendingCodes, readJson, type Resumen } from '../../../licencias';

export const prerender = false;

export const GET: APIRoute = async ({ request }) => {
  if (!isAdmin(request)) return json({ error: 'Clave incorrecta.' }, 401);
  const [teles, pendientes] = await Promise.all([readJson<Resumen[]>('indice.json'), pendingCodes()]);
  return json({ teles: teles || [], pendientes });
};
