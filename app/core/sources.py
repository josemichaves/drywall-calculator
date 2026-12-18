"""Referencias a los manuales que justifican cada regla o partida."""

from __future__ import annotations

from dataclasses import dataclass

PLACO_DOC = "Manual del Instalador Placo®/Isover"
PLACO_EDITION = "PDF 21/10/2026"
PLADUR_DOC = "Guía de Instalación Pladur®"
PLADUR_EDITION = "Edición octubre 2021"


@dataclass(frozen=True)
class Source:
    """Una referencia concreta a un manual.

    ``page`` se guarda como texto para poder citar rangos («pp. 56–57») o
    apartados sin página fija.
    """

    document: str
    page: str = ""
    section: str = ""
    edition: str = ""

    def ref(self) -> str:
        parts = [self.document]
        if self.edition:
            parts.append(self.edition)
        if self.section:
            parts.append(self.section)
        if self.page:
            parts.append(f"p. {self.page}" if len(self.page) <= 4 else self.page)
        return ", ".join(parts)

    def __str__(self) -> str:  # pragma: no cover - comodidad en consola
        return self.ref()


def placo(page: str = "", section: str = "") -> Source:
    return Source(PLACO_DOC, page=page, section=section, edition=PLACO_EDITION)


def pladur(page: str = "", section: str = "") -> Source:
    return Source(PLADUR_DOC, page=page, section=section, edition=PLADUR_EDITION)
