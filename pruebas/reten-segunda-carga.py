"""comprobar.py reten solo toca lo de esta tanda. Uso: python3 pruebas/reten-segunda-carga.py"""
import subprocess, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "plantilla/.claude/skills/instalar-cerebro"
LISTA = "Contactos\n" + "\n".join(f"persona{n}@ejemplo.test 6000000{n}0" for n in range(10, 15))
CLAVE = "password: no-es-una-clave-real"

with tempfile.TemporaryDirectory() as tmp:
    c = Path(tmp).resolve()
    for d in ("fichas", "fuentes/plaud", "resultados", "instalacion"):
        (c / d).mkdir(parents=True)
    pon = lambda r, t: (c / r).write_text(t, encoding="utf-8")
    lee = lambda r: (c / r).read_text(encoding="utf-8")

    def lanzar(orden):
        r = subprocess.run([sys.executable, str(SKILL / "comprobar.py"), orden], cwd=c, capture_output=True)
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")

    pon("fichas/yo.md", "# Yo\n")
    pon("fuentes/vieja.md", LISTA); pon("resultados/viejo.md", CLAVE)
    lanzar("copia")
    pon("fuentes/nueva.md", LISTA + "\nA"); pon("fuentes/plaud/nueva.md", LISTA + "\nB"); pon("resultados/nuevo.md", CLAVE)
    lanzar("copia")          # tras un corte: no cambia lo que había antes de la tanda
    lanzar("reten")
    assert lee("fuentes/vieja.md") == LISTA, "ha tocado una fuente de antes"
    assert lee("resultados/viejo.md") == CLAVE, "ha cambiado un resultado de antes"
    assert not (c / "fuentes/nueva.md").exists() and not (c / "fuentes/plaud/nueva.md").exists(), "no ha apartado lo nuevo"
    assert sorted(x.read_text(encoding="utf-8")[-1] for x in (c / "instalacion/retenidas").glob("*.md")) == ["A", "B"], "se ha pisado una"
    assert "no-es-una" not in lee("resultados/nuevo.md"), "no ha tapado la clave nueva"
    lanzar("fichas")
print("BIEN: reten solo toca lo de esta tanda y no pisa ninguna")
