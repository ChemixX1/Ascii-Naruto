import os
from pathlib import Path
import shutil
import subprocess
import sys


sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent
CHECK = (
    "import sys; "
    "assert sys.version_info >= (3, 12), 'Se necesita Python 3.12 o superior'; "
    "import tkinter, numpy; from PIL import Image, ImageTk"
)


def candidatos():

    opciones = [
        (str(BASE / ".venv" / "Scripts" / "python.exe"),),
        (sys.executable,),
        (str(Path.home() / ".cache" / "codex-runtimes" /
             "codex-primary-runtime" / "dependencies" / "python" / "python.exe"),),
    ]
    launcher = shutil.which("py")
    if launcher:
        opciones.extend([(launcher, "-3.12"), (launcher, "-3.13"), (launcher, "-3")])
    python = shutil.which("python")
    if python:
        opciones.append((python,))
    vistos = set()
    for opcion in opciones:
        clave = tuple(os.path.normcase(parte) for parte in opcion)
        if clave in vistos or not Path(opcion[0]).is_file():
            continue
        vistos.add(clave)
        yield opcion


def main():
    destino = BASE / "madara.py"
    if not destino.is_file():
        print("No se encuentra madara.py. Mantén juntos los archivos del proyecto.")
        return 1

    entorno = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    for candidato in candidatos():
        try:
            resultado = subprocess.run(
                [*candidato, "-c", CHECK],
                cwd=str(BASE), env=entorno, capture_output=True,
                timeout=20, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if resultado.returncode != 0:
            continue
        try:
            return subprocess.run(
                [*candidato, str(destino), *sys.argv[1:]],
                cwd=str(BASE), env=entorno, check=False,
            ).returncode
        except KeyboardInterrupt:
            return 130
        except OSError as error:
            print("No se pudo abrir la animación: {}".format(error))
            return 1

    print("No se encontró Python 3.12 o superior con Tkinter, NumPy y Pillow.")
    print("Instala Python 3.12+ con la opción Tcl/Tk y, en esta carpeta, ejecuta:")
    print("  python -m pip install -r requirements.txt")
    print("Después vuelve a abrir INICIAR.cmd o ejecuta: python iniciar.py")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
