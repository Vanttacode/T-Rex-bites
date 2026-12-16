# Hardware compatible

T-Rex Bites se instala en **cualquier equipo de 64 bits**:

- **PCs, notebooks y mini PCs (x86-64):** con el USB. Incluye los drivers
  (firmware) de WiFi, video y sonido de Intel, AMD, NVIDIA, Realtek, MediaTek,
  Atheros, Broadcom y TI.
- **Raspberry Pi 4 / 5 y otras placas ARM de 64 bits:** se graba Raspberry Pi OS
  Lite (64-bit) o Armbian basado en Debian 13, y luego, con internet:

  ```bash
  curl -fsSL https://trexbites.vercel.app/instalar.sh | sudo bash
  ```

- **Un PC que ya tiene Debian 13 o Ubuntu 24.04 o más nuevo:** el mismo comando.

## Cómo saber si un computador sirve

- **Tiene 64 bits:** casi todo lo fabricado desde ~2008. Si en BIOS/UEFI aparece
  "UEFI", es de 64 bits.
- **RAM:** mínimo 1 GB; con 2 GB o más funciona holgado. Con poca RAM la tele
  usa memoria comprimida (zram) y el disco no pierde espacio en "swap".
- **Disco:** mínimo 16 GB (sirve un eMMC chico). Cada hora de video ocupa entre
  0,5 y 2 GB.

## Si la pantalla queda negra o con rayas

Algunos chips de video antiguos o poco comunes no funcionan con el driver
normal. En el menú del USB elige **Instalar T-Rex Bites → "modo de video
seguro"**: instala igual, con un driver de video básico que funciona en casi
todo (la tele queda configurada así).

## Si después de instalar no arranca solo

El USB deja el arranque también en la ruta de respaldo `EFI/BOOT/BOOTX64.EFI`,
que es la que usan muchos mini PCs y notebooks baratos. Si aun así no arranca,
entra al menú de la BIOS/UEFI y elige el disco como primera opción de arranque.

Los equipos con **UEFI de 32 bits** (algunas tablets y mini PCs con Atom
"Bay Trail") no pueden arrancar el USB.

## CPUs muy antiguas (Core 2, primeros Atom, AMD E-350/G-T48E)

FieldStation42 usa librerías (por ejemplo, Qt/PySide6) que hoy se compilan para
procesadores con **SSE4.1**. En CPUs más antiguas la tele puede cerrarse sola
con el error `Illegal instruction`. Para comprobarlo, con el equipo ya instalado,
presiona `Ctrl+Alt+F2`, entra como `tv` y ejecuta:

```bash
grep -o -w 'sse4_1' /proc/cpuinfo | head -1
```

Si no aparece `sse4_1`, revisa la guía de FieldStation42
[RUNNING_ON_OLD_CPUS.md](https://github.com/shane-mason/FieldStation42/blob/main/docs/RUNNING_ON_OLD_CPUS.md).

## Arrancar desde el USB

| Marca | Tecla al encender |
|---|---|
| Lenovo | F12 (o el botón **Novo**, un agujerito al costado) |
| HP | F9 (o Esc y luego F9) |
| Dell | F12 |
| Acer | F12 (a veces hay que activarlo en BIOS con F2) |
| Asus | Esc o F8 |
| Mac Intel | Mantener **Option ⌥** |

Si el computador tiene **Secure Boot** y no arranca el USB, desactívalo en la
BIOS/UEFI.

## Usar un notebook conectado a la tele

Se puede cerrar la tapa: T-Rex Bites ignora la tapa y nunca se suspende.
Conecta el notebook a la tele por HDMI.

## Cuenta de mantenimiento

El sistema tiene un usuario `tv` con contraseña `trexbites` (o la que se definió
al crear el USB con `TREX_TV_PASSWORD`). Solo se usa desde el teclado del equipo
(`Ctrl+Alt+F2`). No hay acceso remoto por SSH.
