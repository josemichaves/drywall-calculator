from app.core import fasteners
from app.core.models import Assumptions, OpeningKind, OpeningRect


def test_anchors_for_short_and_long_pieces():
    a = Assumptions()
    assert fasteners.anchors_for_piece(0.0, a) == 0
    assert fasteners.anchors_for_piece(0.4, a) == 2
    assert fasteners.anchors_for_piece(0.5, a) == 2
    # 3,0 m: hueco interior 2,9 m / 0,6 => 5 vanos => 6 fijaciones
    assert fasteners.anchors_for_piece(3.0, a) == 6


def test_wall_metal_screws_with_openings():
    door = OpeningRect(1.0, 0.0, 0.8, 2.0, OpeningKind.DOOR, "Puerta")
    window = OpeningRect(2.5, 0.9, 0.7, 1.0, OpeningKind.WINDOW, "Ventana")
    assert fasteners.wall_metal_screws(()) == 4
    assert fasteners.wall_metal_screws((door,)) == 4 + 12
    assert fasteners.wall_metal_screws((door, window)) == 4 + 12 + 12 + 4


def test_wall_board_screws_simple():
    a = Assumptions()
    # 8 líneas de montante; 2,6 m; 1 junta horizontal; 1 capa; 1 cara
    # por línea: floor(2,6/0,25)=10 + 1 + 1 = 12 => 96
    assert fasteners.wall_board_screws(8, 2.6, 1, 1, 1, a) == 96


def test_wall_board_screws_first_layer_spacing():
    a = Assumptions()
    # Placo: primera capa cada 0,70 m (floor(2.6/0.7)=3 +1+1=5); segunda 12.
    # Por cara: 8 * (5 + 12) = 136
    assert fasteners.wall_board_screws(8, 2.6, 1, 2, 1, a, first_layer_spacing_m=0.70) == 136


def test_ceiling_board_screws():
    a = Assumptions()
    # 5 perfiles de 3 m, tornillos cada 0,2 m: floor(15)+1 = 16 por línea
    assert fasteners.ceiling_board_screws(5, 3.0, 1, a) == 80
    assert fasteners.ceiling_board_screws(5, 3.0, 2, a) == 160
