// T-Rex Bites license server: which boxes are activated, and their signed licenses.
//
// Stored in a private Vercel Blob store (BLOB_READ_WRITE_TOKEN):
//   teles/<serial>.json       one per activated box (client, level, license)
//   codigos/<codigo>.json     box code -> serial
//   pendientes/<codigo>.json  boxes waiting to be activated (their network ids)
//   indice.json               summary of every box, for T-Rex Estudio
//
// Licenses are signed with Ed25519 (TREX_LICENCIA_PRIVADA, base64 PKCS8). The
// TV checks the signature with the public key in panel/trexbites_panel/licencia.py.
// T-Rex Estudio uses /api/admin/* with TREX_ADMIN_CLAVE.
import { createPrivateKey, randomBytes, sign, timingSafeEqual } from 'node:crypto';
import { del, get, list, put } from '@vercel/blob';

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
  });

const env = (name: string) => process.env[name] || (import.meta.env as Record<string, string | undefined>)[name];

export type Cliente = { nombre: string; telefono?: string; sector?: string; notas?: string };
export type Licencia = { datos: string; firma: string };
export type Tele = {
  serial: string;
  codigo: string;
  hw: string[];
  estado: 'activa' | 'anulada';
  nivel: string;
  canales: number;
  cliente: Cliente;
  creada: string;
  actualizada: string;
  visto?: string;
  version?: string;
  licencia: Licencia;
};
export type Resumen = Omit<Tele, 'hw' | 'licencia'>;

export const CODE_RE = /^[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$/;
export const HW_RE = /^[0-9a-f]{20}$/;
export const NIVELES = ['normal', 'fundador', 'pro'];
const SERIAL_ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';

// ---------- storage ----------

export async function readJson<T>(pathname: string): Promise<T | null> {
  try {
    const r = await get(pathname, { access: 'private', useCache: false });
    if (!r || r.statusCode !== 200) return null;
    return JSON.parse(await new Response(r.stream).text()) as T;
  } catch (e) {
    if (e instanceof Error && /not.?found/i.test(e.name + e.message)) return null;
    throw e;
  }
}

export async function writeJson(pathname: string, data: unknown) {
  await put(pathname, JSON.stringify(data), {
    access: 'private',
    addRandomSuffix: false,
    allowOverwrite: true,
    contentType: 'application/json',
    cacheControlMaxAge: 60,
  });
}

export async function remove(pathname: string) {
  try {
    await del(pathname);
  } catch {
    /* already gone */
  }
}

export async function pendingCodes() {
  const out: { codigo: string; visto: string }[] = [];
  let cursor: string | undefined;
  do {
    const page = await list({ prefix: 'pendientes/', cursor, limit: 1000 });
    for (const b of page.blobs) {
      out.push({ codigo: b.pathname.slice('pendientes/'.length, -'.json'.length), visto: b.uploadedAt.toISOString() });
    }
    cursor = page.hasMore ? page.cursor : undefined;
  } while (cursor);
  return out;
}

// ---------- licenses ----------

export function newSerial() {
  const bytes = randomBytes(6);
  return 'TRX-' + Array.from(bytes, (b) => SERIAL_ALPHABET[b & 31]).join('');
}

export function signLicense(t: Pick<Tele, 'serial' | 'hw' | 'canales' | 'nivel'>): Licencia {
  const raw = env('TREX_LICENCIA_PRIVADA');
  if (!raw) throw new Error('Falta TREX_LICENCIA_PRIVADA en Vercel.');
  const key = createPrivateKey({ key: Buffer.from(raw, 'base64'), format: 'der', type: 'pkcs8' });
  // the TV checks these exact bytes: keep the key order
  const datos = JSON.stringify({
    v: 1,
    serial: t.serial,
    hw: t.hw,
    canales: t.canales,
    nivel: t.nivel,
    emitida: new Date().toISOString().slice(0, 10),
  });
  return { datos, firma: sign(null, Buffer.from(datos), key).toString('base64') };
}

export function summary(t: Tele): Resumen {
  const { hw: _hw, licencia: _lic, ...rest } = t;
  return rest;
}

export async function saveTele(t: Tele) {
  await writeJson(`teles/${t.serial}.json`, t);
  const index = (await readJson<Resumen[]>('indice.json')) || [];
  const i = index.findIndex((r) => r.serial === t.serial);
  if (i >= 0) index[i] = summary(t);
  else index.push(summary(t));
  await writeJson('indice.json', index);
}

export async function createTele(
  codigo: string,
  hw: string[],
  cliente: Cliente,
  nivel: string,
  canales: number,
  version?: string,
): Promise<Tele> {
  const now = new Date().toISOString();
  const base = { serial: newSerial(), hw, canales, nivel };
  const tele: Tele = {
    ...base,
    codigo,
    estado: 'activa',
    cliente,
    creada: now,
    actualizada: now,
    visto: now,
    version,
    licencia: signLicense(base),
  };
  await saveTele(tele);
  await writeJson(`codigos/${codigo}.json`, { serial: tele.serial });
  await remove(`pendientes/${codigo}.json`);
  return tele;
}

// ---------- input ----------

export function cleanHw(hw: unknown): string[] | null {
  if (!Array.isArray(hw) || hw.length === 0 || hw.length > 8) return null;
  const out = hw.map(String);
  return out.every((h) => HW_RE.test(h)) ? out.sort() : null;
}

export function cleanCliente(c: unknown): Cliente | null {
  if (!c || typeof c !== 'object') return null;
  const o = c as Record<string, unknown>;
  const s = (v: unknown, max: number) => String(v ?? '').trim().slice(0, max);
  const cliente: Cliente = {
    nombre: s(o.nombre, 80),
    telefono: s(o.telefono, 30),
    sector: s(o.sector, 80),
    notas: s(o.notas, 500),
  };
  return cliente.nombre ? cliente : null;
}

export function cleanCanales(v: unknown) {
  const n = Number(v ?? 2);
  return Number.isInteger(n) && n >= 2 && n <= 20 ? n : null;
}

export async function body(request: Request): Promise<Record<string, unknown> | null> {
  try {
    const b = await request.json();
    return b && typeof b === 'object' ? (b as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export function isAdmin(request: Request) {
  const expected = env('TREX_ADMIN_CLAVE');
  const got = (request.headers.get('authorization') || '').replace(/^Bearer\s+/i, '');
  if (!expected || expected.length < 12 || !got) return false;
  const a = Buffer.from(got);
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

export function autoActivateLegacy() {
  // boxes sold before activation existed activate themselves until this date
  const until = env('TREX_AUTOACTIVAR_HASTA');
  return !!until && new Date().toISOString().slice(0, 10) <= until;
}
