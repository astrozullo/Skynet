"""Cruscotto Skynet con doppio clic su Windows (senza finestra del terminale).
Se qualcosa va storto all'avvio, l'errore compare in una finestra invece di perdersi."""
import sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
if __name__ == '__main__':
    try:
        import cruscotto
        cruscotto.principale([])
    except Exception:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror('Cruscotto Skynet: errore di avvio', traceback.format_exc())
