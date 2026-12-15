# Análisis: ¿hacer de T-Rex Bites una app?

> Solo análisis, no hay nada implementado.

Hoy T-Rex Bites es un **sistema completo** (Debian + FieldStation42 + panel web) que se instala en un PC con
un pendrive. Lo bueno: funciona sin internet, no depende de tiendas de apps y el niño no tiene nada más en
esa pantalla. Lo malo: hace falta un computador e instalarlo nosotros.

## Opciones

### 1. App de control para el celular de los papás (PWA)
El control remoto (`control.local`) ya es una página web. Convertirlo en **PWA** (se "instala" en la pantalla
de inicio, con ícono y notificaciones) es casi gratis.
- Esfuerzo: **bajo** (1–2 días).
- Valor: se ve más profesional y "es una app"; sin pasar por Google Play o App Store.
- Recomendación: **sí, hacerlo primero.**

### 2. App para Android TV / Google TV (la tele del niño)
Una app que corre en la Smart TV o en un Chromecast con Google TV y reproduce los canales con horario.
- Esfuerzo: **alto** (2–4 meses). Hay que rehacer el motor de programación (FieldStation42 es Python en Linux).
- Ventajas: no hace falta PC; se vende en Play Store; escala a muchos clientes.
- Problemas:
  - En una Smart TV el niño **puede salir de la app** y abrir YouTube: se pierde el "anti-scroll".
    Se puede mitigar con modo kiosco, pero es complicado en teles de consumo.
  - ¿De dónde sale el contenido? Hay que subirlo a un servidor o a un pendrive.
    Distribuir contenido desde la nube agrava el problema de derechos de autor.
  - Comisiones de la tienda (15–30 %) y revisión de Google.
- Recomendación: **más adelante**, cuando haya clientes que lo pidan y catálogo propio.

### 3. "T-Rex Box": aparato propio (mini-PC o Raspberry Pi)
Vender una cajita lista para enchufar al HDMI, con T-Rex Bites preinstalado.
- Esfuerzo: **bajo-medio**. El sistema actual ya corre en mini-PC x86 de 64 bits. En una Raspberry Pi 5 habría
  que probar la imagen ARM y el rendimiento del video (semanas de pruebas).
- Ventajas: experiencia cerrada (sin YouTube), regalo físico atractivo, mayor margen, fácil de explicar.
- Costo de hardware: mini-PC reacondicionado ≈ $60.000–$100.000; Raspberry Pi 5 + caja + fuente + tarjeta ≈ $110.000.
- Recomendación: **sí, como producto premium** (ya está en el plan de negocios como Kit T-Rex Box).

### 4. App de escritorio (Windows/Mac)
Un programa que convierte cualquier PC en T-Rex Bites sin borrar Windows.
- Esfuerzo: **alto**, y el PC sigue teniendo Windows, navegador, etc.: el niño puede salir.
- Recomendación: **no**. El valor está justamente en dedicar el equipo a la tele.

### 5. Servicio en la nube ("T-Rex Bites Online")
Canales en línea por suscripción con contenido propio.
- Esfuerzo: **muy alto**, más costo de servidores y de licencias de contenido.
- Recomendación: **no por ahora**. Solo tendría sentido con un catálogo propio grande.

## Resumen

| Opción | Esfuerzo | Valor de venta | ¿Cuándo? |
|---|---|---|---|
| PWA de control para papás | Bajo | Medio | **Ahora (próxima versión)** |
| T-Rex Box (mini-PC) | Bajo | Alto | **Ahora** |
| T-Rex Box con Raspberry Pi | Medio | Alto | 1–3 meses |
| App Android TV | Alto | Alto (escala) | 6+ meses, si hay demanda |
| App de escritorio | Alto | Bajo | No |
| Nube por suscripción | Muy alto | Incierto | No por ahora |

**Recomendación:** seguir vendiendo **el servicio + el aparato**, que es lo que diferencia a T-Rex Bites
(una tele dedicada, sin salida al scroll). En la próxima versión, convertir el control remoto en una **PWA**
para poder decir "con app para los papás". Dejar Android TV para cuando haya ventas y contenido propio.
