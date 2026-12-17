"""Avvio con doppio clic su Windows (senza finestra del terminale).
Se qualcosa va storto all'avvio, l'errore compare in una finestra invece di perdersi."""
import sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
# Il blocco sotto è protetto: la ricerca su più processi (parallelo.py) avvia processi di lavoro che, su Windows,
# riimportano questo file; senza la protezione ognuno aprirebbe una finestra.
if __name__ == '__main__':
    try:
        import finestra
        finestra.principale([])
    except Exception:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror('Skynet: errore di avvio', traceback.format_exc())
