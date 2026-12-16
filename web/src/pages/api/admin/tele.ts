// T-Rex Estudio: change a box (client data, level, channels) or cancel it.
// The box picks up the change on its nightly check.
import type { APIRoute } from 'astro';
import {
  body, cleanCanales, cleanCliente, isAdmin, json, NIVELES, readJson, saveTele, signLicense, summary, type Tele,
} from '../../../licencias';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  if (!isAdmin(request)) return json({ error: 'Clave incorrecta.' }, 401);
  const b = await body(request);
  const serial = String(b?.serial || '');
  if (!/^TRX-[0-9A-Z]{6}$/.test(serial)) return json({ error: 'Serial inválido.' }, 400);
  const tele = await readJson<Tele>(`teles/${serial}.json`);
  if (!tele) return json({ error: 'No existe esa tele.' }, 404);
  if (b?.cliente !== undefined) {
    const cliente = cleanCliente(b.cliente);
    if (!cliente) return json({ error: 'Falta el nombre del cliente.' }, 400);
    tele.cliente = cliente;
  }
  if (b?.nivel !== undefined) {
    if (!NIVELES.includes(String(b.nivel))) return json({ error: 'Nivel inválido.' }, 400);
    tele.nivel = String(b.nivel);
  }
  if (b?.canales !== undefined) {
    const canales = cleanCanales(b.canales);
    if (canales === null) return json({ error: 'Canales inválidos (2 a 20).' }, 400);
    tele.canales = canales;
  }
  if (b?.estado !== undefined) {
    if (b.estado !== 'activa' && b.estado !== 'anulada') return json({ error: 'Estado inválido.' }, 400);
    tele.estado = b.estado;
  }
  tele.licencia = signLicense(tele);
  tele.actualizada = new Date().toISOString();
  await saveTele(tele);
  return json({ ok: true, tele: summary(tele) });
};
