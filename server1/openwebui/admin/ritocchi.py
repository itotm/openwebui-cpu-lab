#!/usr/bin/env python3
"""Writes the two Open WebUI image tools from the full Images source (immagini_sd_cpp-<version>.py, all methods
public), so the code stays one:
- immagini_sdcpp.py  (🎨 Images, id immagini_sd_cpp): upscale_image, remove_background, fix_faces and image_to_svg become
  private;
- ritocchi_sdcpp.py  (🪄 Retouch, id ritocchi_sd_cpp): generate_image and edit_image become private.
Open WebUI shows the model only the methods of the Tools class that do not start with "_" (utils/tools.py,
get_functions_from_tool), so each request carries only the descriptions of the tool it needs. Then: python3 strumenti.py
Usage on the host, in ~/owui:  python3 ritocchi.py immagini_sd_cpp-<version>.py"""
import re
import sys

QUI = "/home/user/owui"
src = open(sys.argv[1], encoding="utf-8").read()


def nascondi(testo, metodi):
    for m in metodi:
        vecchio = f"    async def {m}("
        assert testo.count(vecchio) == 1, f"manca {vecchio}"
        assert f"self.{m}(" not in testo, f"{m} è chiamato dall'interno"
        testo = testo.replace(vecchio, f"    async def _{m}(")
    return testo


immagini = nascondi(src, ("upscale_image", "remove_background", "fix_faces", "image_to_svg"))
ritocchi = nascondi(src, ("generate_image", "edit_image"))
ritocchi = re.sub(r"^title: .*$", "title: 🪄 Retouch (sd.cpp)", ritocchi, count=1, flags=re.M)
ritocchi = re.sub(r"^description: .*$", "description: Upscales images, removes their background, repairs faces in photos and converts icons, charts and diagrams to SVG (stable-diffusion.cpp "
                  "sd-server, BiRefNet and Unlimited-SVG via llama-swap), with progress and timings in the chat. Generated from the Images "
                  "tool by ~/owui/ritocchi.py.", ritocchi, count=1, flags=re.M)
for nome, testo in (("immagini_sdcpp.py", immagini), ("ritocchi_sdcpp.py", ritocchi)):
    compile(testo, nome, "exec")
    open(f"{QUI}/{nome}", "w", encoding="utf-8").write(testo)
    print(nome, re.search(r"^title: (.*)$", testo, re.M).group(1),
          "· pubblici:", re.findall(r"^    async def ([a-z]\w*)\(", testo, re.M))
