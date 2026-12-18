# Supuestos y datos pendientes de fuente oficial

Los manuales adjuntos no tabulan todos los rendimientos y embalajes necesarios
para una lista de materiales completa. La aplicación etiqueta estos parámetros
como **Supuesto** y permite editarlos en la pestaña *Datos → Supuestos
editables*. Ninguno de ellos debe interpretarse como dato del fabricante.

## Supuestos activos

| Parámetro | Valor por defecto | Uso | Fuente del dato base | Qué falta |
|---|---:|---|---|---|
| Desperdicio de placas | 10 % | Redondeo de placas | Planificación del despiece | Tabla oficial de desperdicio por formato |
| Desperdicio de fijaciones/tornillería | 5 % | Redondeo de unidades | — | Recomendación del fabricante |
| Desperdicio de aislamiento | 10 % | m² de lana mineral | — | Datos de embalaje |
| Ancho de placa | Seleccionable: 0,60 / 0,80 / 0,90 / 1,20 m (1,20 por defecto) | Despiece | Placo p. 21 (600/900/1200); Pladur p. 14 (600/800/1200 para N 12,5; 1200 para 15/18) | Confirmar ancho según tipo de placa |
| Longitud de placa | Seleccionable: 2,00 / 2,40 / 2,50 / 2,60 / 2,70 / 2,80 / 3,00 / 3,60 m (2,50 por defecto) | Despiece | Placo p. 124 para techos (2,00/2,40/2,50); p. 18 "hasta 3.600 mm" | Catálogo de longitudes comerciales por tipo de placa; el resto de longitudes son habituales pero no están tabuladas en los manuales adjuntos |
| Pieza mínima de remate | 0,35 m | Reparto de placas | Pladur p. 74 (≥350 mm) | Aplicación a Placo (se ha tomado el mismo criterio) |
| Rendimiento de pasta de juntas | 0,15 kg/m de junta | Sacos de pasta | — | Rendimiento oficial kg/m o kg/m² para Q1–Q4 |
| Saco de pasta | 25 kg | Redondeo de sacos | Placo p. 25: sacos de 10 y 25 kg | Presentación de Pladur (se asume 25 kg) |
| Solape de cinta | 5 % | Metros de cinta | — | Consumo oficial por m de junta |
| Rollo de cinta | 150 m | Rollos | Placo p. 35: cinta grande 150 m / pequeña 23 m | Rollo de Pladur (se asume 150 m) |
| Rollo de banda estanca | 50 m | Rollos | — | Longitud de rollo oficial |
| Separación de tornillos de placa en pared | 0,25 m | Tornillos placa-perfil | Placo p. 70: primera placa ≤0,70 m; placa vista ~0,25 m en diagrama | Tabla de Pladur |
| Separación de tornillos en techo | 0,20 m | Tornillos placa-perfil | Placo p. 124 (≤200 mm) | Tabla de Pladur (se asume la misma) |
| Longitud de barra de perfiles | 3,0 m (paredes y F-530); 3,6 m (T-45) | Despiece en barras, empalmes y orientación | Placo p. 28: F-530 en 3,0 y 5,3 m; p. 29–30: raíles 3,0 m; Pladur registrables p. 26 | Longitud comercial exacta de T-45, angulares y perfiles de pared de Pladur; confirmar catálogo |
| Unión de perfiles | Una pieza de empalme por empalme (F-530 o T-45), sin desperdicio extra | Partida de accesorios | Placo p. 28 (Pieza de empalme F-530); Pladur p. 24 (Pieza de empalme T-45) | — |
| Margen de cuelgues al muro (T-45/TR) | 0,30 m | Reparto de cuelgues | — | Separación máxima al muro de esos sistemas |
| Separación de fijaciones del angular perimetral | 0,60 m | Fijaciones de techo | Placo p. 104 y p. 120 | Tabla equivalente de Pladur (se asume 0,60 m) |
| Tornillos metal-metal por unión | 4 por extremo de montante + 12 por hueco (+4 si hay antepecho) | Tornillos metal-metal | Manual indica qué uniones se atornillan (Placo pp. 64–70; Pladur pp. 68–79) | Número exacto de tornillos por unión |
| Cuelgue y varilla separados | Horquilla/pieza de cuelgue + varilla roscada M6 (1 ud por cuelgue, editable) | Cuelgues | Placo pp. 118–120; Pladur pp. 24, 189, 192 | Confirmar piezas de cuelgue y varillas por punto según obra |
| Profundidad de anclaje al forjado | 50 mm | Longitud de varilla | Manual: cortar la varilla a la dimensión necesaria (Placo p. 121; Pladur p. 192) | Longitud real del taco/empotramiento según soporte |
| Bajada del techo | Editable por habitación (10 cm por defecto) | Longitud de varilla | Dato del usuario | — |
| Bajada mínima práctica · techo continuo | 5 cm | Validación de la bajada | Manual: la varilla debe permitir anclaje y nivelación (Placo p. 121; Pladur p. 192) | Altura real de perfil + horquilla + tuercas; el manual no tabula un mínimo |
| Bajada mínima práctica · techo registrable | 8 cm | Validación de la bajada | Perfil primario TR 24×43 mm y pieza de cuelgue (Pladur pp. 22–26) | Plénum extra necesario para retirar placas de 600×600; el manual no tabula un mínimo |
| Longitud de varilla | Anclaje al forjado + bajada del techo | Varilla roscada M6 | Criterio indicado por el usuario; los manuales no tabulan longitud | Margen de nivelación/protrusión según pieza de cuelgue |
| Separación entre montantes de reparto | Vanos en la modulación elegida (400/600 mm) con ajuste en vanos extremos ≥350 mm cuando cabe; juntas verticales alineadas a montantes | Despiece | Placo p. 70; Pladur p. 74 | Optimización por huecos (se aproxima con 4 montantes por hueco y ajuste de extremos) |

## Datos pendientes de documentación oficial complementaria

1. Rendimiento de pasta de juntas de Placo y Pladur por m de junta y por nivel
   de acabado (Q1–Q4).
2. Rendimiento de cinta y presentación comercial en rollos de Pladur.
3. Tornillos por m² o por placa y separaciones exactas en Pladur.
4. Formatos comerciales completos de placa Pladur (longitudes) y de placa
   Placo por tipo.
5. Embalajes: placas por palé, perfiles por atado, cajas de tornillos, rollos
   de banda estanca.
6. Coeficientes de techo registrable Pladur y de todos los sistemas de techo
   fuera del alcance de la fase 1.

Los catálogos/tarifas oficiales que se aporten se transcribirán a
`app/data/` con su referencia y se eliminarán de la lista de supuestos los
valores que queden respaldados.
