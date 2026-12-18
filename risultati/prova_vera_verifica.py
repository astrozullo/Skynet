"""Verifica a parte della prova vera: esegue il codice Python consegnato da Skynet e lo confronta
con la formula vera su 2000 punti del campo fisico e 2000 dell'intervallo di Skynet."""
import json, math, sys, random

VERE = {
 'avanzamento_tavola': (lambda fz, z, n: fz*z*n, [(0.02, .3), (2, 8), (500, 10000)], (1, 10), 1e-9),
 'interasse_ingranaggi': (lambda m, a, b: m*(a+b)/2, [(1, 6), (12, 100), (12, 100)], (1, 50), 1e-9),
 'rugosita_teorica': (lambda f, r: 1000*f*f/(8*r), [(.05, .5), (.2, 1.6)], (.1, 2), 1e-9),
 'freccia_mensola': (lambda F, L, E, I: F*L**3/(3*E*I), [(100, 5000), (100, 1000), (7e4, 2.1e5), (1e4, 1e6)], (1, 10), 1e-9),
 'arco_neutro_piega': (lambda r, s, k: math.pi/2*(r+k*s), [(.5, 20), (.5, 10), (.3, .5)], (.1, 10), 1e-9),
 'spessore_truciolo': (lambda fz, ae, Dc: fz*math.sqrt(ae/Dc), [(.03, .3), (.5, 5), (10, 50)], (.1, 50), 1e-9),
 'diametro_effettivo_sfera': (lambda ap, Dc: 2*math.sqrt(ap*(Dc-ap)), [(.1, 3), (6, 25)], (.1, 25), 1e-9),
 'peso_barra_esagonale': (lambda s, L, rho: math.sqrt(3)/2*s*s*L*rho, [(.01, .1), (.1, 3), (2700, 8900)], (1, 10), 1e-9),
 'modulo_resistenza_tubo': (lambda D, d: math.pi*(D**4-d**4)/(32*D), [(20, 200), (5, 15)], (1, 100), 1e-9),
 'angolo_impegno': (lambda ae, Dc: math.acos(1-2*ae/Dc), [(.5, 10), (20, 50)], (.5, 50), 1e-6),
 'angolo_elica_filetto': (lambda P, d2: math.atan(P/(math.pi*d2)), [(.5, 6), (3, 60)], (.5, 60), 1e-6),
 'durata_taylor': (lambda C, vc, n: (C/vc)**(1/n), [(200, 600), (50, 150), (.1, .4)], (.1, 10), 1e-6),
}

def leggi(p):
    raw = open(p, 'rb').read()
    t = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8-sig')
    return [json.loads(l) for l in t.splitlines() if l.strip()]

def prova(f, vera, campi, tol, rng):
    err = nan_ok = 0; peggiore = 0.
    for _ in range(2000):
        x = [rng.uniform(a, b) for a, b in campi]
        try:
            y0 = vera(*x)
        except (ValueError, ZeroDivisionError, OverflowError):
            nan_ok += 1; continue
        if not math.isfinite(y0) or y0 > 1e6:
            nan_ok += 1; continue
        try:
            y = f(*x)
        except Exception:
            y = float('nan')
        e = abs(y - y0) / max(1., abs(y0)) if math.isfinite(y) else float('inf')
        peggiore = max(peggiore, e)
        if e > tol: err += 1
    return err, nan_ok, peggiore

eventi = leggi(sys.argv[1])
comp = None
for ev in eventi:
    m = ev.get('messaggio', '')
    if ev.get('tipo') == 'ok' and m.startswith('compito '):
        comp = m.split()[1]
    if ev.get('tipo') in ('soluzione', 'nessuna_soluzione'):
        nome = comp
        for k in VERE:
            if k in json.dumps(ev): nome = k
        print('==', nome, ev['tipo'], ev.get('stato'), 'cpu', ev.get('cpu'))
        print('   formula:', ev.get('formula'), '| origine:', (ev.get('origine') or '')[:200])
        if ev['tipo'] == 'soluzione' and nome in VERE:
            ns = {}
            exec(ev['Python'], ns)
            f = [v for k, v in ns.items() if k == nome][0]
            vera, campi, (lo, hi), tol = VERE[nome]
            rng = random.Random(2026)
            print('   campo fisico: errori %d, senza valore %d, peggiore %.2e' % prova(f, vera, campi, tol, rng))
            print('   intervallo Skynet: errori %d, senza valore %d, peggiore %.2e' % prova(f, vera, [(lo, hi)] * len(campi), tol, rng))
        elif ev['tipo'] != 'soluzione':
            print('   motivo:', json.dumps(ev, ensure_ascii=False)[:400])
