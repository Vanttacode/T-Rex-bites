// T-Rex Estudio: activate the box showing this code, for this client.
import type { APIRoute } from 'astro';
import {
  body, cleanCanales, cleanCliente, CODE_RE, createTele, isAdmin, json, NIVELES, readJson, summary,
} from '../../../licencias';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  if (!isAdmin(request)) return json({ error: 'Clave incorrecta.' }, 401);
  const b = await body(request);
  const codigo = String(b?.codigo || '').trim().toUpperCase();
  const cliente = cleanCliente(b?.cliente);
  const nivel = String(b?.nivel || 'normal');
  const canales = cleanCanales(b?.canales);
  if (!CODE_RE.test(codigo)) return json({ error: 'El código tiene que ser como 7KQ2-9XMA.' }, 400);
  if (!cliente) return json({ error: 'Falta el nombre del cliente.' }, 400);
  if (!NIVELES.includes(nivel) || canales === null) return json({ error: 'Nivel o canales inválidos.' }, 400);
  const known = await readJson<{ serial: string }>(`codigos/${codigo}.json`);
  if (known) return json({ error: `Esa tele ya está activada (${known.serial}).` }, 409);
  const pending = await readJson<{ hw: string[]; version?: string }>(`pendientes/${codigo}.json`);
  if (!pending) {
    return json({ error: 'No encuentro una tele esperando con ese código. Revisa que esté encendida y con internet.' }, 404);
  }
  const tele = await createTele(codigo, pending.hw, cliente, nivel, canales, pending.version);
  return json({ ok: true, tele: summary(tele) });
};
