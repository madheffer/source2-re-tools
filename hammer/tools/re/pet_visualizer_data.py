"""pet_visualizer_data.py: what the Particle Editor's debug visualizer draws with (pet.dll 20261124; docs/re/PARTICLES.md
"Visualize and Profile"). Windows only (GDI). Usage: pet_visualizer_data.py <pet.dll>

web/src/data/pet_heat_maps.json: the colour maps of 0x18001d6d0, float32 r g b triples: Viridis 0x18083cd40, Magma 0x18083c140
(256 each; Greyscale 0x18083d950 is black and white).
web/src/data/viewport-font/pet-label.json: the font of the "CP#" labels, made at 0x180057552 (FontManager_001 vf 0xb8: Arial,
tall 20, weight 700, flags 0x80 = drop shadow), in viewport_font.py's form. materialsystem2 20261124: with a drop shadow the
height (0x180054c00) and each b (0x180055b00) are 1 more, c 1 less, and the last row and column stay clear for it."""
import base64, json, os, struct, sys

import pefile

import viewport_font as vf

DATA = os.path.join(os.path.dirname(__file__), "..", "..", "web", "src", "data")


def write(name, d):
    with open(os.path.join(DATA, name), "w", newline="\n") as f:
        f.write(json.dumps(d, separators=(",", ":")) + "\n")


def maps(dll):
    p = pefile.PE(dll, fast_load=True)
    img, base = p.get_memory_mapped_image(), p.OPTIONAL_HEADER.ImageBase
    read = lambda a: [float(f"{v:.6g}") for v in struct.unpack_from("<768f", img, a - base)]
    write("pet_heat_maps.json", {"viridis": read(0x18083CD40), "magma": read(0x18083C140)})


def widen(g):
    a, b, c, bits = g
    src, s0, s1 = base64.b64decode(bits), (b + 7) // 8, (b + 8) // 8
    rows = [src[i:i + s0].ljust(s1, b"\0") for i in range(0, len(src), s0)] if s0 else []
    return [a, b + 1, c - 1, base64.b64encode(b"".join(rows) + bytes(s1)).decode()]


def label():
    vf.OUTLINE, vf.weight_for = 0, lambda size: 700
    d = vf.font(20, b"Arial")
    if d["face"] != "Arial":
        sys.exit(f"GDI chose {d['face']}, not Arial")
    d["glyphs"] = {c: widen(g) for c, g in d["glyphs"].items()}
    write("viewport-font/pet-label.json", {**d, "height": d["height"] + 1, "shadow": 1})


if __name__ == "__main__":
    maps(sys.argv[1])
    label()
