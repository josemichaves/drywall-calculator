# Calculadora de instalaciones de Pladur / Placo

Aplicación web (Python + NiceGUI) para calcular el material de instalaciones de
placa de yeso laminado a partir de una habitación rectangular, siguiendo las
reglas del **Manual del Instalador Placo®/Isover** y de la **Guía de Instalación
Pladur®**.

## Funcionalidad

Interfaz web v2 con cabecera fija, tarjetas y pestañas modernas, selectores
segmentados, indicadores KPI, tablas con etiquetas de origen y **tooltips**
explicativos en los campos y controles relevantes.

- **Varias habitaciones**: añadir, duplicar, renombrar y eliminar habitaciones
  (Hab 1, Hab 2…); resultado por habitación y **total de la casa** por fabricante.
- **Lista de compra**: una sola entrada por producto y formato de compra (placas,
  perfiles, cuelgues, tornillos, cinta, banda estanca, pasta, etc.) con
  exportación CSV propia. Tornillos y anclajes se muestran con su medida exacta
  (p. ej. TTPC 25/35 mm, PM Ø3,9×25 mm, taco de expansión M6).
- **Varillas separadas y bajada de techo**: las varillas roscadas M6 van como
  partida propia (una por cuelgue, con estimación de unidades) y su longitud se
  calcula como bajada del techo + profundidad de anclaje al forjado, ambos
  editables. La app valida la bajada mínima práctica (5 cm en continuo y 8 cm
  en registrable, editables en Supuestos; el manual no tabula un mínimo).
- **Autoguardado y proyectos**: el estado se guarda automáticamente en el
  navegador (persistencia de NiceGUI en `.nicegui/`). Se pueden guardar varios
  proyectos con nombre, abrirlos, crear uno nuevo y exportar/importar el
  proyecto en JSON.
- Cada una de las 4 paredes con su propio largo y alto (habitaciones no
  rectangulares).
- **Modelo a calcular**: Techo, Pared o Pared + techo. Solo se calculan y
  muestran los elementos del modelo seleccionado.
- El techo se deduce de las paredes y tiene **la misma planta poligonal** que
  la habitación (cuadrilátero cíclico a partir de los 4 largos; rectángulo
  exacto en habitaciones rectangulares). Su superficie, perfiles, cuelgues y
  placas se calculan sobre esa planta, no sobre un rectángulo medio.
- Por pared: trasdosado autoportante o tabique autoportante, perfil, modulación,
  número de placas, espesor, arriostramiento, aislamiento y huecos.
- Despiece optimizado: primero se colocan **placas completas** y solo se corta
  el remate. En techos continuos se comparan las dos orientaciones de perfiles
  (a lo largo / a lo ancho): la orientación se elige automáticamente para evitar
  empalmes y usar menos piezas de placa y menos perfiles, y también puede
  forzarse por habitación en Datos → Techo. La comparativa de
  barras, empalmes, piezas de empalme y placas enteras se muestra en Resultados
  y Verificación. El contrapeo tipo ladrillo desplaza las filas alternas media
  placa (p. ej. 120-120 / 60-120-60), y también ≥400 mm entre capas/caras. Se
  comprueba en Verificación y se visualiza por capa/cara.
- **Empalmes de perfiles**: si una orientación obliga a unir perfiles, se añade
  una partida de piezas de empalme (F-530 o Pladur T-45), una por unión.
- Apoyo de juntas: en techos, las **testas** (juntas transversales) coinciden
  siempre con un perfil; si una junta no cae en la modulación, se añade un perfil
  en esa junta. En paredes, las juntas verticales se alinean con los montantes
  (Placo p. 70) dentro de la modulación elegida.
- **Formato de placa seleccionable**: ancho 60 / 80 / 90 / 120 cm y largo
  2,00 / 2,40 / 2,50 / 2,60 / 2,70 / 2,80 / 3,00 / 3,60 m.
- Techo continuo simple (Placo F-530 / Pladur T-45) y techo registrable 600×600
  (Placo Quick-Lock® tipo A / Pladur TR).
- Fabricante: Placo®, Pladur® o Indiferente (calcula ambas alternativas por
  separado, sin mezclar productos).
- Lista de materiales con cantidad teórica, desperdicio, unidades de compra,
  origen (Manual / Derivado / Supuesto / Pendiente) y referencia al manual.
- Exportación CSV.
- **Planta de la habitación** con la forma aproximada (cuadrilátero a partir de
  los 4 largos) y el nombre y medidas de cada pared.
- Visor 2D por cara/capa (para ver el contrapeo), con cotas en mm de separación
  entre montantes/perfiles, distancia al muro y cuelgues, y la **medida de corte
  de cada placa** (ancho × alto / ancho × largo en mm); visor 3D con la planta
  girada y el techo poligonal aproximado.
- **Exportación de planos en PNG** (2,5×) desde el visor: planta de la
  habitación, cada alzado por cara/capa y cada capa del techo, con un botón de
  imagen junto a cada plano.
- Pantalla de verificación contra las tablas y reglas de los manuales.

## Ejecutar

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python app/main.py            # interfaz web en http://127.0.0.1:8080
pytest                       # pruebas del motor (55 tests)
```

## Estructura

- `app/core/` — motor de cálculo puro (sin dependencia de NiceGUI):
  geometría, catálogos, corte de perfiles, tornillería, pastas, verificación.
- `app/data/` — reglas y tablas de Placo y Pladur, con referencia al manual.
- `app/ui/` — formulario, resultados, visores 2D/3D y verificación (NiceGUI).
- `docs/matrix_reglas.md` — reglas extraídas con página y apartado.
- `docs/supuestos.md` — parámetros sin fuente oficial y datos pendientes.

## Fuente de las reglas

Cada partida calculada lleva una etiqueta de origen:

- **Manual**: dato transcrito del manual (con página y apartado).
- **Derivado**: calculado aplicando reglas del manual (con la fórmula).
- **Supuesto**: parámetro editable sin fuente oficial (ver `docs/supuestos.md`).
- **Pendiente**: falta un dato imprescindible y no se ha querido suponer.

Los manuales PDF de referencia no se versionan en el repositorio. Las páginas
citadas corresponden al *Manual del Instalador Placo®/Isover* (PDF 21/10/2026) y
a la *Guía de Instalación Pladur®* (edición octubre 2021).


## Despliegue web gratuito (Render + Supabase)

La app se ejecuta como servicio web Docker en **Render Free** y guarda los
proyectos en **Supabase Free Postgres**. Si no existe `DATABASE_URL`, sigue
funcionando en local con la persistencia de NiceGUI en `.nicegui/`.

### 1. Crear la base de datos en Supabase

1. Crear un proyecto gratuito en Supabase.
2. En **SQL Editor**, ejecutar `supabase/schema.sql`.
3. En **Connect** copiar la cadena de conexión Postgres del **Session pooler**
   (IPv4) e incluir `sslmode=require` si no viene en la cadena.

### 2. Desplegar en Render

1. Subir el repositorio a GitHub.
2. En Render, crear un **Blueprint** apuntando al repositorio; usará `render.yaml`.
3. Configurar la variable de entorno `DATABASE_URL` con la cadena de Supabase.
   `STORAGE_SECRET` se genera automáticamente con `render.yaml`.
4. Comprobar `https://<tu-servicio>.onrender.com/healthz`.

El plan gratuito de Render duerme el servicio tras 15 minutos sin tráfico; la
siguiente visita tarda aproximadamente un minuto en despertarlo. Los proyectos
guardados en Supabase se recuperan aunque el contenedor se reinicie o se
redespliegue.

### 3. Notas

- El identificador de proyectos es el ID de sesión del navegador (cookie
  firmada con `STORAGE_SECRET`). Si se borran las cookies o cambia el secreto,
  los proyectos anteriores no se asocian a ese navegador; Exportar/Importar JSON
  sirve como respaldo y para pasar proyectos a otro dispositivo.
- Supabase Free puede pausar el proyecto tras una semana de baja actividad;
  se reanuda desde el panel de Supabase.
- No expongas `DATABASE_URL` ni `STORAGE_SECRET` en el repositorio.
- El contenedor usa un único worker de Uvicorn: no configurar `WEB_CONCURRENCY`
  ni escalar varias réplicas sin almacenamiento compartido.
