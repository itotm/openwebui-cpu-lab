#!/usr/bin/env python3
"""Writes the two Open WebUI song tools from the full Music source (musica_acestep-<version>.py, all methods
public), so the code stays one:
- musica_acestep.py (🎵 Music, id musica_ace_step): only genera_canzone; rifai_canzone and separa_tracce become private;
- remix_acestep.py  (🎛️ Remix, id remix_ace_step): rifai_canzone and separa_tracce; genera_canzone becomes private.
Less context with Music on (the descriptions of rifai_canzone and separa_tracce do not reach the model). Remix finds
the source song in the chat (audio_url, the Music player, an attached audio file), so Music can stay off.
Open WebUI shows the model only the methods of the Tools class that do not start with "_".
Usage on the host, in ~/owui:  python3 remix.py musica_acestep-<version>.py ; then python3 strumenti.py"""
import re
import sys

QUI = "/home/user/owui"
src = open(sys.argv[1], encoding="utf-8").read()
NOTA = ("# Two tools from the same code (remix.py): 🎵 Music with genera_canzone only,\n"
        "#   🎛️ Remix with rifai_canzone and separa_tracce (less context with Music on).\n\n")


def nascondi(testo, metodi):
    for m in metodi:
        vecchio = f"    async def {m}("
        assert testo.count(vecchio) == 1, f"manca {vecchio}"
        assert f"self.{m}(" not in testo, f"{m} è chiamato dall'interno"
        testo = testo.replace(vecchio, f"    async def _{m}(")
    return testo


src = re.sub(r"^version: .*$", "version: 0.11.1", src, count=1, flags=re.M)
src = src.replace('"""\n\n', '"""\n\n' + NOTA, 1)
musica = nascondi(src, ("rifai_canzone", "separa_tracce"))
musica = re.sub(r"^description: .*$", "description: Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 "
                "(acestep.cpp ace-server on server1) or ACE-Music V1 Flash (audio.cpp), and played in the chat (remix, cover, "
                "repaint, extend and track separation: 🎛️ Remix tool).", musica, count=1, flags=re.M)
remix = nascondi(src, ("genera_canzone",))
# in Remix genera_canzone non si vede: i rimandi «As in genera_canzone» diventano il testo di genera_canzone
for p in ("variante", "style"):
    vero = re.search(rf"^        :param {p}: (?!As in genera_canzone)(.*)$", src, re.M).group(1)
    assert remix.count(f"        :param {p}: As in genera_canzone.") == 1, p
    remix = remix.replace(f"        :param {p}: As in genera_canzone.", f"        :param {p}: {vero}")
assert "genera_canzone." not in re.sub(r"(?s)^.*?async def rifai_canzone", "", remix).split("async def separa_tracce")[0].split('"""')[1]
remix = re.sub(r"^title: .*$", "title: 🎛️ Remix (ACE-Step)", remix, count=1, flags=re.M)
remix = re.sub(r"^description: .*$", "description: Reworks a song of the chat or an attached audio file with ACE-Step: remix "
               "in a new style, cover, repaint or extend a part, and separates vocals and instruments (Demucs); played in the chat. "
               "Generated from the Music tool by ~/owui/remix.py.", remix, count=1, flags=re.M)
for nome, testo in (("musica_acestep.py", musica), ("remix_acestep.py", remix)):
    compile(testo, nome, "exec")
    open(f"{QUI}/{nome}", "w", encoding="utf-8").write(testo)
    print(nome, re.search(r"^title: (.*)$", testo, re.M).group(1),
          "· pubblici:", re.findall(r"^    async def ([a-z]\w*)\(", testo, re.M))
