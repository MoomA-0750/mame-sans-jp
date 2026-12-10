"""手直しした 6 字を、組んだフォントで描く（docs/f0b/hand6_font.png）。行は上から 700・750・800。
使い方: python build/f0b_hand_png.py <Variable の ttf> <出力.png>"""
import subprocess
import sys
import tempfile

from PIL import Image

rows = []
for w in (700, 750, 800):
    with tempfile.NamedTemporaryFile(suffix=".png") as t:
        subprocess.run(["hb-view", sys.argv[1], "爾漏恠癧蹶軀", "--font-size=300", f"--variations=wght={w}",
                        "--output-format=png", f"--output-file={t.name}", "--margin=8"], check=True)
        rows.append(Image.open(t.name).convert("L").copy())
sheet = Image.new("L", (max(r.width for r in rows), sum(r.height for r in rows)), 255)
y = 0
for r in rows:
    sheet.paste(r, (0, y))
    y += r.height
sheet.save(sys.argv[2], optimize=True)
