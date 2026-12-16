// The order: what the form sends, how it is priced, and the WhatsApp summary.
// Used by the page (live total) and by /api/pedido (the price that is charged),
// so the browser can never set its own price.
import { PLANS, EXTRAS, CITY, clp, type PlanId } from './config';

export interface Order {
  plan: PlanId;
  comerciales: number;
  hermanos: boolean;
  nombre: string;
  telefono: string;
  email: string;
  sector: string;
  direccion: string;
  ninos: string;
  tiene_hdmi: string;
  notas: string;
  regalo: boolean;
  recomendado: string;
  origen: string;
}

export interface Line {
  id: string;
  title: string;
  quantity: number;
  unit_price: number;
}

const text = (v: unknown, max = 300) => String(v ?? '').trim().slice(0, max);

/** Cleans what the form sent; returns null when something required is missing. */
export function parseOrder(raw: Record<string, unknown>): Order | null {
  const plan = PLANS.find((p) => p.id === raw.plan);
  const o: Order = {
    plan: (plan?.id ?? 'instalacion') as PlanId,
    comerciales: Math.max(0, Math.min(5, Math.floor(Number(raw.comerciales) || 0))),
    hermanos: raw.hermanos === true || raw.hermanos === 'on' || raw.hermanos === 'true',
    nombre: text(raw.nombre, 80),
    telefono: text(raw.telefono, 30),
    email: text(raw.email, 120),
    sector: text(raw.sector, 80),
    direccion: text(raw.direccion, 160),
    ninos: text(raw.ninos, 300),
    tiene_hdmi: text(raw.tiene_hdmi, 20),
    notas: text(raw.notas, 600),
    regalo: raw.regalo === true || raw.regalo === 'on' || raw.regalo === 'true',
    recomendado: text(raw.recomendado, 80),
    // where the person came from: ?ref=facebook, ?ref=jardin… (kept by the page)
    origen: text(raw.origen, 40).toLowerCase().replace(/[^a-z0-9_-]/g, ''),
  };
  if (o.plan === 'instalacion') o.hermanos = false;
  if (!plan || !o.nombre || o.telefono.replace(/\D/g, '').length < 8 || !o.sector) return null;
  return o;
}

export function lines(o: Order): Line[] {
  const plan = PLANS.find((p) => p.id === o.plan)!;
  const out: Line[] = [{ id: plan.id, title: `T-Rex Bites · ${plan.name}`, quantity: 1, unit_price: plan.price }];
  if (o.comerciales > 0)
    out.push({ id: 'comercial', title: EXTRAS.comercial.name, quantity: o.comerciales, unit_price: EXTRAS.comercial.price });
  if (o.hermanos)
    out.push({ id: 'hermanos', title: EXTRAS.hermanos.name, quantity: 1, unit_price: EXTRAS.hermanos.price });
  return out;
}

export const total = (o: Order) => lines(o).reduce((s, l) => s + l.quantity * l.unit_price, 0);

/** The message the customer sends us on WhatsApp. */
export function summary(o: Order, extra = ''): string {
  const ls = lines(o)
    .map((l) => `• ${l.title}${l.quantity > 1 ? ` x${l.quantity}` : ''}: ${clp(l.quantity * l.unit_price)}`)
    .join('\n');
  return [
    '¡Hola! Quiero pedir T-Rex Bites 🦖📺',
    extra,
    ls,
    `Total: ${clp(total(o))}`,
    '',
    `Nombre: ${o.nombre}`,
    `Teléfono: ${o.telefono}`,
    `Sector: ${o.sector}, ${CITY}`,
    o.direccion && `Dirección: ${o.direccion}`,
    o.ninos && `Niños: ${o.ninos}`,
    o.tiene_hdmi && `Tele con HDMI: ${o.tiene_hdmi}`,
    o.regalo && 'Es un regalo 🎁',
    o.notas && `Notas: ${o.notas}`,
    o.recomendado && `Me recomendó: ${o.recomendado} (canal extra para los dos 🎁)`,
    o.origen && `Llegué por: ${o.origen}`,
  ]
    .filter((l) => l !== false && l !== '')
    .join('\n');
}
