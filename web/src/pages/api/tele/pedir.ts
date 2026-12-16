// A box that is not activated asks here (every minute for a while after it
// starts, then every few hours). Answers its license once T-Rex Bites has
// activated it in T-Rex Estudio.
import type { APIRoute } from 'astro';
import { autoActivateLegacy, body, cleanHw, CODE_RE, createTele, json, readJson, writeJson, type Tele } from '../../../licencias';

export const prerender = false;

const PENDING_REFRESH_MS = 6 * 3600 * 1000;

export const POST: APIRoute = async ({ request }) => {
  const b = await body(request);
  const codigo = String(b?.codigo || '');
  const hw = cleanHw(b?.hw);
  if (!CODE_RE.test(codigo) || !hw) return json({ error: 'Pedido inválido.' }, 400);
  const version = String(b?.version || '').slice(0, 30);

  const known = await readJson<{ serial: string }>(`codigos/${codigo}.json`);
  if (known) {
    const tele = await readJson<Tele>(`teles/${known.serial}.json`);
    if (tele && tele.estado === 'activa' && tele.hw.some((h) => hw.includes(h))) {
      return json({ estado: 'activa', licencia: tele.licencia });
    }
    if (tele && tele.estado === 'anulada') {
      return json({ estado: 'pendiente', mensaje: 'La licencia de esta tele fue anulada. Escríbenos por WhatsApp.' });
    }
  }

  // a box sold before activation existed: activates itself (T-Rex Estudio fills in the client later)
  if (b?.existente === true && autoActivateLegacy() && !known) {
    const tele = await createTele(codigo, hw, { nombre: '(cliente anterior, sin datos)' }, 'fundador', 2, version);
    return json({ estado: 'activa', licencia: tele.licencia });
  }

  const pending = await readJson<{ visto: string }>(`pendientes/${codigo}.json`);
  if (!pending || Date.now() - Date.parse(pending.visto) > PENDING_REFRESH_MS) {
    await writeJson(`pendientes/${codigo}.json`, { codigo, hw, version, existente: b?.existente === true, visto: new Date().toISOString() });
  }
  return json({ estado: 'pendiente' });
};
