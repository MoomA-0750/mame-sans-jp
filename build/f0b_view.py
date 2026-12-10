"""F0b: 字ごとに 1 行、元の 4 つの太さと隣り合う太さの真ん中の 3 つ（Thin・中・Regular・中・Bold・中・ExtraBold）を並べて描く。
使い方: python build/f0b_view.py <masters.jsonl> <出力.png> <字の名前>...（崩れの目安が大きい字を見る用）"""
import sys, json
sys.path.insert(0, __import__('os').path.dirname(__file__))
import numpy as np
from PIL import Image, ImageDraw
from f0b_run import render_points
from f0b_align import WEIGHTS
src, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
want=set(names); M={}
for l in open(src):
    if not want: break
    d=json.loads(l)
    if d['glyph'] in want: M[d['glyph']]=d['masters']; want.discard(d['glyph'])
PX=200
rows=[]
for n in names:
    m=M.get(n)
    if m is None: continue
    tiles=[]
    seq=[]
    for i,w in enumerate(WEIGHTS):
        seq.append(m[w])
        if i<3:
            a,b=m[w],m[WEIGHTS[i+1]]
            seq.append([[[(p[0]+q[0])/2,(p[1]+q[1])/2,p[2],p[3]] for p,q in zip(c,d)] for c,d in zip(a,b)])
    for cl in seq:
        a=render_points(cl,PX)
        im=Image.fromarray(np.where(a,0,255).astype('uint8')[::-1] if False else np.where(a,0,255).astype('uint8'))
        tiles.append(im)
    row=Image.new('L',(PX*7,PX),255)
    for i,t in enumerate(tiles): row.paste(t,(i*PX,0))
    d=ImageDraw.Draw(row); d.text((2,2),n,fill=128)
    rows.append(row)
img=Image.new('L',(PX*7,PX*len(rows)),255)
for i,r in enumerate(rows): img.paste(r,(0,i*PX))
img.save(out)
