// Everything a shop owner may want to change lives here: prices, phone, dates.
export const PHONE = '+56 9 3776 6334';
export const WHATSAPP = 'https://wa.me/56937766334';
export const CITY = 'Punta Arenas';
export const DEADLINE = '20 de diciembre';

// Christmas urgency: installation slots left before the 24th. Change `slots` by hand.
// The banner hides itself after `until` (end of that day, Chile time).
export const XMAS = { slots: 7, until: '2026-12-20T23:59:59-03:00' };

// true once MP_ACCESS_TOKEN is set in Vercel: the form then offers paying online.
// false: every order goes to WhatsApp and the payment link is sent by hand.
// Founders' offer: the first FOUNDERS.total customers get every major update free, for life.
// Update `taken` by hand as orders come in.
export const FOUNDERS = { taken: 23, total: 50 };

export const PAGO_EN_LINEA = false;

export type PlanId = 'instalacion' | 'personalizada' | 'kit';

export interface Plan {
  id: PlanId;
  name: string;
  price: number;
  normal: number;
  from?: boolean;
  tag?: string;
  blurb: string;
  includes: string[];
  needsPc: boolean;
}

export const PLANS: Plan[] = [
  {
    id: 'instalacion',
    name: 'Instalación T-Rex',
    price: 29990,
    normal: 39990,
    blurb: 'Transformamos tu computador en la tele T-Rex Bites y tú cargas tus videos.',
    includes: [
      'Canal T-REX BITES TV, renovado cada semana',
      '2 canales tuyos para editar',
      'Comerciales T-Rex de hábitos',
      'Carta de ajuste y hora de dormir',
      'Control remoto en tu celular',
      'Guía impresa para papás',
      'Retiro, entrega y conexión en tu casa',
    ],
    needsPc: true,
  },
  {
    id: 'personalizada',
    name: 'Programación personalizada',
    price: 79990,
    normal: 99990,
    tag: 'El favorito',
    blurb: 'El canal con el nombre de tu hijo, armado con ustedes y listo para ver.',
    includes: [
      'Todo lo de la Instalación',
      'Canal con el nombre y logo de tu hijo',
      'Grilla semanal conversada en persona',
      'Organizamos y cargamos sus videos',
      '2 comerciales con su nombre',
      'Tarjeta de regalo impresa',
      '30 días de garantía',
    ],
    needsPc: true,
  },
  {
    id: 'kit',
    name: 'Kit T-Rex Box',
    price: 149990,
    normal: 179990,
    from: true,
    blurb: '¿No tienes computador? Te llevamos uno reacondicionado, listo para enchufar.',
    includes: [
      'Computador reacondicionado incluido',
      'Programación personalizada completa',
      'Listo para conectar al HDMI',
      'Instalado en tu casa',
    ],
    needsPc: false,
  },
];

export const EXTRAS = {
  comercial: { name: 'Comercial personalizado extra', price: 9990 },
  hermanos: { name: 'Pack hermanos/primos (2º canal personalizado)', price: 19990 },
};

export const clp = (n: number) => '$' + n.toLocaleString('es-CL');

export const waLink = (text: string) => `${WHATSAPP}?text=${encodeURIComponent(text)}`;
