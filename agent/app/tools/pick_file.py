"""Diálogo nativo de seleção de arquivo .FDB.

Executado em um processo separado (o Tk precisa da thread principal do processo e não
pode rodar dentro do servidor). Imprime em stdout um JSON ``{"path": "..."}``; caminho
vazio quando o usuário cancela.
"""

from __future__ import annotations

import json
import sys


def main() -> None:
    try:
        import tkinter as tk  # noqa: PLC0415
        from tkinter import filedialog  # noqa: PLC0415
    except ImportError:
        print(json.dumps({"error": "tkinter indisponível"}))
        sys.exit(2)

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)  # diálogo na frente do navegador
    path = filedialog.askopenfilename(
        title="Selecione o banco Firebird",
        filetypes=[("Banco Firebird", "*.fdb *.FDB *.gdb *.GDB"), ("Todos os arquivos", "*.*")],
    )
    root.destroy()
    print(json.dumps({"path": path or ""}))


if __name__ == "__main__":
    main()
