# Matriz de reglas extraídas de los manuales

Fuentes:

- **Placo**: `261021_Manual_Instalador_Isover_Placo_WEB.pdf`, *Manual del Instalador
  Placo®/Isover*, 228 pp. Las páginas citadas son las impresas en el propio manual.
- **Pladur**: `guia-de-instalacion-2021oct.pdf`, *Guía de Instalación Pladur®*,
  323 pp., edición octubre 2021.

Los PDFs no se versionan en el repositorio.

## 1. Paredes

| Regla | Placo | Pladur | Dónde se aplica |
|---|---|---|---|
| Separación máxima entre montantes | ≤600 mm, submúltiplo del ancho de placa (p. 56) | 400/600 mm según tabla (pp. 97, 141, 157) | Validación de modulación y reparto |
| Fijaciones de canales al soporte | ≤600 mm, primera a ≤50 mm; mínimo 3 remaches si >500 mm, 2 si menos (pp. 56–57) | 600 mm entre fijaciones y 50 mm de extremos (p. 65) | Nº de fijaciones de canales superior e inferior |
| Montantes | 8–10 mm más cortos que la luz (p. 68) | 10 mm más cortos (p. 140) | Longitud de cada montante |
| Placa | 1 cm por encima del pavimento; juntas longitudinales sobre montante; juntas opuestas no coinciden (pp. 70–72); desfase mínimo entre juntas 40 cm (pp. 82, 101) | Placas levantadas 10–15 mm; contrapeo ≥400 mm en testas; juntas de capas alternadas (pp. 74–76, 86–90, 316–317) | Despiece y juntas; contrapeo alterno A/B entre capas y caras, verificado ≥400 mm |
| Medidas | No aplica (regla geométrica de proyecto) | No aplica | Cada pared con largo/alto propios; techo con largo/ancho propios |
| Huecos | Montantes jamba y refuerzo, canal dintel/antepecho, doblez de canal 150–200 mm (pp. 64–69, 99) | Zancas dobladas 150–200 mm; bandera mín. 200/300 mm; remate ≥350 mm; montantes jamba + refuerzo + canal dintel (pp. 68–76) | Perfiles extra de huecos y reparto de placas |
| Tabiques: alturas máximas | Tabla p. 81 (600 mm) y p. 82 (400 mm), perfiles 48–150, estructura simple/doble, 1–2 placas 12,5/15/18 mm | Tabla p. 157: tabiques sencillos (1 placa/cara) y múltiples (2 placas/cara), M 48-35 / M 70-35 / M 90-35 | Validación de altura y elección automática de perfil |
| Trasdosados autoportantes: altura máxima | p. 100 (sin arriostrar, 600/400 mm); con arriostramiento no hay límite (p. 100) | p. 141 (sin/con arriostramiento, 600/400 mm) | Validación de altura y elección de perfil |
| Tratamiento de juntas en capas interiores | Q1 mínimo; pasta y cinta en todas las capas (pp. 70, 85) | Plastecer juntas de capas interiores (pp. 86–90) | Longitud de junta por capa |

## 2. Techos

### Placo

| Regla | Referencia | Aplicación |
|---|---|---|
| Techo continuo con F-530: separación entre ejes 500/600 mm (máx. 600); en húmedo/semi-intemperie máx. 400 mm con Hydrostil | pp. 118–120 | Nº de perfiles F-530 |
| F-530: cuelgues cada ≤1,20 m; primera suspensión a ≤0,10 m del muro (0,20 m si el muro se trasdosa) | pp. 118–120 | Nº de cuelgues y su reparto |
| F-530: placas perpendiculares a perfiles; tornillos TTPC cada ≤200 mm; contrapeo de testas ≥40 cm | p. 124 | Tornillos y despiece |
| Techo registrable Quick-Lock® tipo A (600×600): primario 0,83 m/m²; secundario 1200 1,66 m/m²; secundario 600 0,83 m/m²; piezas de cuelgue 0,83 ud/m² | pp. 108–111 | Cálculo directo de perfiles y cuelgues |
| Techo registrable: angular perimetral = perímetro; fijaciones cada 60 cm | p. 104 | Angular y fijaciones |
| Techo registrable tipo D2: coeficientes propios (no usado en fase 1) | p. 115 | Fuera de alcance |

### Pladur

| Regla | Referencia | Aplicación |
|---|---|---|
| T-45: distancia entre cuelgues según placa/modulación (400/500/600 mm) | p. 189 | Tabla de cuelgues y validación |
| T-45: placas transversales a perfiles; testas contrapeadas | pp. 184–188 | Despiece y juntas |
| PH-45 + T-45 y T-60: tablas de cuelgues/modulación | pp. 199, 209 | Fuera de alcance de la fase 1 |
| Techo registrable TR: primario cada 1,20 m; secundario cada 0,60 m; cuelgues cada 1,20 m | p. 245 | Rejilla y cuelgues |
| Perfiles registrables: primario 3600, secundario 1200/600, angular 3000 mm | p. 26 | Longitudes de barra |

## 3. Trazabilidad de partidas

- **Manual**: cantidad tomada directamente de una tabla o coeficiente del manual
  (p. ej. coeficientes Quick-Lock® tipo A, p. 111 de Placo).
- **Derivado**: calculado con geometría + reglas del manual (perfiles, placas,
  tornillos, cuelgues, juntas, fijaciones).
- **Supuesto**: rendimientos o embalajes que no figuran en los manuales; se
  detallan en `docs/supuestos.md` y se pueden editar en la interfaz.
- **Pendiente**: reservado para datos imprescindibles que falten; no se usa en
  los cálculos por defecto de esta fase.

## 4. Huecos incluidos en el cálculo

- Se descuenta su superficie del área neta de placa.
- Se añaden 4 montantes por hueco (2 jambas + 2 refuerzos), canal de dintel y,
  si hay antepecho, canal de antepecho, con dobleces de 150 mm.
- La banda estanca inferior se interrumpe en puertas que arrancan del suelo.
- El marco de huecos se representa en los alzados SVG.
