"""Escalas de respuesta compartidas por los cuestionarios."""
from __future__ import annotations

# clave -> lista de (valor, etiqueta). El valor es lo que se guarda como respuesta.
SCALES: dict[str, list[tuple[int, str]]] = {
    "describe5": [
        (1, "No me describe nada"), (2, "Me describe poco"), (3, "Ni sí ni no"),
        (4, "Me describe bastante"), (5, "Me describe totalmente"),
    ],
    "agree5": [
        (1, "Muy en desacuerdo"), (2, "En desacuerdo"), (3, "Ni de acuerdo ni en desacuerdo"),
        (4, "De acuerdo"), (5, "Muy de acuerdo"),
    ],
    "agree6": [
        (1, "Totalmente en desacuerdo"), (2, "En desacuerdo"), (3, "Algo en desacuerdo"),
        (4, "Algo de acuerdo"), (5, "De acuerdo"), (6, "Totalmente de acuerdo"),
    ],
    "agree7": [
        (1, "Totalmente en desacuerdo"), (2, "En desacuerdo"), (3, "Algo en desacuerdo"), (4, "Ni sí ni no"),
        (5, "Algo de acuerdo"), (6, "De acuerdo"), (7, "Totalmente de acuerdo"),
    ],
    "agree4": [
        (1, "Muy en desacuerdo"), (2, "En desacuerdo"), (3, "De acuerdo"), (4, "Muy de acuerdo"),
    ],
    "like5": [
        (1, "Nada parecido a mí"), (2, "Poco parecido a mí"), (3, "Algo parecido a mí"),
        (4, "Bastante parecido a mí"), (5, "Muy parecido a mí"),
    ],
    "like6": [
        (1, "No se parece nada a mí"), (2, "No se parece a mí"), (3, "Se parece poco a mí"),
        (4, "Se parece algo a mí"), (5, "Se parece a mí"), (6, "Se parece mucho a mí"),
    ],
    "often5": [
        (1, "Casi nunca"), (2, "Pocas veces"), (3, "A veces"), (4, "A menudo"), (5, "Casi siempre"),
    ],
    "who5": [
        (0, "En ningún momento"), (1, "De vez en cuando"), (2, "Menos de la mitad del tiempo"),
        (3, "Más de la mitad del tiempo"), (4, "La mayor parte del tiempo"), (5, "Todo el tiempo"),
    ],
    "pss5": [
        (0, "Nunca"), (1, "Casi nunca"), (2, "De vez en cuando"), (3, "A menudo"), (4, "Muy a menudo"),
    ],
    "lonely3": [
        (1, "Casi nunca"), (2, "A veces"), (3, "A menudo"),
    ],
    "would7": [
        (1, "Seguro que no"), (2, "Casi seguro que no"), (3, "Probablemente no"), (4, "No lo sé"),
        (5, "Probablemente sí"), (6, "Casi seguro que sí"), (7, "Seguro que sí"),
    ],
}


def scale_range(key: str) -> tuple[int, int]:
    vals = [v for v, _ in SCALES[key]]
    return min(vals), max(vals)


def scale_label(key: str, value: int) -> str:
    for v, lab in SCALES[key]:
        if v == value:
            return lab
    return str(value)
