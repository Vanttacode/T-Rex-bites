// T-Rex Bites website. Static pages plus one server endpoint (/api/pedido)
// that creates the MercadoPago payment (used once PAGO_EN_LINEA is on).
// Deploys to Cloudflare Pages:  npm run build && npx wrangler pages deploy dist
import { defineConfig } from 'astro/config';
import cloudflare from '@astrojs/cloudflare';

export default defineConfig({
  site: process.env.SITE_URL || undefined,
  output: 'static',
  adapter: cloudflare(),
});
