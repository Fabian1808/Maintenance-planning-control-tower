# Tablero Power BI

`Control_Tower_Mantenimiento.pbix` contiene el modelo semántico embebido y el informe de **6 páginas / 69 visuales**.

**Ver en línea (Publicar en la web):** https://app.powerbi.com/view?r=eyJrIjoiNmZhZmI0ZGEtZmZlNS00YTlhLTkxMGMtY2U1YmVkN2VhYjZjIiwidCI6ImM0YTY2YzM0LTJiYjctNDUxZi04YmUxLWIyYzI2YTQzMDE1OCIsImMiOjR9

## Contenido

| Archivo / carpeta | Uso |
|---|---|
| `Control_Tower_Mantenimiento.pbix` | Archivo listo para abrir en Power BI Desktop |
| `modelo_dax.json` | Tablas agregadas, medidas DAX y relaciones (fuente del modelo) |
| `layout_reporte.json` | Layout legible del informe, para auditoría y control de versiones |
| `datos_dashboard/*.csv` | Copia en CSV de cada tabla agregada |
| `_backup/` | Copias del PBIX generadas antes de inyectar un nuevo layout (ignoradas por Git) |

## Regenerar el tablero

```powershell
python src/build_powerbi_model.py    # modelo_dax.json + datos_dashboard/*.csv
python src/build_powerbi_report.py   # layout + inyección en el PBIX
python src/audit_pbix.py             # auditoría opcional (pip install pbixray)
```

`build_powerbi_report.py`:

- conserva el `DataModel` del PBIX y reemplaza solo `Report/Layout`;
- valida que todas las tablas, columnas y medidas usadas existan en `modelo_dax.json`;
- guarda una copia de seguridad en `_backup/`;
- permite `--dry-run` para generar solo `layout_reporte.json`;
- se detiene si el PBIX está en formato PBIR (`Report/definition/...`), que Power BI Desktop usa al guardar con metadatos mejorados.

`audit_pbix.py` reconoce ambos formatos y valida páginas, posiciones y campos del informe.

## Páginas

1. **Resumen ejecutivo** — 8 tarjetas KPI, semáforo de indicadores, backlog por tipo y disponibilidad por tipo.
2. **Cumplimiento del programa** — evolución semanal, media móvil de 8 semanas, meta, centros y causas de desviación.
3. **Backlog y bad actors** — distribución por tipo, backlog por centro y Pareto Top 9.
4. **Confiabilidad** — disponibilidad por tipo, MTBF vs. MTTR y peores equipos.
5. **Presupuesto OPEX/CAPEX** — OPEX mensual real vs. vigente, variación por centro y proyectos CAPEX.
6. **Parada mayor 2027** — actividades, materiales en riesgo, riesgos y utilización de recursos.

## Notas

- El tablero consume las tablas agregadas del modelo embebido; no necesita conexión a los CSV al abrirlo.
- Si se cambia el modelo (`modelo_dax.json`), hay que reconstruir el `DataModel` del PBIX con Power BI Desktop/Tabular Editor antes de regenerar el layout. `build_powerbi_report.py` conserva el modelo existente.
- El modelo embebido actual incluye las 29 tablas y las 34 medidas, pero no las 9 relaciones definidas en `modelo_dax.json`. El informe no usa segmentaciones que dependan de ellas; si se agregan, hay que crearlas en Power BI Desktop.
- Los datos son sintéticos. Fecha de corte del snapshot: **2026-12-13**.
