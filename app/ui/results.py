"""Lista de materiales y exportación CSV (UI v2, varias habitaciones)."""

from __future__ import annotations

import csv
import io

from nicegui import ui

from ..core.models import (
    BrandResult,
    IssueLevel,
    Manufacturer,
    MaterialLine,
    Origin,
    cautious_origin,
    merge_material_lines,
)

CATEGORY_ORDER = {
    "Placas": 0,
    "Perfiles": 1,
    "Cuelgues": 2,
    "Tornillería": 3,
    "Fijaciones": 4,
    "Pastas y cintas": 5,
    "Cintas y estanqueidad": 6,
    "Accesorios": 7,
    "Aislamiento": 8,
}

TABLE_COLUMNS = [
    {"name": "name", "label": "Partida", "field": "name", "align": "left", "sortable": True},
    {"name": "category", "label": "Categoría", "field": "category", "align": "left", "sortable": True},
    {"name": "unit", "label": "Unidad", "field": "unit", "align": "left"},
    {"name": "theoretical", "label": "Teórico", "field": "theoretical", "align": "right"},
    {"name": "waste", "label": "Desperdicio", "field": "waste", "align": "right"},
    {"name": "purchase_qty", "label": "A comprar", "field": "purchase_qty", "align": "right", "sortable": True},
    {"name": "purchase_unit", "label": "Formato de compra", "field": "purchase_unit", "align": "left"},
    {"name": "origin", "label": "Origen", "field": "origin", "align": "left", "sortable": True},
    {"name": "source", "label": "Referencias", "field": "source", "align": "left"},
]


def _fmt(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _fmt_qty(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return _fmt(value)


def _slug(text: str) -> str:
    clean = "".join(ch.lower() if ch.isalnum() else "_" for ch in text).strip("_")
    return clean or "habitacion"


def _sort_key(line: MaterialLine) -> tuple[int, str]:
    return (CATEGORY_ORDER.get(line.category, 99), line.name.lower())


def _row(line: MaterialLine) -> dict[str, str]:
    return {
        "name": line.name,
        "category": line.category,
        "unit": line.unit,
        "theoretical": _fmt(line.theoretical),
        "waste": f"{line.waste_pct * 100:.1f} %".replace(".", ","),
        "purchase_qty": _fmt_qty(line.purchase_qty),
        "purchase_unit": line.purchase_unit,
        "origin": line.origin.value,
        "source": line.source_refs or "—",
        "notes": line.notes,
    }


def lines_to_rows(lines: tuple[MaterialLine, ...] | list[MaterialLine]) -> list[dict[str, str]]:
    return [_row(line) for line in sorted(lines, key=_sort_key)]


def result_to_csv(result: BrandResult) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Fabricante",
            "Partida",
            "Categoría",
            "Unidad",
            "Cantidad teórica",
            "Desperdicio %",
            "A comprar",
            "Formato de compra",
            "Origen",
            "Referencias",
            "Supuestos",
            "Notas",
            "Ámbito",
        ]
    )
    for line in sorted(result.lines, key=_sort_key):
        writer.writerow(
            [
                result.brand.label,
                line.name,
                line.category,
                line.unit,
                _fmt_qty(line.theoretical),
                _fmt(line.waste_pct * 100, 1),
                _fmt_qty(line.purchase_qty),
                line.purchase_unit,
                line.origin.value,
                line.source_refs,
                " | ".join(line.assumptions),
                line.notes,
                line.scope,
            ]
        )
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def shopping_items(result: BrandResult) -> list[dict]:
    """Agrupa la compra en una sola entrada por producto y formato de compra."""

    grouped: dict[tuple[str, str], dict] = {}
    for line in result.lines:
        key = (line.name, line.purchase_unit)
        if key not in grouped:
            grouped[key] = {
                "name": line.name,
                "category": line.category,
                "purchase_unit": line.purchase_unit,
                "purchase_qty": 0.0,
                "origins": [],
                "sources": tuple(line.sources),
                "assumptions": tuple(line.assumptions),
            }
        item = grouped[key]
        item["purchase_qty"] += line.purchase_qty
        item["origins"].append(line.origin)
        item["sources"] = tuple(dict.fromkeys((*item["sources"], *line.sources)))
        item["assumptions"] = tuple(dict.fromkeys((*item["assumptions"], *line.assumptions)))
    items: list[dict] = []
    for item in grouped.values():
        origin = cautious_origin(item["origins"])
        qty = _fmt_qty(item["purchase_qty"])
        items.append(
            {
                "product": item["name"],
                "category": item["category"],
                "quantity": f"{qty} × {item['purchase_unit']}",
                "purchase_qty": item["purchase_qty"],
                "purchase_unit": item["purchase_unit"],
                "origin": origin.value,
                "source": " · ".join(dict.fromkeys(s.ref() for s in item["sources"] if s)) or "—",
                "assumptions": " | ".join(item["assumptions"]),
            }
        )
    items.sort(
        key=lambda row: (
            CATEGORY_ORDER.get(row["category"], 99),
            row["product"].lower(),
            row["purchase_unit"].lower(),
        )
    )
    return items


def shopping_to_csv(result: BrandResult) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        ["Fabricante", "Producto", "Categoría", "Cantidad a comprar", "Origen", "Referencias", "Supuestos"]
    )
    for item in shopping_items(result):
        writer.writerow(
            [
                result.brand.label,
                item["product"],
                item["category"],
                item["quantity"],
                item["origin"],
                item["source"],
                item["assumptions"],
            ]
        )
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def aggregate_house(calculations) -> list[BrandResult]:
    """Suma todas las habitaciones por fabricante."""

    by_brand: dict[Manufacturer, list[BrandResult]] = {}
    order: list[Manufacturer] = []
    for calc in calculations:
        for result in calc.results:
            if result.brand not in by_brand:
                by_brand[result.brand] = []
                order.append(result.brand)
            by_brand[result.brand].append(result)

    totals: list[BrandResult] = []
    for brand in order:
        results = by_brand[brand]
        lines = merge_material_lines(line for r in results for line in r.lines)
        areas = {
            key: sum(r.areas.get(key, 0.0) for r in results)
            for key in ("paredes_m2", "techo_m2", "total_m2")
        }
        checks = tuple(issue for r in results for issue in r.checks)
        assumptions = tuple(
            dict.fromkeys(assumption for r in results for assumption in r.assumptions_used)
        )
        totals.append(
            BrandResult(
                brand=brand,
                walls=(),
                ceiling=None,
                lines=tuple(lines),
                checks=checks,
                assumptions_used=assumptions,
                areas=areas,
                shape=None,
            )
        )
    return totals


def _kpi(label: str, value: str, icon: str, color: str = "primary") -> None:
    with ui.card().classes('kpi-card'):
        with ui.row().classes('items-center gap-2'):
            ui.icon(icon).classes(f'text-{color} text-2xl')
            ui.label(label).classes('kpi-label')
        ui.label(value).classes('kpi-value')


def render_orientation_comparison(ceiling) -> None:
    """Muestra la comparativa de orientaciones de perfiles del techo."""

    options = getattr(ceiling, "orientations", ())
    if not options:
        return
    selected_axis = getattr(getattr(ceiling, "layout", None), "profile_axis", "u")
    with ui.row().classes('w-full items-center gap-2 q-mt-md'):
        ui.icon('swap_vert').classes('text-primary text-xl')
        ui.label("Orientación de perfiles del techo (automática)").classes('text-subtitle2 q-ma-none')
        ui.icon('info_outline').classes('text-grey-6 cursor-help text-base').tooltip(
            "Compara las dos orientaciones posibles. La fila marcada «seleccionada» es la elegida automáticamente "
            "priorizando menos empalmes y después menos piezas de placa y menos perfiles."
        )
    columns = [
        {"name": "orientacion", "label": "Orientación", "field": "orientacion", "align": "left"},
        {"name": "barras", "label": "Barras de perfil", "field": "barras", "align": "left"},
        {"name": "longitud", "label": "Perfil total", "field": "longitud", "align": "right"},
        {"name": "empalmes", "label": "Empalmes", "field": "empalmes", "align": "right"},
        {"name": "uniones", "label": "Piezas de empalme", "field": "uniones", "align": "right"},
        {"name": "enteras", "label": "Placas enteras", "field": "enteras", "align": "right"},
        {"name": "piezas", "label": "Piezas de placa", "field": "piezas", "align": "right"},
    ]
    rows = []
    for option in options:
        selected = option.axis == selected_axis
        rows.append(
            {
                "orientacion": option.label + (" · seleccionada" if selected else ""),
                "barras": f"{option.profile_bars} × {option.stock_length_m:g} m",
                "longitud": f"{_fmt(option.profile_length_m)} m",
                "empalmes": str(option.profile_splices),
                "uniones": str(option.union_pieces),
                "enteras": str(option.full_boards),
                "piezas": str(option.board_pieces),
            }
        )
    ui.table(columns=columns, rows=rows).classes('w-full text-sm material-table').props(
        'flat bordered dense'
    )


def _render_result_content(
    result: BrandResult,
    title: str,
    csv_filename: str,
    *,
    card_class: str = 'section-card w-full',
    is_total: bool = False,
) -> None:
    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    warns = [c for c in result.checks if c.level is IssueLevel.WARNING]

    with ui.card().classes(card_class):
        with ui.row().classes('w-full items-center justify-between'):
            with ui.row().classes('items-center gap-3'):
                icon = 'summarize' if is_total else 'inventory_2'
                ui.avatar(icon, color='primary', text_color='white', rounded=True)
                with ui.column().classes('gap-0'):
                    ui.label(title).classes('text-h5 q-ma-none')
                    ui.label(f"{len(result.lines)} partidas calculadas").classes('text-caption text-grey-7')
            with ui.row().classes('items-center gap-2'):
                if errors:
                    ui.badge(f"{len(errors)} errores", color='negative')
                if warns:
                    ui.badge(f"{len(warns)} avisos", color='warning')
                if not errors and not warns:
                    ui.badge("Sin errores", color='positive')

                def download(r=result, filename=csv_filename) -> None:
                    ui.download(result_to_csv(r), filename=filename)

                ui.button("Exportar CSV", icon='download', on_click=download).props(
                    'outline color=primary no-caps'
                ).tooltip("Descarga la lista de materiales con orígenes, referencias y supuestos.")

        with ui.grid(columns=4).classes('w-full gap-3 q-mt-md'):
            _kpi(
                "Superficie paredes",
                f"{_fmt(result.areas.get('paredes_m2', 0.0))} m²"
                if result.areas.get('paredes_m2', 0.0) > 0
                else "No incluido",
                "grid_view",
            )
            _kpi(
                "Superficie techo",
                f"{_fmt(result.areas.get('techo_m2', 0.0))} m²"
                if result.areas.get('techo_m2', 0.0) > 0
                else "No incluido",
                "roofing",
            )
            _kpi("Superficie total", f"{_fmt(result.areas.get('total_m2', 0.0))} m²", "square_foot", "info")
            _kpi(
                "Partidas",
                str(len(result.lines)),
                "list_alt",
                "positive" if not errors else "negative",
            )

        with ui.row().classes('w-full items-center gap-3 q-mt-md'):
            ui.label("Origen de cada partida:").classes('text-caption text-grey-7')
            for label, color in (
                ("Manual", "positive"),
                ("Derivado", "primary"),
                ("Supuesto", "warning"),
                ("Pendiente", "negative"),
            ):
                ui.badge(label, color=color, outline=True)

        if is_total:
            shopping = shopping_items(result)
            with ui.row().classes('w-full items-center justify-between q-mt-md'):
                with ui.row().classes('items-center gap-2'):
                    ui.icon('shopping_cart').classes('text-primary text-xl')
                    ui.label("Lista de compra · una entrada por producto").classes('text-h6 q-ma-none')
                    ui.icon('info_outline').classes('text-grey-6 cursor-help text-base').tooltip(
                        "Agrupa todas las habitaciones de la casa: una sola fila por producto y formato de compra, "
                        "con la cantidad ya redondeada a unidades comerciales."
                    )

                def download_shopping(r=result, filename=csv_filename) -> None:
                    purchase_name = filename.replace(".csv", "_compra.csv")
                    ui.download(shopping_to_csv(r), filename=purchase_name)

                ui.button("Exportar compra CSV", icon='shopping_cart_checkout', on_click=download_shopping).props(
                    'outline color=primary no-caps'
                ).tooltip("Descarga la lista de compra simplificada (una fila por producto).")

            shop_columns = [
                {"name": "product", "label": "Producto", "field": "product", "align": "left", "sortable": True},
                {"name": "category", "label": "Categoría", "field": "category", "align": "left", "sortable": True},
                {"name": "quantity", "label": "Cantidad a comprar", "field": "quantity", "align": "left"},
                {"name": "origin", "label": "Origen", "field": "origin", "align": "left"},
            ]
            shop_table = ui.table(
                columns=shop_columns,
                rows=[
                    {
                        "product": item["product"],
                        "category": item["category"],
                        "quantity": item["quantity"],
                        "origin": item["origin"],
                    }
                    for item in shopping
                ],
                pagination=25,
            ).classes('w-full text-sm material-table').props('flat bordered dense')
            shop_table.add_slot(
                'body-cell-origin',
                '''
                <q-td :props="props">
                  <q-badge :color="props.value === 'Manual' ? 'positive' : props.value === 'Derivado'
                    ? 'primary' : props.value === 'Supuesto' ? 'warning' : 'negative'"
                    :outline="props.value === 'Manual' || props.value === 'Derivado'">
                    {{ props.value }}
                  </q-badge>
                </q-td>
                ''',
            )
            ui.label("Desglose técnico").classes('text-h6 q-mt-md q-mb-none')

        table = ui.table(columns=TABLE_COLUMNS, rows=lines_to_rows(result.lines), pagination=20).classes(
            'w-full text-sm material-table'
        ).props('flat bordered dense wrap-cells')
        table.add_slot(
            'body-cell-origin',
            '''
            <q-td :props="props">
              <q-badge :color="props.value === 'Manual' ? 'positive' : props.value === 'Derivado'
                ? 'primary' : props.value === 'Supuesto' ? 'warning' : 'negative'"
                :outline="props.value === 'Manual' || props.value === 'Derivado'">
                {{ props.value }}
              </q-badge>
            </q-td>
            ''',
        )

        if result.assumptions_used:
            with ui.expansion(
                f"Supuestos activos ({len(result.assumptions_used)})", icon='warning'
            ).classes('w-full q-mt-sm'):
                ui.label(
                    "Estos valores concretos no proceden de los manuales adjuntos y se han usado como parámetros "
                    "editables. Puedes cambiarlos en Datos → Supuestos editables."
                ).classes('text-caption text-grey-7 q-mb-sm')
                for item in result.assumptions_used:
                    ui.label(f"• {item}").classes('text-caption')


def render_results(state) -> None:  # state: FormState (evita import circular)
    calculations = getattr(state, "calculations", [])
    if not calculations:
        with ui.card().classes('empty-card w-full'):
            ui.icon('calculate').classes('text-grey-5 text-6xl')
            ui.label("Todavía no hay resultados").classes('text-h6 q-mt-sm')
            ui.label("Añade las habitaciones que quieras y pulsa «Calcular» para obtener el total de la casa.").classes(
                'text-caption text-grey-7'
            )
        return

    totals = aggregate_house(calculations)
    total_walls = sum(r.areas.get("paredes_m2", 0.0) for r in totals[:1]) if totals else 0.0
    total_ceiling = sum(r.areas.get("techo_m2", 0.0) for r in totals[:1]) if totals else 0.0
    total_area = sum(r.areas.get("total_m2", 0.0) for r in totals[:1]) if totals else 0.0
    all_checks = [issue for calc in calculations for r in calc.results for issue in r.checks]
    errors = sum(1 for c in all_checks if c.level is IssueLevel.ERROR)
    warnings = sum(1 for c in all_checks if c.level is IssueLevel.WARNING)

    with ui.card().classes('section-card w-full'):
        with ui.row().classes('w-full items-center justify-between'):
            with ui.row().classes('items-center gap-3'):
                ui.avatar('home', color='primary', text_color='white', rounded=True)
                with ui.column().classes('gap-0'):
                    ui.label("Total de la casa").classes('text-h5 q-ma-none')
                    ui.label(f"{len(calculations)} habitación(es) calculada(s)").classes(
                        'text-caption text-grey-7'
                    )
            with ui.row().classes('items-center gap-2'):
                if errors:
                    ui.badge(f"{errors} errores", color='negative')
                if warnings:
                    ui.badge(f"{warnings} avisos", color='warning')
                if not errors and not warnings:
                    ui.badge("Sin errores", color='positive')
        with ui.grid(columns=4).classes('w-full gap-3 q-mt-md'):
            _kpi("Habitaciones", str(len(calculations)), "meeting_room", "primary")
            _kpi("Superficie paredes", f"{_fmt(total_walls)} m²", "grid_view")
            _kpi("Superficie techo", f"{_fmt(total_ceiling)} m²", "roofing")
            _kpi("Superficie total", f"{_fmt(total_area)} m²", "square_foot", "info")

    for total_result in totals:
        _render_result_content(
            total_result,
            f"Total casa · {total_result.brand.label}",
            f"total_casa_{total_result.brand.value}.csv",
            is_total=True,
        )

    orientation_entries = [
        (calc, result)
        for calc in calculations
        for result in calc.results
        if result.ceiling is not None and getattr(result.ceiling, "orientations", ())
    ]
    if orientation_entries:
        with ui.card().classes('section-card w-full'):
            with ui.row().classes('w-full items-center gap-2'):
                ui.icon('roofing').classes('text-primary text-xl')
                ui.label("Orientación de perfiles en los techos").classes('text-h5 q-ma-none')
            for calc, result in orientation_entries:
                ui.label(f"{calc.name} · {result.brand.label}").classes('text-subtitle2 q-mt-sm q-mb-none')
                render_orientation_comparison(result.ceiling)

    if len(calculations) > 1:
        ui.label("Detalle por habitación").classes('text-h6 q-mt-md q-mb-none')
        for calc in calculations:
            room_area = calc.results[0].areas.get("total_m2", 0.0) if calc.results else 0.0
            with ui.expansion(
                f"{calc.name} · {_fmt(room_area)} m²",
                icon='meeting_room',
                caption="Desglose de materiales y superficies de esta habitación",
            ).classes('wall-expansion w-full'):
                for result in calc.results:
                    _render_result_content(
                        result,
                        f"{calc.name} · {result.brand.label}",
                        f"materiales_{_slug(calc.name)}_{result.brand.value}.csv",
                        card_class='panel-card w-full',
                    )
