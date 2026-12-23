#!/usr/bin/env python3
"""Comprobaciones de la instalación del cerebro que no gastan uso: no llaman a ningún modelo.

Uso (desde la carpeta del cerebro):
  python3 .claude/skills/instalar-cerebro/comprobar.py copia     guarda cómo están las fichas (antes de escribir)
  python3 .claude/skills/instalar-cerebro/comprobar.py tanda     ¿tienen nota todos los chats de la tanda?
  python3 .claude/skills/instalar-cerebro/comprobar.py carga     cuántos chats había, cuántos han entrado y cuáles faltan
  python3 .claude/skills/instalar-cerebro/comprobar.py citas     quita las «» a las frases que el dueño no escribió tal cual
  python3 .claude/skills/instalar-cerebro/comprobar.py reten     aparta las fuentes y resultados de esta tanda con listas de teléfonos o correos, y tapa claves
  python3 .claude/skills/instalar-cerebro/comprobar.py fichas    ¿se ha perdido alguna línea de antes? ¿enlaces rotos? ¿fichas de más de 40 líneas?
"""
import difflib, json, re, shutil, sys
from pathlib import Path

sys.dont_write_bytecode = True
from trocear import hechos      # también deja la salida en UTF-8, que en Windows no lo es

C = Path.cwd()
I = C / "instalacion"
TURNO = re.compile(r"(?m)^## ((?:Dueño|Claude) \[\d+\](?: · \d{4}-\d\d-\d\d)?|Sistema)[ \t]*$")
TEL = re.compile(r"(?<![\d.,/-])(?:\+34[ .-]?)?[6789]\d{2}(?:[ .-]?\d{3}){2}(?![\d.,/-])")
CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CLAVE = re.compile(r"gh[opsu]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{24,}|sbp_[a-f0-9]{30,}|xox[abp]-[A-Za-z0-9-]{20,}|AKIA[A-Z0-9]{16}|eyJhbGciOi[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_.-]{20,}|(?i:(?:contraseña|password|passwd|clave|token|secret|api[_-]?key)\s*(?:es|:|=)\s*)\S{6,}")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ -]?\d{4}){4,5}(?:[ -]?\d{1,4})?\b")
DNI = re.compile(r"\b\d{8}[- ]?[A-HJ-NP-TV-Z]\b|\b[XYZ][- ]?\d{7}[- ]?[A-Z]\b")


def norm(s):
    s = re.sub(r"[“”\"'`´‘’«»*_]", "", s.lower().replace(" ", " "))
    return re.sub(r"\s+", " ", s).strip()


def del_dueno():
    """Todo lo que el dueño escribió en los chats troceados, junto y normalizado."""
    out = []
    for f in sorted((I / "chats").glob("*.md")):
        tro = TURNO.split(f.read_text(encoding="utf-8", errors="ignore"))
        out += [tro[k + 1] for k in range(1, len(tro) - 1, 2) if tro[k].startswith("Dueño")]
    return norm("\n".join(out))


def citas():
    suyo = del_dueno()
    if not suyo:
        print("No hay chats en instalacion/chats/: no se puede comprobar."); return
    total = quitadas = 0

    def una(m):
        nonlocal total, quitadas
        d = m.group(1)
        if len(d) < 12:
            return m.group(0)          # etiquetas y nombres cortos no son citas
        total += 1
        trozos = [x for x in (norm(y).strip(" .,;:¿?¡!…") for y in re.split(r"…|\.\.\.", d)) if len(x) >= 8]
        if trozos and all(x in suyo for x in trozos):
            return m.group(0)
        quitadas += 1
        return d

    for f in sorted((I / "notas").glob("*.md")):
        t = f.read_text(encoding="utf-8")
        n = re.sub(r"«([^«»]+)»", una, t)
        if n != t:
            f.write_text(n, encoding="utf-8")
    print(f"citas entre «»: {total} · sin comillas por no ser literales del dueño: {quitadas}")


def originales():
    """Las fuentes y resultados que hay ahora mismo, con su ruta desde el cerebro."""
    return sorted(f.relative_to(C).as_posix() for c in ("fuentes", "resultados") for f in (C / c).rglob("*.md"))


def reten():
    # Solo mira lo que ha añadido esta tanda: lo que ya estaba lo usan sus fichas y no se mueve ni se cambia.
    lista = I / "fichas-antes" / "originales.json"
    de_antes = set(json.loads(lista.read_text(encoding="utf-8"))) if lista.exists() else set()
    apartadas = tapadas = 0
    (I / "retenidas").mkdir(parents=True, exist_ok=True)
    for carpeta in ("fuentes", "resultados"):
        for f in sorted((C / carpeta).rglob("*.md")):
            if f.relative_to(C).as_posix() in de_antes:
                continue
            t = f.read_text(encoding="utf-8", errors="ignore")
            tel = {re.sub(r"\D", "", x)[-9:] for x in TEL.findall(t)}
            cor = {x.lower() for x in CORREO.findall(t)}
            if len(tel) >= 3 or len(cor) >= 4:
                destino, n = I / "retenidas" / f.name, 2
                while destino.exists():        # dos con el mismo nombre: no se pisa ninguno
                    destino = I / "retenidas" / f"{f.stem}-{n}.md"; n += 1
                shutil.move(str(f), str(destino)); apartadas += 1
                print(f"  apartada: {carpeta}/{f.name} ({len(tel)} teléfonos, {len(cor)} correos)")
                continue
            n = CLAVE.sub("[no se guarda]", IBAN.sub("[cuenta bancaria: no se guarda]", DNI.sub("[documento de identidad: no se guarda]", t)))
            if n != t:
                f.write_text(n, encoding="utf-8"); tapadas += 1
    print(f"apartadas en instalacion/retenidas/: {apartadas} · archivos con algo tapado: {tapadas}")
    if apartadas:
        print("Dile al dueño que hay archivos apartados por llevar listas de contactos, y que decida él si entran.")


def tanda():
    """Los chats de la tanda sin nota: no se han leído, aunque progreso.md diga que sí."""
    sin = [f.name for f in sorted((I / "chats").glob("*.md"))
           if not ((I / "notas" / f.name).exists() and (I / "notas" / f.name).read_text(encoding="utf-8", errors="ignore").strip())]
    for n in sin:
        print(f"  SIN LEER · {n}")
    print(f"chats de la tanda: {len(list((I / 'chats').glob('*.md')))} · sin nota: {len(sin)}")
    return 1 if sin else 0


def carga():
    p = I / "carga.json"
    if not p.exists():
        print("No hay instalacion/carga.json: lanza antes trocear.py."); return 1
    d = json.loads(p.read_text(encoding="utf-8"))
    ya = hechos()
    faltan = [(c, sum(n not in ya for n in c["partes"])) for c in d["entran"]]
    faltan = [(c, k) for c, k in faltan if k]
    print(f"Chats que había: {d['total']} · han entrado enteros: {len(d['entran']) - len(faltan)} · faltan: {len(faltan)}")
    print(f"No se leen: {d['cortos']} por cortos y {d['viejos']} sin mensajes desde el {d['desde']}")
    for c, k in faltan:
        print(f"  FALTA · {c['titulo']} (último mensaje: {c['ultimo']}; {k} de {len(c['partes'])} partes)")
    print("LA CARGA NO HA TERMINADO: lanza otra vez trocear.py y sigue con la tanda siguiente." if faltan else "CARGA COMPLETA.")
    return 1 if faltan else 0


def datos(p):
    return [l.rstrip() for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("- ")]


def nucleo(l):
    l = re.sub(r"\s*·\s*[a-z]{3}-\d\d\s*$", "", l)
    return re.sub(r"\s+", " ", re.sub(r"\s*\[\[[^\]]+\]\]", "", l)).strip()


def fichas():
    F = C / "fichas"
    antes = I / "fichas-antes"
    hoy = {p.stem: datos(p) for p in F.glob("*.md")}
    perdidas = 0
    if antes.exists():
        todo = {nucleo(l) for ls in hoy.values() for l in ls}
        for p in sorted(antes.glob("*.md")):
            for l in datos(p):
                k = nucleo(l)
                if k in todo:
                    continue
                cerca = difflib.get_close_matches(k, list(todo), n=1, cutoff=0.0)
                ops = difflib.SequenceMatcher(None, k.split(), cerca[0].split(), autojunk=False).get_opcodes() if cerca else [("delete",)]
                if all(o[0] in ("equal", "insert") for o in ops):
                    continue           # solo se le ha añadido algo
                perdidas += 1
                print(f"  CAMBIADA O PERDIDA · {p.stem}\n     antes: {l[:260]}\n     hoy:   {(cerca[0] if cerca else '')[:260]}")
    rotos = largas = 0
    for n, p in sorted((x.stem, x) for x in F.glob("*.md")):
        t = p.read_text(encoding="utf-8")
        for e in re.findall(r"\[\[([^\]|#]+)", t):
            e = e.strip()
            if not ((F / f"{e}.md").exists() or (C / f"{e}.md").exists() or (C / e).exists()):
                rotos += 1; print(f"  ENLACE ROTO · {n}: [[{e}]]")
        sec, cuenta = None, {}
        for l in t.splitlines():
            if l.startswith("## "):
                sec = l[3:].strip(); cuenta[sec] = 0
            elif l.startswith("- ") and sec and not re.match(r"- [^\n]*: \[\[[a-z0-9-]+\]\] · [a-z]{3}-\d\d$", l):
                cuenta[sec] += 1
        c = sum(v for s, v in cuenta.items() if s not in ("Dónde mirar", "Reanudar"))
        if c > 40 and n not in ("yo", "como-trabajo"):
            largas += 1; print(f"  LARGA · {n}: {c}")
    print(f"fichas: {len(hoy)} · líneas de antes cambiadas o perdidas: {perdidas} · enlaces rotos: {rotos} · fichas de más de 40 líneas: {largas}")


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    if orden == "copia":
        d = I / "fichas-antes"
        if d.exists():
            print("Ya hay copia de esta tanda, se deja como está:", d)     # se cortó a medias: la buena es la de antes
        else:
            ya = originales()
            shutil.copytree(C / "fichas", d)
            (d / "originales.json").write_text(json.dumps(ya, ensure_ascii=False), encoding="utf-8")
            print("copia de las fichas en", d)
    elif orden == "tanda": sys.exit(tanda())
    elif orden == "carga": sys.exit(carga())
    elif orden == "citas": citas()
    elif orden == "reten": reten()
    elif orden == "fichas": fichas()
    else: print(__doc__)
