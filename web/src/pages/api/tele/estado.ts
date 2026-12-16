// An activated box checks once a night: still valid? Picks up changes made in
// T-Rex Estudio (level, channels) as a newly signed license.
import type { APIRoute } from 'astro';
import { body, cleanHw, json, readJson, saveTele, type Tele } from '../../../licencias';

export const prerender = false;

const SEEN_REFRESH_MS = 7 * 24 * 3600 * 1000;

export const POST: APIRoute = async ({ request }) => {
  const b = await body(request);
  const serial = String(b?.serial || '');
  const hw = cleanHw(b?.hw);
  if (!/^TRX-[0-9A-Z]{6}$/.test(serial) || !hw) return json({ error: 'Pedido inválido.' }, 400);
  const tele = await readJson<Tele>(`teles/${serial}.json`);
  if (!tele || tele.estado === 'anulada' || !tele.hw.some((h) => hw.includes(h))) return json({ estado: 'anulada' });
  const version = String(b?.version || '').slice(0, 30);
  if (!tele.visto || Date.now() - Date.parse(tele.visto) > SEEN_REFRESH_MS || tele.version !== version) {
    tele.visto = new Date().toISOString();
    tele.version = version;
    await saveTele(tele);
  }
  return json({ estado: 'activa', licencia: tele.licencia });
};
