"""Pantalla de verificación contra el manual (UI v2, varias habitaciones)."""

from __future__ import annotations

from nicegui import ui

from ..core.models import IssueLevel

LEVEL_ORDER = {
    IssueLevel.ERROR: 0,
    IssueLevel.WARNING: 1,
    IssueLevel.INFO: 2,
    IssueLevel.OK: 3,
}

LEVEL_LABEL = {
    IssueLevel.ERROR: "Error",
    IssueLevel.WARNING: "Aviso",
    IssueLevel.INFO: "Información",
    IssueLevel.OK: "Correcto",
}

COLUMNS = [
    {"name": "level", "label": "Estado", "field": "level", "align": "left"},
    {"name": "scope", "label": "Ámbito", "field": "scope", "align": "left"},
    {"name": "title", "label": "Comprobación", "field": "title", "align": "left"},
    {"name": "detail", "label": "Detalle", "field": "detail", "align": "left"},
    {"name": "source", "label": "Referencia", "field": "source", "align": "left"},
]


def _render_result_checks(result, title: str, card_class: str = 'panel-card w-full') -> None:
    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    warnings = [c for c in result.checks if c.level is IssueLevel.WARNING]
    oks = [c for c in result.checks if c.level is IssueLevel.OK]
    with ui.card().classes(card_class):
        with ui.row().classes('w-full items-center justify-between'):
            with ui.row().classes('items-center gap-3'):
                ui.avatar('fact_check', color='primary', text_color='white', rounded=True)
                with ui.column().classes('gap-0'):
                    ui.label(title).classes('text-h5 q-ma-none')
                    ui.label(f"{len(result.checks)} comprobaciones realizadas").classes(
                        'text-caption text-grey-7'
                    )
            with ui.row().classes('items-center gap-2'):
                ui.badge(f"{len(errors)} errores", color='negative' if errors else 'grey-5')
                ui.badge(f"{len(warnings)} avisos", color='warning' if warnings else 'grey-5')
                ui.badge(f"{len(oks)} correctas", color='positive')

        ordered = sorted(result.checks, key=lambda c: LEVEL_ORDER.get(c.level, 99))
        rows = [
            {
                "level": LEVEL_LABEL.get(issue.level, issue.level.value),
                "scope": issue.scope,
                "title": issue.title,
                "detail": issue.detail,
                "source": issue.source_refs or "—",
            }
            for issue in ordered
        ]
        table = ui.table(columns=COLUMNS, rows=rows, pagination=20).classes(
            'w-full text-sm material-table'
        ).props('flat bordered dense wrap-cells')
        table.add_slot(
            'body-cell-level',
            '''
            <q-td :props="props">
              <q-badge :color="props.value === 'Error' ? 'negative' : props.value === 'Aviso'
                ? 'warning' : props.value === 'Información' ? 'info' : 'positive'"
                :outline="props.value === 'Correcto' || props.value === 'Información'">
                {{ props.value }}
              </q-badge>
            </q-td>
            ''',
        )

        if getattr(result, "ceiling", None) is not None:
            from .results import render_orientation_comparison

            render_orientation_comparison(result.ceiling)

        ui.label(
            "Los datos marcados como Supuesto no proceden del manual y se detallan en Resultados; "
            "las referencias indican documento y página."
        ).classes('text-caption text-grey-7 q-mt-sm')

        if result.assumptions_used:
            with ui.expansion(
                f"Supuestos utilizados ({len(result.assumptions_used)})", icon='warning'
            ).classes('w-full q-mt-sm'):
                for item in result.assumptions_used:
                    ui.label(f"• {item}").classes('text-caption')


def render_verification(state) -> None:
    calculations = getattr(state, "calculations", [])
    if not calculations:
        with ui.card().classes('empty-card w-full'):
            ui.icon('fact_check').classes('text-grey-5 text-6xl')
            ui.label("Todavía no hay nada que verificar").classes('text-h6 q-mt-sm')
            ui.label("Pulsa «Calcular» para comprobar todas las habitaciones contra el manual.").classes(
                'text-caption text-grey-7'
            )
        return

    all_checks = [issue for calc in calculations for r in calc.results for issue in r.checks]
    total_errors = sum(1 for c in all_checks if c.level is IssueLevel.ERROR)
    total_warnings = sum(1 for c in all_checks if c.level is IssueLevel.WARNING)
    total_oks = sum(1 for c in all_checks if c.level is IssueLevel.OK)

    with ui.card().classes('section-card w-full'):
        with ui.row().classes('w-full items-center justify-between'):
            with ui.row().classes('items-center gap-3'):
                ui.avatar('fact_check', color='primary', text_color='white', rounded=True)
                with ui.column().classes('gap-0'):
                    ui.label("Resumen de verificación de la casa").classes('text-h5 q-ma-none')
                    ui.label(f"{len(calculations)} habitación(es) · {len(all_checks)} comprobaciones").classes(
                        'text-caption text-grey-7'
                    )
            with ui.row().classes('items-center gap-2'):
                ui.badge(f"{total_errors} errores", color='negative' if total_errors else 'grey-5')
                ui.badge(f"{total_warnings} avisos", color='warning' if total_warnings else 'grey-5')
                ui.badge(f"{total_oks} correctas", color='positive')

    for room_index, calc in enumerate(calculations):
        room_errors = sum(
            1 for r in calc.results for c in r.checks if c.level is IssueLevel.ERROR
        )
        room_warnings = sum(
            1 for r in calc.results for c in r.checks if c.level is IssueLevel.WARNING
        )
        room_area = calc.results[0].areas.get("total_m2", 0.0) if calc.results else 0.0
        caption = (
            f"{room_area:.2f} m² · {room_errors} error(es) · {room_warnings} aviso(s)"
        ).replace(".", ",")
        with ui.expansion(
            f"{calc.name}",
            icon='meeting_room',
            caption=caption,
            value=(room_index == 0 or room_errors > 0),
        ).classes('wall-expansion w-full'):
            for result in calc.results:
                _render_result_checks(result, f"{calc.name} · {result.brand.label}")
