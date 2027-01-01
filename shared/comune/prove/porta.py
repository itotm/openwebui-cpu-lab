#!/usr/bin/env python3
"""Aspetta che una porta TCP sia davvero libera, prima di avviarci un server di prova.
Uso: python3 ~/coda-prove/porta.py 8095 [8097 ...] && avvia-il-server     In Python: from porta import aspetta; aspetta(8095)
Dopo la chiusura di un server Linux tiene le sue connessioni in TIME_WAIT per 60 secondi: in quel minuto chi apre la porta
senza SO_REUSEADDR (Janas, ik_llama.cpp) esce con «Address already in use». Qui si prova ad aprirla nel modo più severo:
se ci riesce questo, ci riesce qualunque server. Se dopo il limite (180 s) è ancora occupata c'è un programma vivo:
dice quale ed esce con errore, senza chiuderlo."""
import socket, subprocess, sys, time
def libera(porta):
    with socket.socket() as s:
        try: s.bind(('0.0.0.0', porta)); return True
        except OSError: return False
def aspetta(porta, limite=180):
    t = time.time()
    while not libera(porta):
        if time.time() - t > limite:
            try: chi = subprocess.run(['ss', '-ltnpH', f'sport = :{porta}'], capture_output=True, text=True).stdout.strip()
            except FileNotFoundError: chi = "⟦messaggi.manca_il_programma_ss_non⟧"
            raise RuntimeError(f"⟦messaggi.porta_ancora_occupata_dopo_s|porta=porta|limite=limite|chi=chi or "⟦messaggi.nessun_programma_visibile_in_ascolto⟧"⟧")
        time.sleep(1)
    return round(time.time() - t)
if __name__ == '__main__':
    try:
        for p in map(int, sys.argv[1:]): print(f"⟦messaggi.porta_libera_attesa_s|p=p|aspetta=aspetta(p)⟧", flush=True)
    except RuntimeError as e: sys.exit(str(e))
