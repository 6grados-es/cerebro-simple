#!/usr/bin/env python3
"""Prueba de la carga de chats grandes: ninguno se queda fuera y no se pierde texto. No llama a ningún modelo.

Uso: python3 pruebas/carga-grande.py [carpeta de la skill instalar-cerebro]
Monta un cerebro de juguete en una carpeta temporal con un chat que no cabe en una tanda, un turno larguísimo, un mensaje
suelto muy largo, acentos y emojis, hace de lector (apunta cada archivo y lo borra) y repite tandas hasta completar.
En Windows vale tal cual. Para imitarlo en Mac: PYTHONUTF8=0 LC_ALL=es_ES.ISO8859-1 python3.12 pruebas/carga-grande.py
"""
import json, locale, os, re, subprocess, sys, tempfile, zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

SKILL = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "plantilla/.claude/skills/instalar-cerebro").resolve()
AHORA = datetime.now(timezone.utc)
marcas = []


def marca():
    marcas.append(f"MARCA{len(marcas):05d}X")
    return marcas[-1]


def texto(n, sep="\n\n"):
    """Unos n caracteres con una marca única cada poco."""
    out, largo = [], 0
    while largo < n:
        x = f"{marca()} El niño pidió más información sobre la acrobacia 🤸 y el cartón «así» costó 12 €."
        out.append(x); largo += len(x) + len(sep)
    return sep.join(out)


def conv(dias, nombre, textos):
    f = AHORA - timedelta(days=dias)
    return {"uuid": f"{len(nombre):04d}{dias:04d}-x", "name": nombre, "created_at": f.isoformat(), "chat_messages": [
        {"sender": "human" if i % 2 == 0 else "assistant", "text": t, "created_at": (f + timedelta(minutes=i)).isoformat()}
        for i, t in enumerate(textos)]}


def main():
    raiz = Path(tempfile.mkdtemp(prefix="carga-"))
    cerebro = raiz / "Nube de prueba" / "Cerebro"
    for d in ("instalacion", "fichas"):
        (cerebro / d).mkdir(parents=True)
    grandes = [conv(1, "Peque de ayer", [texto(300) for _ in range(4)]),
               conv(2, "Enorme, más que una tanda 🤸", [texto(40_000) for _ in range(50)]),
               conv(3, "Transcripción pegada (un turno)", [texto(400_000), texto(500), texto(300)]),
               conv(4, "Un turno sin saltos", [texto(200_000, sep=" "), texto(500), texto(300)]),
               conv(5, "Mensaje suelto muy largo", [texto(120_000), texto(200)])]
    normales = [conv(6 + k % 20, f"Chat número {k} ñ" + "·" * k, [texto(30_000) for _ in range(4)]) for k in range(15)]
    n_marcas = len(marcas)
    fuera = [conv(90, "Antiguo", [texto(200) for _ in range(4)]), conv(2, "Corto", ["hola", "qué tal"])]
    with zipfile.ZipFile(cerebro / "instalacion" / "export-1.zip", "w") as z:
        z.writestr("conversations.json", json.dumps(grandes + fuera, ensure_ascii=False))
    with zipfile.ZipFile(cerebro / "instalacion" / "export-2.zip", "w") as z:
        z.writestr("conversations.json", json.dumps(normales + grandes[:1], ensure_ascii=False))
    proyectos = raiz / "casa" / ".claude" / "projects"
    code, propia = proyectos / "trabajo", proyectos / re.sub(r"[^A-Za-z0-9]", "-", str(cerebro.resolve()))
    del marcas[n_marcas:]

    def linea(t, quien="user", mas=0):
        return json.dumps({"type": quien, "timestamp": (datetime.now(timezone.utc) + timedelta(seconds=mas)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                           "message": {"role": quien, "content": t}}, ensure_ascii=False) + "\n"
    for d in (code, propia):
        d.mkdir(parents=True)
    vivo = code / "vivo0001.jsonl"
    vivo.write_text("".join(linea(texto(400), q, -60) for q in ("user", "assistant", "user", "assistant")), encoding="utf-8")
    (propia / "propia01.jsonl").write_text("".join(linea("NO DEBE ENTRAR") for _ in range(4)), encoding="utf-8")

    env = {**os.environ, "HOME": str(raiz / "casa"), "USERPROFILE": str(raiz / "casa")}

    def lanzar(guion, *args):
        r = subprocess.run([sys.executable, str(SKILL / guion), *args], cwd=cerebro, env=env, capture_output=True)
        sal = r.stdout.decode("utf-8", "replace")
        if b"Traceback" in r.stderr:
            sys.exit(f"✗ {guion} falla:\n" + r.stderr.decode("utf-8", "replace")[-900:])
        return r.returncode, sal

    inst, leido, tandas = cerebro / "instalacion", [], 0
    (inst / "fuera-por-tope.md").write_text("Chats que no se han leído\n", encoding="utf-8")
    fallos = []
    while tandas < 12:
        _, sal = lanzar("trocear.py", *(["--code-todas"] if tandas == 0 else []))
        arch = sorted((inst / "chats").glob("*.md"))
        if not arch:
            break
        tandas += 1
        textos = {a.name: a.read_text(encoding="utf-8") for a in arch}
        total, mayor = sum(map(len, textos.values())), max(map(len, textos.values()))
        print(f"tanda {tandas}: {len(arch)} archivos, {total // 1000} mil caracteres, el mayor {mayor // 1000} mil")
        if total > 1_500_000 or mayor > 91_000:
            fallos.append("una tanda o una parte pasa de su tope")
        leido += [x.split("\n", 1)[1] for x in textos.values()]      # sin la línea del título, que copia la primera frase
        lanzar("comprobar.py", "copia")
        (inst / "notas").mkdir(exist_ok=True)
        for k, a in enumerate(arch[1:]):
            (inst / "notas" / a.name).write_text("nada\n", encoding="utf-8")
        if lanzar("comprobar.py", "tanda")[0] != 1:
            fallos.append("no avisa de un chat sin nota")
        (inst / "notas" / arch[0].name).write_text("tema | Lo que sé | «El niño pidió más información sobre la acrobacia» | x | \n", encoding="utf-8")
        if lanzar("comprobar.py", "tanda")[0] != 0 or "sin comillas por no ser literales del dueño: " not in lanzar("comprobar.py", "citas")[1]:
            fallos.append("falla la comprobación de notas o la de citas")
        with open(inst / "progreso.md", "a", encoding="utf-8") as f:
            f.write("".join(f"- {a.name}\n" for a in arch))
        for d in ("chats", "notas"):
            for a in (inst / d).glob("*.md"):
                a.unlink()
        with open(vivo, "a", encoding="utf-8") as f:       # el chat abierto sigue creciendo mientras se instala
            f.write(linea("DESPUÉS " * 15_000, mas=5))
        cod, sal = lanzar("comprobar.py", "carga")
        print("  " + sal.splitlines()[0] + " → " + sal.splitlines()[-1])
        if cod == 0:
            break
    todo = "\n".join(leido)
    vistas = Counter(re.findall(r"MARCA\d{5}X", todo))
    veces = {m: vistas[m] for m in marcas}
    perdidas, repes = [m for m, v in veces.items() if v == 0], [m for m, v in veces.items() if v > 1]
    if perdidas: fallos.append(f"{len(perdidas)} trozos de texto perdidos de {len(marcas)}")
    if repes: fallos.append(f"{len(repes)} trozos repetidos")
    if "NO DEBE ENTRAR" in todo: fallos.append("entra la carpeta del propio cerebro")
    if "DESPUÉS" in todo: fallos.append("entra lo escrito después de empezar")
    if todo.count("🤸") < len(marcas) or "�" in todo: fallos.append("acentos o emojis estropeados")
    if "CARGA COMPLETA" not in sal: fallos.append("la carga no se completa")
    if "Chats que había: 23 · han entrado enteros: 21 · faltan: 0" not in sal: fallos.append("el cuadre no sale: " + sal.splitlines()[0])
    if (inst / "fuera-por-tope.md").exists(): fallos.append("queda el aviso de la versión anterior")
    print(f"{sys.platform} · Python {sys.version.split()[0]} · codificación del sistema: {locale.getpreferredencoding(False)} · {len(marcas)} marcas")
    print("\n".join("✗ " + f for f in fallos) if fallos else f"✓ todo el texto ha entrado, una sola vez, en {tandas} tandas")
    return 1 if fallos else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
