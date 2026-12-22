"""All lettering on the signs: one signed-distance-field atlas in DejaVu Sans Bold (fonts/LICENSE_DEJAVU: free to embed)."""
import pathlib, numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt as edt
TTF = str(pathlib.Path(__file__).parent/'fonts/DejaVuSans-Bold.ttf')
SIZE, EM, SQUEEZE, OVER = 2048, .66, .86, 4        # font size as a share of the row height; letters slightly condensed
ref = ImageFont.truetype(TTF, 100)
def aspect(text): return ref.getlength(text)/100*EM*SQUEEZE+.24      # quad width / quad height, margins included
CAP = .729*EM                                        # capital height / quad height

def shelves(widths, h):
    x = y = 0; out = []
    for w in widths:
        if x+w > SIZE: x, y = 0, y+h
        out.append((x, y)); x += w
    return out, y+h

def build(texts, path, levels=9):
    order = sorted(set(texts), key=lambda t: (-aspect(t), t))
    for h in range(26, 14, -1):
        widths = [int(np.ceil(aspect(t)*h)) for t in order]; pos, tall = shelves(widths, h)
        if tall <= SIZE: break
    tall = (tall+3)//4*4; A = np.zeros((tall, SIZE), 'u1'); font = ImageFont.truetype(TTF, round(EM*h*OVER)); spread = h*.12; rect = {}
    for t, w, (x, y) in zip(order, widths, pos):
        big = Image.new('L', (int(w*OVER/SQUEEZE)+8, h*OVER))
        ImageDraw.Draw(big).text((.12*h*OVER/SQUEEZE, (h/2+CAP*h/2)*OVER), t, font=font, fill=255, anchor='ls')
        m = np.asarray(big.resize((w*OVER, h*OVER), Image.BILINEAR, box=(0, 0, w*OVER/SQUEEZE, h*OVER))) > 127
        d = (edt(m)-edt(~m))/OVER
        d = d.reshape(h, OVER, w, OVER).mean((1, 3))
        v = np.clip(.5+d/(2*spread), 0, 1)
        A[y:y+h, x:x+w] = np.round(np.round(v*levels)/levels*255)
        rect[t] = (x, y, w, h)
    Image.fromarray(A).save(path, optimize=True)
    return rect, (SIZE, tall), h
