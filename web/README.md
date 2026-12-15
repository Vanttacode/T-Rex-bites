# Sitio web T-Rex Bites

Sitio en Astro: portada, cómo funciona, **demo interactiva** (tele + control en el celular con los
comerciales y pantallas reales), un día en el canal, precios, Navidad, preguntas y **formulario de pedido
con MercadoPago**.

## Probar en tu computador

```bash
cd web
npm install
npm run dev        # http://localhost:4321
```

## Precios, teléfono y fechas

Todo está en `src/config.ts`. El total se calcula en `src/order.ts`, que usan tanto la página como el
servidor: el cobro siempre lo calcula el servidor, el navegador no puede cambiar el precio.

## MercadoPago

1. En MercadoPago: *Tu negocio → Configuración → Credenciales → Credenciales de producción*, copia el
   **Access Token**.
2. En Vercel (proyecto → Settings → Environment Variables) agrega `MP_ACCESS_TOKEN` con ese valor.
   Opcional: `SITE_URL` con la dirección del sitio (para la imagen al compartir en redes).
3. Vuelve a publicar.

El botón "Pagar con MercadoPago" crea un pago (Checkout Pro) con el detalle del pedido, la referencia
`TRX-…` y los datos del cliente en *metadata*. Tras pagar, el cliente vuelve a `/pedido/gracias`,
`/pedido/pendiente` o `/pedido/error`, donde puede avisar por WhatsApp con su número de pedido.

**Sin token** el formulario igual funciona: el pedido se envía por WhatsApp con todo el detalle.
El botón "Reservar por WhatsApp y pagar después" siempre va por WhatsApp.

## Publicar en Vercel

Importa el repositorio en Vercel con **Root Directory = `web`**. Astro se detecta solo.

## Archivos

- `public/video/`: comerciales T-Rex en 640 px para la demo (de `system/media/comerciales`).
- `public/pantallas/`: pantallas del canal (bienvenida, carta de ajuste, fin de transmisiones…).
- `public/img/`: ilustraciones, capturas del panel y personajes en WebP.
- Fuentes Fredoka, Nunito y VT323 con su licencia OFL en `public/fonts/`.
