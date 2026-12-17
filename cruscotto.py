"""Skynet: cruscotto in sola lettura.

Mostra le ricerche che Claude ha fatto con Skynet e la libreria delle formule salvate.
Non esegue Skynet e non scrive nessun file: legge soltanto.

Da dove prende i dati
- Cartella `registro` (accanto a questo file, oppure --registro CARTELLA): per ogni lavoro due file
  con lo stesso nome, per esempio
      2026-12-17_1014_ipotenusa.sky     i comandi dati a Skynet; le righe "# richiesta: ..." sono
                                        la richiesta dell'utente in italiano, scritta prima di "compito"
      2026-12-17_1014_ipotenusa.jsonl   l'uscita di:  py skynet.py --json 2026-12-17_1014_ipotenusa.sky
  Un file può contenere più compiti: ogni compito diventa una riga del cruscotto.
- `memoria_skynet.json` (o --memoria FILE): la libreria delle formule, letta senza modificarla.

Solo libreria standard di Python (tkinter, json, pathlib): nessun pacchetto da installare, nessuna rete.
Uso: doppio clic su Cruscotto.pyw   oppure   py cruscotto.py [--registro CARTELLA] [--memoria FILE]
"""
import argparse, json, re, sys
import tkinter as tk
from tkinter import ttk, scrolledtext
from pathlib import Path
from datetime import datetime

QUI = Path(__file__).resolve().parent
AGGIORNA_MS = 3000          # ogni quanto ricontrollare la cartella

# bollino: (sfondo, testo, etichetta)
BOLLINI = {
    'verde':   ('#E3F1E6', '#1B5E20', 'FORMULA CONTROLLATA'),
    'arancio': ('#FFF1D6', '#7A4B00', 'DA RICONTROLLARE'),
    'domanda': ('#FFF1D6', '#7A4B00', 'DOMANDA APERTA'),
    'rosso':   ('#FBE4E4', '#9B1C1C', 'NON USARE'),
    'grigio':  ('#ECEFF2', '#4A5563', 'INCOMPLETO'),
}
SPIEGAZIONE = {
    'verde': 'La formula rispetta tutti i dati e la controprova (o la prova finale). Si può usare.',
    'arancio': 'La formula rispetta gli esempi, ma non c\'erano dati per la prova finale. Da ricontrollare.',
    'domanda': 'Skynet aveva una domanda e nessuno ha risposto: la ricerca non è finita.',
    'rosso': 'Nessuna formula trovata, oppure formula respinta dai controlli. Non usare.',
    'grigio': 'Il registro non contiene un esito: ricerca non lanciata, interrotta o ancora in corso.',
}


# ------------------------------------------------------------------ lettura dei file
def leggi_testo(p):
    """Legge un file di testo in UTF-8 o UTF-16 (PowerShell 5.1 con '>' scrive in UTF-16)."""
    b = p.read_bytes()
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return b.decode('utf-16')
    return b.decode('utf-8-sig', errors='replace')


def leggi_eventi(p):
    eventi = []
    for riga in leggi_testo(p).splitlines():
        riga = riga.strip()
        if not riga:
            continue
        try:
            e = json.loads(riga)
        except ValueError:
            e = dict(tipo='illeggibile', messaggio=riga[:300])
        if isinstance(e, dict):
            eventi.append(e)
    return eventi


def leggi_comandi(p):
    """Dal file .sky: per ogni compito, nell'ordine, la richiesta in italiano e i comandi."""
    compiti, richiesta, attuale = [], [], None
    if not p.exists():
        return compiti
    for riga in leggi_testo(p).splitlines():
        r = riga.strip()
        if r.startswith('#'):
            corpo = r.lstrip('#').strip()
            if corpo.lower().startswith('richiesta:'):
                richiesta.append(corpo[len('richiesta:'):].strip())
            continue
        comando = r.split('#', 1)[0].strip()
        if not comando:
            continue
        if comando.split()[0].lower() == 'compito':
            attuale = dict(richiesta=' '.join(richiesta), comandi=[])
            compiti.append(attuale)
            richiesta = []
        if attuale is not None:
            attuale['comandi'].append(comando)
    return compiti


def dividi_per_compito(eventi):
    """Un gruppo di eventi per ogni 'compito ... aperto' (gli eventi prima del primo compito vanno nel primo)."""
    gruppi, prima = [], []
    for e in eventi:
        if e.get('tipo') == 'ok' and str(e.get('messaggio', '')).startswith('compito ') and ' aperto' in e['messaggio']:
            gruppi.append(dict(nome=e['messaggio'].split()[1], eventi=prima + [e]))
            prima = []
        elif gruppi:
            gruppi[-1]['eventi'].append(e)
        else:
            prima.append(e)
    if prima and not gruppi:
        gruppi.append(dict(nome='(senza compito)', eventi=prima))
    return gruppi


def esito(eventi):
    """Colore del bollino e l'evento che lo decide (l'ultimo esito del compito)."""
    for e in reversed(eventi):
        t = e.get('tipo')
        if t == 'soluzione':
            s = e.get('stato', '')
            if s == 'superata':
                return 'verde', e
            if s.startswith('respinta'):
                return 'rosso', e
            return 'arancio', e
        if t == 'nessuna_soluzione':
            return 'rosso', e
        if t == 'domanda':
            return 'domanda', e
    return 'grigio', None


def carica_registro(cartella):
    lavori = []
    if not cartella.is_dir():
        return lavori
    for pj in sorted(cartella.glob('*.jsonl')):
        try:
            eventi = leggi_eventi(pj)
            comandi = leggi_comandi(pj.with_suffix('.sky'))
        except OSError:
            continue
        quando = datetime.fromtimestamp(pj.stat().st_mtime)
        for i, g in enumerate(dividi_per_compito(eventi)):
            colore, decisivo = esito(g['eventi'])
            c = comandi[i] if i < len(comandi) else dict(richiesta='', comandi=[])
            salvata = [e['nome'] for e in g['eventi'] if e.get('tipo') == 'memoria' and e.get('azione') == 'salvata']
            lavori.append(dict(chiave='%s#%d' % (pj.name, i), file=pj.name, nome=g['nome'], quando=quando,
                               colore=colore, esito=decisivo, eventi=g['eventi'], richiesta=c['richiesta'],
                               comandi=c['comandi'], salvata=salvata))
    lavori.sort(key=lambda l: (l['quando'], l['chiave']), reverse=True)
    return lavori


def carica_memoria(p):
    try:
        d = json.loads(leggi_testo(p))
        return [s for s in d.get('soluzioni', []) if isinstance(s, dict)]
    except (OSError, ValueError, AttributeError):
        return None


def impronta(cartella, memoria):
    """Nomi, dimensioni e date dei file: se cambia, si ricarica."""
    voci = []
    if cartella.is_dir():
        for p in cartella.iterdir():
            if p.suffix in ('.jsonl', '.sky'):
                try:
                    st = p.stat()
                    voci.append((p.name, st.st_size, st.st_mtime_ns))
                except OSError:
                    pass
    try:
        st = memoria.stat()
        voci.append(('<memoria>', st.st_size, st.st_mtime_ns))
    except OSError:
        pass
    return tuple(sorted(voci))


# ------------------------------------------------------------------ testo leggibile
def num(v):
    if isinstance(v, float):
        return ('%.10g' % v)
    return str(v)


def riga_evento(e):
    t = e.get('tipo')
    if t == 'ok':
        return 'OK ' + str(e.get('messaggio', ''))
    if t == 'errore':
        return 'ERRORE ' + str(e.get('messaggio', ''))
    if t == 'controllo':
        return 'CONTROLLO %s | esempi generati %s | punti di verifica %s' % (e.get('messaggio'), e.get('esempi'), e.get('verifica'))
    if t == 'tentativo':
        s = 'TENTATIVO %s | esempi %s | %s | origine %s' % (e.get('numero'), e.get('esempi'), e.get('formula'), e.get('origine'))
        if e.get('errori') is not None:
            s += ' | errori in verifica %s' % e['errori']
        return s
    if t == 'autorisposta':
        return 'VERIFICA AUTOMATICA %s | per %s il controllo dà %s' % (e.get('numero'), e.get('ingresso'), num(e.get('valore')))
    if t == 'domanda':
        ip = e.get('ipotesi') or []
        alt = '; '.join('%s -> %s' % (i.get('formula'), num(i.get('valore'))) for i in ip)
        return 'DOMANDA %s | risultato per %s ? (%s)' % (e.get('numero'), e.get('ingresso'), alt)
    if t == 'controprova':
        return 'CONTROPROVA fallita su %s punti di %s: riparto' % (e.get('falliti'), e.get('punti'))
    if t == 'soluzione':
        return 'SOLUZIONE %s | stato %s | origine %s' % (e.get('formula'), e.get('stato'), e.get('origine'))
    if t == 'nessuna_soluzione':
        return 'NESSUNA SOLUZIONE | motivo %s' % e.get('motivo')
    if t == 'memoria':
        return 'MEMORIA %s %s' % (e.get('azione'), e.get('nome'))
    if t == 'elenco':
        return str(e.get('titolo', '')).upper() + ''.join('\n  ' + str(r) for r in e.get('righe', []))
    return json.dumps(e, ensure_ascii=False)


def tempo(e):
    if e.get('processi', 1) and e.get('processi', 1) > 1:
        return '%s s di tempo reale su %d processi' % (num(e.get('cpu')), e['processi'])
    return '%s s' % num(e.get('cpu'))


def dettagli(l):
    """Riga di spiegazione sotto la formula."""
    e = l['esito']
    if e is None:
        return ''
    t = e.get('tipo')
    if t == 'soluzione':
        parti = []
        cp = e.get('controprova')
        if cp:
            parti.append('controprova su %s punti %s' % (cp.get('punti'),
                         'superata' if not cp.get('falliti') else 'fallita in %s punti' % cp.get('falliti')))
        parti.append('dati: %s esempi, %s verifiche, %s prove' % (e.get('esempi'), e.get('verifica'), e.get('prova')))
        if e.get('automatiche'):
            parti.append('%s verifiche automatiche' % e['automatiche'])
        if e.get('domande'):
            parti.append('%s domande' % e['domande'])
        parti.append(tempo(e))
        return ' · '.join(parti)
    if t == 'nessuna_soluzione':
        return 'motivo: %s · %s' % (e.get('motivo'), tempo(e))
    if t == 'domanda':
        return 'Le due formule spiegano tutti i dati ma per %s danno risultati diversi: quale è giusto?' % e.get('ingresso')
    return ''


def formula_di(l):
    e = l['esito']
    if e is None:
        return '(nessun esito)'
    if e.get('tipo') == 'soluzione':
        return '%s = %s' % (l['nome'], e.get('formula'))
    if e.get('tipo') == 'domanda':
        ip = e.get('ipotesi') or []
        return '\noppure  '.join('%s  →  %s' % (i.get('formula'), num(i.get('valore'))) for i in ip) or '(domanda)'
    return 'nessuna formula trovata'


# ------------------------------------------------------------------ finestra
class Cruscotto:
    def __init__(self, radice, registro, memoria):
        self.r, self.registro, self.memoria = radice, registro, memoria
        self.lavori, self.scelto, self.firma = [], None, None
        radice.title('Skynet: cruscotto')
        radice.geometry('1200x780')
        radice.minsize(900, 560)
        win = sys.platform == 'win32'
        self.f_testo = ('Segoe UI', 10) if win else ('DejaVu Sans', 10)
        self.f_grande = ('Segoe UI', 13) if win else ('DejaVu Sans', 13)
        self.f_mono = ('Consolas', 18, 'bold') if win else ('DejaVu Sans Mono', 16, 'bold')
        self.f_mono_p = ('Consolas', 10) if win else ('DejaVu Sans Mono', 10)
        radice.configure(bg='#F5F6F8')
        st = ttk.Style(radice)
        if 'vista' not in st.theme_names():
            st.theme_use('clam')
        st.configure('Treeview', rowheight=28, font=self.f_testo)
        st.configure('Treeview.Heading', font=self.f_testo + ('bold',))

        testa = tk.Frame(radice, bg='#1F2933')
        testa.pack(fill='x')
        tk.Label(testa, text='Skynet', bg='#1F2933', fg='white', font=self.f_grande + ('bold',)).pack(side='left', padx=(20, 6), pady=10)
        tk.Label(testa, text='cruscotto · sola lettura', bg='#1F2933', fg='#9AA8B5', font=self.f_testo).pack(side='left')
        self.ora = tk.Label(testa, bg='#1F2933', fg='#C9D2DB', font=self.f_testo)
        self.ora.pack(side='right', padx=20)

        self.schede = ttk.Notebook(radice)
        self.schede.pack(fill='both', expand=True, padx=12, pady=12)
        self.costruisci_lavori()
        self.costruisci_libreria()
        self.aggiorna()

    # -------------------------------------------------------------- scheda Lavori
    def costruisci_lavori(self):
        f = tk.Frame(self.schede, bg='#F5F6F8')
        self.schede.add(f, text='  Lavori  ')
        pan = ttk.PanedWindow(f, orient='horizontal')
        pan.pack(fill='both', expand=True)

        sx = tk.Frame(pan, bg='#F5F6F8')
        tk.Label(sx, text='Ricerche fatte da Claude', bg='#F5F6F8', fg='#4A5563', font=self.f_testo + ('bold',),
                 anchor='w').pack(fill='x', pady=(8, 4), padx=4)
        self.elenco = ttk.Treeview(sx, columns=('quando', 'esito'), show='tree headings', selectmode='browse')
        self.elenco.heading('#0', text='Compito')
        self.elenco.heading('quando', text='Quando')
        self.elenco.heading('esito', text='Esito')
        self.elenco.column('#0', width=170, minwidth=120)
        self.elenco.column('quando', width=100, minwidth=90, anchor='w')
        self.elenco.column('esito', width=170, minwidth=150, anchor='w')
        for k, (bg, fg, _) in BOLLINI.items():
            self.elenco.tag_configure(k, background=bg, foreground=fg)
        barra = ttk.Scrollbar(sx, orient='vertical', command=self.elenco.yview)
        self.elenco.configure(yscrollcommand=barra.set)
        barra.pack(side='right', fill='y')
        self.elenco.pack(fill='both', expand=True)
        self.elenco.bind('<<TreeviewSelect>>', self.scelta)
        self.vuoto = tk.Label(sx, bg='#F5F6F8', fg='#5B6673', font=self.f_testo, justify='left', wraplength=400)
        pan.add(sx, weight=1)

        dx = tk.Frame(pan, bg='#F5F6F8')
        pan.add(dx, weight=2)
        def scheda(titolo, espandi=False):
            c = tk.Frame(dx, bg='white', highlightbackground='#DDE2E8', highlightthickness=1)
            c.pack(fill='both' if espandi else 'x', expand=espandi, padx=(12, 4), pady=(8, 4))
            tk.Label(c, text=titolo, bg='white', fg='#4A5563', font=self.f_testo + ('bold',), anchor='w').pack(fill='x', padx=14, pady=(10, 2))
            return c
        c1 = scheda('Cosa hai chiesto')
        self.richiesta = tk.Label(c1, bg='white', font=self.f_grande, anchor='w', justify='left', wraplength=640)
        self.richiesta.pack(fill='x', padx=14)
        self.regola = tk.Label(c1, bg='white', fg='#5B6673', font=self.f_testo, anchor='w', justify='left', wraplength=640)
        self.regola.pack(fill='x', padx=14, pady=(2, 10))

        c2 = scheda('Risultato')
        self.bollino = tk.Label(c2, font=self.f_testo + ('bold',), padx=10, pady=3)
        self.bollino.pack(anchor='w', padx=14, pady=(2, 6))
        self.formula = tk.Label(c2, bg='white', font=self.f_mono, anchor='w', justify='left', wraplength=640)
        self.formula.pack(fill='x', padx=14)
        self.info = tk.Label(c2, bg='white', fg='#4A5563', font=self.f_testo, anchor='w', justify='left', wraplength=640)
        self.info.pack(fill='x', padx=14, pady=(4, 0))
        self.spiega = tk.Label(c2, bg='white', fg='#4A5563', font=self.f_testo, anchor='w', justify='left', wraplength=640)
        self.spiega.pack(fill='x', padx=14, pady=(2, 6))
        bot = tk.Frame(c2, bg='white')
        bot.pack(fill='x', padx=14, pady=(0, 12))
        self.b_py = ttk.Button(bot, text='Copia Python', command=lambda: self.copia('Python'))
        self.b_c = ttk.Button(bot, text='Copia C', command=lambda: self.copia('C'))
        self.b_tutto = ttk.Button(bot, text='Copia tutto per Claude', command=self.copia_tutto)
        for b in (self.b_py, self.b_c, self.b_tutto):
            b.pack(side='left', padx=(0, 8))
        self.copiato = tk.Label(bot, bg='white', fg='#1B5E20', font=self.f_testo)
        self.copiato.pack(side='left')

        c3 = scheda('Registro completo (comandi e risposte di Skynet)', espandi=True)
        self.log = scrolledtext.ScrolledText(c3, height=10, wrap='word', font=self.f_mono_p, state='disabled',
                                             relief='flat', bg='#FAFBFC')
        self.log.pack(fill='both', expand=True, padx=14, pady=(2, 12))
        self.log.tag_configure('cmd', foreground='#6B6B6B')
        self.mostra(None)

    # -------------------------------------------------------------- scheda Libreria
    def costruisci_libreria(self):
        f = tk.Frame(self.schede, bg='#F5F6F8')
        self.schede.add(f, text='  Libreria formule  ')
        self.lib_titolo = tk.Label(f, bg='#F5F6F8', fg='#5B6673', font=self.f_testo, anchor='w')
        self.lib_titolo.pack(fill='x', padx=8, pady=8)
        self.lib = ttk.Treeview(f, columns=('ingressi', 'formula', 'data'), show='tree headings')
        self.lib.heading('#0', text='Nome')
        self.lib.heading('ingressi', text='Ingressi')
        self.lib.heading('formula', text='Formula')
        self.lib.heading('data', text='Salvata il')
        self.lib.column('#0', width=180)
        self.lib.column('ingressi', width=140)
        self.lib.column('formula', width=560)
        self.lib.column('data', width=150)
        self.lib.pack(fill='both', expand=True, padx=8, pady=(0, 8))

    # -------------------------------------------------------------- aggiornamento
    def aggiorna(self):
        try:
            firma = impronta(self.registro, self.memoria)
            if firma != self.firma:
                self.firma = firma
                self.ricarica()
            self.ora.configure(text='Si aggiorna da sola · ultimo controllo %s' % datetime.now().strftime('%H:%M:%S'))
        except Exception as e:          # il cruscotto non deve mai chiudersi per un file strano
            self.ora.configure(text='Errore di lettura: %s' % e)
        self.r.after(AGGIORNA_MS, self.aggiorna)

    def ricarica(self):
        self.lavori = carica_registro(self.registro)
        per_chiave = {l['chiave']: l for l in self.lavori}
        self.elenco.delete(*self.elenco.get_children())
        for l in self.lavori:
            self.elenco.insert('', 'end', iid=l['chiave'], text=l['nome'], tags=(l['colore'],),
                               values=(quando(l['quando']), BOLLINI[l['colore']][2].capitalize()))
        if not self.lavori:
            self.vuoto.configure(text='Nessuna ricerca nella cartella:\n%s\n\nQui compaiono i file .jsonl che Claude '
                                      'salva con  py skynet.py --json LAVORO.sky' % self.registro)
            self.vuoto.pack(fill='x', padx=4, pady=8)
        else:
            self.vuoto.pack_forget()
        if self.scelto in per_chiave:
            self.elenco.selection_set(self.scelto)
            self.mostra(per_chiave[self.scelto])
        elif self.lavori:
            self.elenco.selection_set(self.lavori[0]['chiave'])
        else:
            self.mostra(None)

        sol = carica_memoria(self.memoria)
        self.lib.delete(*self.lib.get_children())
        if sol is None:
            self.lib_titolo.configure(text='Memoria non leggibile: %s' % self.memoria)
        else:
            self.lib_titolo.configure(text='%d formule in %s (sola lettura: le salva e le toglie Claude con conferma / dimentica)'
                                      % (len(sol), self.memoria))
            for i, s in enumerate(sol):
                nomi = [str(n) for n in (s.get('ingressi') or [])]
                self.lib.insert('', 'end', iid=str(i), text=str(s.get('nome', '')),
                                values=(', '.join(nomi), con_nomi(str(s.get('formula', '')), nomi),
                                        str(s.get('data', '')).replace('T', ' ')[:16]))

    def scelta(self, evento=None):
        sel = self.elenco.selection()
        if not sel:
            return
        self.scelto = sel[0]
        for l in self.lavori:
            if l['chiave'] == self.scelto:
                self.mostra(l)
                return

    def mostra(self, l):
        self.attuale = l
        self.copiato.configure(text='')
        if l is None:
            self.richiesta.configure(text='Nessuna ricerca scelta.')
            self.regola.configure(text='')
            self.bollino.configure(text='', bg='white')
            for w in (self.formula, self.info, self.spiega):
                w.configure(text='')
            self.scrivi_log([])
            for b in (self.b_py, self.b_c, self.b_tutto):
                b.state(['disabled'])
            return
        self.richiesta.configure(text='«%s»' % l['richiesta'] if l['richiesta'] else '(nessuna richiesta scritta nel file .sky)')
        controlli = [c[len('controllo '):] for c in l['comandi'] if c.lower().startswith('controllo ')]
        esempi = sum(1 for c in l['comandi'] if c.lower().split()[0] in ('esempio', 'verifica', 'prova'))
        parti = []
        if controlli:
            parti.append('Regola data a Skynet: ' + '; '.join(controlli))
        if esempi:
            parti.append('%d esempi scritti' % esempi)
        parti.append('file: %s' % l['file'])
        self.regola.configure(text=' · '.join(parti))
        bg, fg, etichetta = BOLLINI[l['colore']]
        self.bollino.configure(text=etichetta, bg=bg, fg=fg)
        self.formula.configure(text=formula_di(l), fg='#1C232B' if l['colore'] == 'verde' else '#4A5563')
        info = dettagli(l)
        e = l['esito'] or {}
        if e.get('tipo') == 'soluzione':
            if e.get('espansa'):
                info += '\nformula espansa: %s' % e['espansa']
            if str(e.get('origine', '')).startswith(('ricerca con pezzi', 'memoria')):
                info += '\norigine: %s' % e['origine']
            info += '\nsalvata in libreria: %s' % (', '.join(l['salvata']) if l['salvata'] else 'no')
        self.info.configure(text=info)
        self.spiega.configure(text=SPIEGAZIONE[l['colore']])
        ha_codice = e.get('tipo') == 'soluzione'
        for b in (self.b_py, self.b_c):
            b.state(['!disabled'] if ha_codice else ['disabled'])
        self.b_tutto.state(['!disabled'])
        self.scrivi_log(l)

    def scrivi_log(self, l):
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        if l:
            if l['comandi']:
                self.log.insert('end', ''.join('> %s\n' % c for c in l['comandi']), 'cmd')
                self.log.insert('end', '\n')
            for e in l['eventi']:
                self.log.insert('end', riga_evento(e) + '\n')
        self.log.configure(state='disabled')

    def copia(self, chiave):
        e = (self.attuale or {}).get('esito') or {}
        testo = e.get(chiave)
        if testo:
            self.r.clipboard_clear()
            self.r.clipboard_append(testo)
            self.copiato.configure(text='Codice %s copiato' % chiave)

    def copia_tutto(self):
        l = self.attuale
        if not l:
            return
        righe = ['Richiesta: %s' % (l['richiesta'] or '(non scritta)'), 'File: %s' % l['file'], '', 'Comandi:']
        righe += l['comandi'] or ['(file .sky non trovato)']
        righe += ['', 'Risposte di Skynet (JSON):'] + [json.dumps(e, ensure_ascii=False) for e in l['eventi']]
        self.r.clipboard_clear()
        self.r.clipboard_append('\n'.join(righe))
        self.copiato.configure(text='Copiato: incollalo a Claude')


def con_nomi(formula, nomi):
    """La memoria scrive gli ingressi come x0, x1, x2: li si mostra con i loro nomi."""
    return re.sub(r'\bx(\d)\b', lambda m: nomi[int(m.group(1))] if int(m.group(1)) < len(nomi) else m.group(0), formula)


def quando(t):
    oggi = datetime.now().date()
    if t.date() == oggi:
        return 'oggi %s' % t.strftime('%H:%M')
    return t.strftime('%d/%m %H:%M')


def principale(argv=None):
    ap = argparse.ArgumentParser(description='Skynet: cruscotto in sola lettura')
    ap.add_argument('--registro', type=Path, default=QUI / 'registro')
    ap.add_argument('--memoria', type=Path, default=QUI / 'memoria_skynet.json')
    a = ap.parse_args(argv)
    if sys.platform == 'win32':
        try:                                   # testo nitido sugli schermi ad alta risoluzione
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    radice = tk.Tk()
    Cruscotto(radice, a.registro, a.memoria)
    radice.mainloop()


if __name__ == '__main__':
    principale()
