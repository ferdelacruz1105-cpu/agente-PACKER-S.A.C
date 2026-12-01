import os
import sqlite3
from pathlib import Path

DB_PATH = (
    Path("/tmp/packer_datos.db")
    if os.environ.get("VERCEL")
    else Path(__file__).resolve().parent / "packer_datos.db"
)

REGISTROS_INICIALES = [
    ("CT-202012", "Caja para torta", "20 x 20 x 12 cm", "Cartón microcorrugado / folkote", 1.80, 450, "Disponible"),
    ("CT-252515", "Caja para torta", "25 x 25 x 15 cm", "Cartón microcorrugado / folkote", 2.30, 320, "Disponible"),
    ("CT-303018", "Caja para torta", "30 x 30 x 18 cm", "Cartón microcorrugado / folkote", 2.90, 180, "Disponible"),
    ("CT-353520", "Caja para torta", "35 x 35 x 20 cm", "Cartón microcorrugado / folkote", 3.60, 95, "Stock bajo"),
    ("CT-202015", "Caja para torta", "20 x 20 x 15 cm", "Cartón dúplex resistente", 2.10, 260, "Disponible"),
    ("CT-282818", "Caja para torta", "28 x 28 x 18 cm", "Cartón microcorrugado / folkote", 2.75, 140, "Disponible"),
    ("CT-323220", "Caja para torta", "32 x 32 x 20 cm", "Cartón microcorrugado / folkote", 3.25, 75, "Stock bajo"),
    ("CT-404022", "Caja para torta", "40 x 40 x 22 cm", "Cartón corrugado doble onda", 4.50, 50, "Stock bajo"),
    ("CP-500CLS", "Caja para panetón", "500 g estándar", "Cartón folcote impreso", 1.95, 600, "Disponible"),
    ("CP-900CLS", "Caja para panetón", "900 g clásico", "Cartón folcote impreso", 2.40, 850, "Disponible"),
    ("CP-900PRM", "Caja para panetón", "900 g premium", "Cartón folcote plastificado mate", 3.20, 310, "Disponible"),
    ("CP-900VNT", "Caja para panetón", "900 g con ventana", "Cartón folcote + lámina PVC", 3.50, 190, "Disponible"),
    ("CP-1000DLX", "Caja para panetón", "1 kg edición especial", "Cartón rígido / folcote", 4.10, 120, "Disponible"),
    ("CP-500KFT", "Caja para panetón", "500 g kraft", "Cartón kraft natural", 1.85, 400, "Disponible"),
    ("BR-2222", "Base rígida para torta", "22 x 22 cm", "Base laminada rígida", 1.50, 500, "Disponible"),
    ("BR-2626", "Base rígida para torta", "26 x 26 cm", "Base laminada rígida", 1.85, 380, "Disponible"),
    ("BR-3232", "Base rígida para torta", "32 x 32 cm", "Base laminada rígida", 2.40, 210, "Disponible"),
    ("BR-3838", "Base rígida para torta", "38 x 38 cm", "Base laminada rígida", 3.10, 110, "Disponible"),
    ("BR-24RD", "Base rígida para torta", "24 cm diámetro", "Base circular laminada", 1.65, 290, "Disponible"),
    ("BR-30RD", "Base rígida para torta", "30 cm diámetro", "Base circular laminada", 2.20, 165, "Disponible"),
]


def inicializar_bd() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS inventario_packer (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT NOT NULL UNIQUE,
                categoria TEXT NOT NULL,
                medida TEXT NOT NULL,
                material TEXT NOT NULL,
                precio_unitario REAL NOT NULL,
                stock INTEGER NOT NULL,
                estado TEXT NOT NULL
            )
            """
        )
        cur.execute("SELECT COUNT(*) FROM inventario_packer")
        total = cur.fetchone()[0]
        if total == 0:
            cur.executemany(
                """
                INSERT INTO inventario_packer (
                    codigo, categoria, medida, material, precio_unitario, stock, estado
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                REGISTROS_INICIALES,
            )
        conn.commit()
    finally:
        conn.close()


def buscar_inventario(termino: str | None = None) -> dict:
    if not DB_PATH.exists():
        return {
            "disponible": False,
            "error": "Base de datos externa no disponible.",
            "items": [],
        }

    try:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        if termino and termino.strip():
            patron = f"%{termino.strip()}%"
            cur.execute(
                """
                SELECT codigo, categoria, medida, material, precio_unitario, stock, estado
                FROM inventario_packer
                WHERE LOWER(codigo) LIKE LOWER(?)
                   OR LOWER(categoria) LIKE LOWER(?)
                   OR LOWER(medida) LIKE LOWER(?)
                   OR LOWER(material) LIKE LOWER(?)
                   OR LOWER(estado) LIKE LOWER(?)
                ORDER BY categoria, codigo
                LIMIT 15
                """,
                (patron, patron, patron, patron, patron),
            )
        else:
            cur.execute(
                """
                SELECT codigo, categoria, medida, material, precio_unitario, stock, estado
                FROM inventario_packer
                ORDER BY categoria, codigo
                LIMIT 20
                """
            )

        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return {"disponible": True, "error": None, "items": rows}
    except sqlite3.Error:
        return {
            "disponible": False,
            "error": "Error al consultar la base de datos externa.",
            "items": [],
        }