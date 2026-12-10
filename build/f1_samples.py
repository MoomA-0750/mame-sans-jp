"""F1 受け入れ条件 (b): 中間の太さの見本の絵を作る。

使い方: python build/f1_samples.py <Variable の ttf> <出力フォルダ>
出力: <出力>/<見本の名前>.png（1 行 1 つの太さ、100〜800 を 50 刻み）
hb-view（HarfBuzz）で描く。縦書きの見本（vertical.png）は --direction ttb
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

WGHT = list(range(100, 801, 50))
SAMPLES = {
    "kana": "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんぁぃぅぇぉっゃゅょゎ"
            "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンァィゥェォッャュョヮヴー",
    "joyo": "亜哀挨愛曖悪握圧扱宛嵐安案暗以衣位囲医依委威為畏胃尉異移萎偉椅彙意違維慰遺緯域育一壱逸茨芋引印因咽姻員院淫陰飲隠韻"
            "鬱響鑑議護競露驚襲適漏嘱葛麓顎嚇蹴艦鬼魔爵譲醸騰欄鶏籍鐘",
    "latin": "ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz 0123456789 ÀÉÎÕÜçøßæœ ĄĘ ЖЩЯ ΣΩλ",
    "symbol": "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~ ¢£¥©®°±×÷€№™←↑→↓○●◎◇◆□■△▲▽▼※〒々〆〇【】「」『』（）・、。㈱㍿①②③",
    "vertical": "縦書きの「見本」、ー〜（括弧）。ぁぃゅょっ漢字ABC123",
}


def render(font, text, wght, vertical=False):
    with tempfile.NamedTemporaryFile(suffix=".png") as t:
        cmd = ["hb-view", font, text, "--font-size=48", f"--variations=wght={wght}",
               "--output-format=png", f"--output-file={t.name}", "--margin=8"]
        if vertical:
            cmd.append("--direction=ttb")
        subprocess.run(cmd, check=True)
        return Image.open(t.name).convert("L").copy()


def main():
    font, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name, text in SAMPLES.items():
        vertical = name == "vertical"
        chunks = [text] if vertical else [text[i:i + 30] for i in range(0, len(text), 30)]
        for ci, chunk in enumerate(chunks):
            rows = [(w, render(font, chunk, w, vertical)) for w in WGHT]
            if vertical:
                W = sum(im.width for _, im in rows) + 10 * len(rows)
                H = max(im.height for _, im in rows) + 24
                sheet = Image.new("L", (W, H), 255)
                d = ImageDraw.Draw(sheet)
                x = 0
                for w, im in rows:
                    d.text((x + 4, 2), str(w), fill=0)
                    sheet.paste(im, (x, 24))
                    x += im.width + 10
            else:
                W = max(im.width for _, im in rows) + 50
                H = sum(im.height for _, im in rows)
                sheet = Image.new("L", (W, H), 255)
                d = ImageDraw.Draw(sheet)
                y = 0
                for w, im in rows:
                    d.text((4, y + im.height // 2 - 5), str(w), fill=0)
                    sheet.paste(im, (50, y))
                    y += im.height
            suffix = f"_{ci + 1}" if len(chunks) > 1 else ""
            sheet.save(out / f"{name}{suffix}.png", optimize=True)
            print(out / f"{name}{suffix}.png")


if __name__ == "__main__":
    main()
