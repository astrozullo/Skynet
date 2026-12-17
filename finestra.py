"""Skynet: finestra minima. Usa tkinter, che fa parte della libreria standard di Python.

Uso: py finestra.py [--memoria FILE]   oppure doppio clic su Skynet.pyw
La finestra invia a Skynet gli stessi comandi del terminale (vedi LINGUAGGIO.md).
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import argparse, queue, sys, threading, traceback
import tkinter as tk
from tkinter import scrolledtext
from pathlib import Path
from skynet import VERSIONE, QUI, testo, crea_sessione

COLORI = {'comando': '#6b6b6b', 'errore': '#b00020', 'domanda': '#7a4b00', 'soluzione': '#1b5e20',
          'nessuna_soluzione': '#b00020', 'memoria': '#0d47a1', 'controllo': '#4a148c',
          'autorisposta': '#4a148c', 'controprova': '#7a4b00'}


class Finestra:
    def __init__(self, radice, sessione, memoria):
        self.r = radice
        self.s = sessione
        self.coda = queue.Queue()
        self.occupato = False
        radice.title('Skynet %s' % VERSIONE)
        radice.geometry('1000x720')
        radice.minsize(700, 480)
        mono = ('Consolas', 10) if sys.platform == 'win32' else ('DejaVu Sans Mono', 10)

        # Risposte di Skynet
        self.out = scrolledtext.ScrolledText(radice, wrap='word', font=mono, state='disabled', height=20)
        self.out.pack(fill='both', expand=True, padx=8, pady=(8, 4))
        for tag, colore in COLORI.items():
            self.out.tag_configure(tag, foreground=colore)
        self.out.tag_configure('domanda', background='#fff3cd')
        self.out.tag_configure('soluzione', font=mono + ('bold',))

        # Riga della risposta alle domande
        riga = tk.Frame(radice)
        riga.pack(fill='x', padx=8, pady=4)
        self.etichetta = tk.Label(riga, text='Nessuna domanda in sospeso', anchor='w')
        self.etichetta.pack(side='left')
        self.bottone_risposta = tk.Button(riga, text='Rispondi', width=10, command=self.rispondi, state='disabled')
        self.bottone_risposta.pack(side='right')
        self.risposta = tk.Entry(riga, width=18, font=mono, state='disabled')
        self.risposta.pack(side='right', padx=6)
        self.risposta.bind('<Return>', lambda e: self.rispondi())

        # Comandi da inviare
        basso = tk.Frame(radice)
        basso.pack(fill='x', padx=8, pady=4)
        tk.Label(basso, text='Comandi (uno per riga, Ctrl+Invio per inviare):', anchor='w').pack(fill='x')
        self.ingresso = scrolledtext.ScrolledText(basso, wrap='none', font=mono, height=8, undo=True)
        self.ingresso.pack(side='left', fill='both', expand=True)
        self.ingresso.bind('<Control-Return>', self.invia_ingresso)
        bottoni = tk.Frame(basso)
        bottoni.pack(side='right', fill='y', padx=(6, 0))
        self.bottone_invia = tk.Button(bottoni, text='Invia', width=14, command=self.invia_ingresso)
        self.bottone_invia.pack(pady=(0, 4))
        tk.Button(bottoni, text='Copia risposte', width=14, command=self.copia).pack(pady=4)
        tk.Button(bottoni, text='Pulisci', width=14, command=self.pulisci).pack(pady=4)

        self.stato = tk.Label(radice, anchor='w', relief='sunken', padx=6)
        self.stato.pack(fill='x', side='bottom')
        self.memoria = memoria
        self.pronto()
        self.scrivi('Skynet %s. Incolla i comandi in basso e premi Invia. Scrivi aiuto per l\'elenco.\n' % VERSIONE,
                    'comando')
        self.ingresso.focus_set()

    # ------------------------------------------------------------ uscita
    def scrivi(self, s, tag=None):
        self.out.configure(state='normal')
        self.out.insert('end', s, tag or ())
        self.out.configure(state='disabled')
        self.out.see('end')

    def pronto(self, extra=''):
        self.stato.configure(text='Pronto | memoria: %s%s' % (self.memoria, extra))

    def copia(self):
        self.r.clipboard_clear()
        self.r.clipboard_append(self.out.get('1.0', 'end-1c'))
        self.pronto(' | risposte copiate negli appunti')

    def pulisci(self):
        self.out.configure(state='normal')
        self.out.delete('1.0', 'end')
        self.out.configure(state='disabled')

    # ------------------------------------------------------------ invio comandi
    def invia_ingresso(self, evento=None):
        righe = self.ingresso.get('1.0', 'end-1c').splitlines()
        if self.invia(righe):
            self.ingresso.delete('1.0', 'end')
        return 'break'

    def rispondi(self):
        if self.occupato or str(self.risposta.cget('state')) == 'disabled':
            return
        v = self.risposta.get().strip()
        if not v:
            return
        self.risposta.delete(0, 'end')        # va svuotato prima che invia() disattivi il campo
        if not self.invia(['risposta ' + v]):
            self.risposta.insert(0, v)

    def invia(self, righe):
        righe = [r.strip() for r in righe if r.split('#', 1)[0].strip()]
        if self.occupato or not righe:
            return False
        self.occupato = True
        for w in (self.bottone_invia, self.bottone_risposta, self.risposta):
            w.configure(state='disabled')
        self.stato.configure(text='Skynet sta lavorando... (la ricerca può durare fino al tempo impostato)')
        threading.Thread(target=self.lavora, args=(righe,), daemon=True).start()
        self.r.after(100, self.controlla)
        return True

    def lavora(self, righe):
        # Gira in un thread separato: la finestra resta reattiva durante la ricerca.
        for r in righe:
            if r.lower() == 'esci':
                self.coda.put(('esci', None))
                return
            self.coda.put(('comando', r))
            try:
                eventi = self.s.esegui(r)
            except Exception:
                eventi = [dict(tipo='errore', messaggio='errore interno:\n' + traceback.format_exc())]
            for e in eventi:
                self.coda.put(('evento', e))
        self.coda.put(('fine', None))

    def controlla(self):
        try:
            while True:
                tipo, v = self.coda.get_nowait()
                if tipo == 'comando':
                    self.scrivi('> ' + v + '\n', 'comando')
                elif tipo == 'evento':
                    self.scrivi(testo(v) + '\n', v['tipo'] if v['tipo'] in COLORI else None)
                elif tipo == 'esci':
                    self.r.destroy()
                    return
                elif tipo == 'fine':
                    self.occupato = False
        except queue.Empty:
            pass
        if self.occupato:
            self.r.after(100, self.controlla)
            return
        self.bottone_invia.configure(state='normal')
        c = self.s.compito
        if c is not None and c.attesa is not None:
            self.etichetta.configure(text='Domanda: risultato per %s ?' % c.punto(c.attesa['punto']))
            self.risposta.configure(state='normal')
            self.risposta.delete(0, 'end')
            self.bottone_risposta.configure(state='normal')
            self.risposta.focus_set()
        else:
            self.etichetta.configure(text='Nessuna domanda in sospeso')
            self.risposta.configure(state='normal')
            self.risposta.delete(0, 'end')
            self.risposta.configure(state='disabled')
            self.ingresso.focus_set()
        self.pronto()


def principale(argv=None):
    ap = argparse.ArgumentParser(description='Skynet %s: finestra' % VERSIONE)
    ap.add_argument('--memoria', type=Path, default=QUI / 'memoria_skynet.json')
    a = ap.parse_args(argv)
    if sys.platform == 'win32':
        try:                                   # testo nitido sugli schermi ad alta risoluzione
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    radice = tk.Tk()
    Finestra(radice, crea_sessione(a.memoria), a.memoria)
    radice.mainloop()


if __name__ == '__main__':
    principale()
