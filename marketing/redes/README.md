# Redes sociales

Las piezas se generan con Python (Pillow, numpy, scipy, qrcode y ffmpeg para los reels):

```bash
python3 marketing/redes/make_redes.py   # imágenes → salida/
python3 marketing/redes/make_reels.py   # reels → salida/reels/
```

| Carpeta | Qué hay |
|---|---|
| `salida/feed/` | Posts 1080×1350 y carrusel "cómo funciona" (6 láminas) |
| `salida/historias/` | 8 historias 1080×1920 (incluye una con espacio para la encuesta de IG) |
| `salida/reels/` | 3 reels 1080×1920 con música |
| `salida/perfil/` | Foto de perfil (normal y Navidad), portadas de Facebook, X y YouTube, íconos de destacadas |
| `salida/grupos/` | Avisos para grupos de Facebook (1080×1350) y WhatsApp (1080×1080) |
| `salida/imprimir/` | Vale de regalo para imprimir |
| `textos.md` | Bios, textos de cada post, mensajes para grupos y respuestas rápidas de WhatsApp Business |

`kit.py` tiene los colores, precios, teléfono y fecha límite: cámbialos ahí y vuelve a generar.
Los códigos QR abren WhatsApp. `gemini/` son las ilustraciones originales; `sprites/` los recortes del T-Rex.
