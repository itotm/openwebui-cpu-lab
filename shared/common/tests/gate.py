#!/usr/bin/env python3
"""Aspetta che una porta TCP sia davvero libera, prima di avviarci un server di prova.
Uso: python3 ~/test-queue/gate.py 8095 [8097 ...] && avvia-il-server     In Python: from porta import aspetta; aspetta(8095)
Dopo la chiusura di un server Linux tiene le sue connessioni in TIME_WAIT per 60 secondi: in quel minuto chi apre la porta
senza SO_REUSEADDR (Janas, ik_llama.cpp) esce con «Address already in use». Qui si prova ad aprirla nel modo più severo:
se ci riesce questo, ci riesce qualunque server. Se dopo il limite (180 s) è ancora occupata c'è un programma vivo:
dice quale ed esce con errore, senza chiuderlo."""
import socket, subprocess, sys, time
def free(port):
    with socket.socket() as s:
        try: s.bind(('0.0.0.0', port)); return True
        except OSError: return False
def wait(port, limit=180):
    t = time.time()
    while not free(port):
        if time.time() - t > limit:
            try: who = subprocess.run(['ss', '-ltnpH', f'sport = :{port}'], capture_output=True, text=True).stdout.strip()
            except FileNotFoundError: who = "⟦messages.ss_program_missing_cannot_tell_which⟧"
            raise RuntimeError(f"⟦messages.port_still_use_after_s|port=port|limit=limit|who=who or "⟦messages.no_visible_program_listening⟧"⟧")
        time.sleep(1)
    return round(time.time() - t)
if __name__ == '__main__':
    try:
        for p in map(int, sys.argv[1:]): print(f"⟦messages.port_free_waited_s|p=p|wait=wait(p)⟧", flush=True)
    except RuntimeError as e: sys.exit(str(e))
