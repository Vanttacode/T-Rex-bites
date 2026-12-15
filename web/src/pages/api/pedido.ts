// Creates the MercadoPago Checkout Pro payment (MP_ACCESS_TOKEN is a secret of the Cloudflare Pages project) for an order and returns its link.
// Without MP_ACCESS_TOKEN it answers {mode: "whatsapp"} and the page sends the
// order by WhatsApp instead, so the form never dead-ends.
import type { APIRoute } from 'astro';
import { parseOrder, lines, total, summary } from '../../order';
import { CITY } from '../../config';
import { env } from 'cloudflare:workers';

export const prerender = false;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

export const POST: APIRoute = async ({ request }) => {
  let raw: Record<string, unknown>;
  try {
    raw = await request.json();
  } catch {
    return json({ error: 'Pedido inválido.' }, 400);
  }
  const order = parseOrder(raw);
  if (!order) return json({ error: 'Faltan tu nombre, teléfono o sector.' }, 400);

  const ref = 'TRX-' + Date.now().toString(36).toUpperCase();
  const token = (env as Record<string, string | undefined>).MP_ACCESS_TOKEN;
  if (!token) return json({ mode: 'whatsapp', ref, total: total(order), text: summary(order, `Pedido ${ref}`) });

  const origin = new URL(request.url).origin;
  const [first, ...last] = order.nombre.split(' ');
  const preference = {
    items: lines(order).map((l) => ({ ...l, currency_id: 'CLP' })),
    payer: {
      name: first,
      surname: last.join(' ') || undefined,
      email: order.email || undefined,
      phone: { number: order.telefono },
      address: { street_name: `${order.direccion || order.sector}, ${CITY}` },
    },
    external_reference: ref,
    metadata: { ...order, ciudad: CITY },
    statement_descriptor: 'TREXBITES',
    back_urls: {
      success: `${origin}/pedido/gracias`,
      pending: `${origin}/pedido/pendiente`,
      failure: `${origin}/pedido/error`,
    },
    auto_return: 'approved',
  };

  const res = await fetch('https://api.mercadopago.com/checkout/preferences', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      'X-Idempotency-Key': ref,
    },
    body: JSON.stringify(preference),
  });
  if (!res.ok) {
    console.error('MercadoPago', res.status, await res.text());
    return json({ mode: 'whatsapp', ref, total: total(order), text: summary(order, `Pedido ${ref}`) });
  }
  const data = await res.json();
  return json({ mode: 'mercadopago', ref, url: data.init_point });
};
