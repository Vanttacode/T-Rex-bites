// T-Rex Bites website. Static pages plus one server endpoint (/api/pedido)
// that creates the MercadoPago payment. Deploys to Vercel.
import { defineConfig } from 'astro/config';
import vercel from '@astrojs/vercel';

export default defineConfig({
  site: process.env.SITE_URL || undefined,
  output: 'static',
  adapter: vercel(),
});
