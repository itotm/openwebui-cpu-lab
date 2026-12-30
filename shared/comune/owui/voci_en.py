"""Voci di chat, immagini, stili e altre voci in un solo modulo, per gli script che le vogliono tutte. Le fonti sono voci_chat.py e
catalogo_immagini.py: qui non si scrive niente."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "@@CARTELLA_CATALOGO@@"))
from catalogo_immagini import *  # noqa: E402,F401,F403
