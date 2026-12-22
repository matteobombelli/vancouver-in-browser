"""All lettering of one tile in one signed-distance-field atlas. Row 0 holds the ten digits of the house numbers.
Fonts: this Mac's own system fonts (only their drawn pixels are shipped); DejaVu Sans Bold (fonts/) where one is missing."""
import pathlib, functools, numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt as edt
HERE = pathlib.Path(__file__).parent/'fonts/DejaVuSans-Bold.ttf'
SYS, SUP = '/System/Library/Fonts/', '/System/Library/Fonts/Supplemental/'
# name -> (file, face in the file)
FONTS = dict(sans=(SYS+'HelveticaNeue.ttc', 1), serif=(SUP+'Georgia Bold.ttf', 0), narrow=(SUP+'DIN Condensed Bold.ttf', 0), futura=(SUP+'Futura.ttc', 0),
             script=(SUP+'SignPainter.ttc', 1), didot=(SUP+'Didot.ttc', 2), slab=(SUP+'Rockwell.ttc', 2), round=(SUP+'Arial Rounded Bold.ttf', 0),
             gill=(SUP+'GillSans.ttc', 1), type=(SUP+'AmericanTypewriter.ttc', 2), chalk=(SUP+'Chalkboard.ttc', 1), times=(SUP+'Times New Roman Bold.ttf', 0))
WIDE, OVER, CAP, DIGIT = 2048, 3, .5, .44        # atlas width; supersampling; capital height / quad height; width of one digit / quad height

@functools.lru_cache(None)
def font(name, row):
    """-> (font whose capitals are CAP*row*OVER tall, baseline as a share of the row)"""
    path, face = FONTS[name] if pathlib.Path(FONTS[name][0]).exists() else (str(HERE), 0)
    probe = ImageFont.truetype(path, 200, index=face); cap = -probe.getbbox('H', anchor='ls')[1]/200
    f = ImageFont.truetype(path, round(CAP*row*OVER/cap), index=face)
    return f, .5+CAP/2

def aspect(text, name):
    """Quad width / quad height, margins included."""
    f, _ = font(name, 28); return f.getlength(text)/(28*OVER)+.3

def draw(text, name, w, row):
    f, base = font(name, row); im = Image.new('L', (w*OVER, row*OVER)); d = ImageDraw.Draw(im)
    length = f.getlength(text); d.text(((w*OVER-length)/2, base*row*OVER), text, font=f, fill=255, anchor='ls'); return np.asarray(im) > 127

def sdf(m, w, row, spread):
    d = (edt(m)-edt(~m))/OVER
    return np.clip(.5+d.reshape(row, OVER, w, OVER).mean((1, 3))/(2*spread), 0, 1)

def build(keys, path):
    """keys: (text, font) pairs. -> {key: (x, row, width in px)}, row height, atlas size; writes a grey PNG."""
    order = sorted(set(keys), key=lambda k: (-aspect(*k), k))
    for row in (28 if len(order) < 1000 else 26, 24, 22, 20):
        widths = [min(int(np.ceil(aspect(*k)*row)), WIDE) for k in order]; rect = {}; x, line = 0, 1
        for k, w in zip(order, widths):
            if x+w > WIDE: x, line = 0, line+1
            rect[k] = (x, line, w); x += w
        if (line+1)*row <= 4096 and line < 255: break
    tall = ((line+1)*row+3)//4*4; A = np.zeros((tall, WIDE), 'f4'); spread = row*.1
    cell = int(round(DIGIT*row))
    for i in range(10): A[:row, i*cell:(i+1)*cell] = sdf(draw(str(i), 'sans', cell, row), cell, row, spread)
    for k, (x, l, w) in rect.items(): A[l*row:(l+1)*row, x:x+w] = sdf(draw(*k, w, row), w, row, spread)
    Image.fromarray(np.round(np.round(A*9)/9*255).astype('u1')).save(path, optimize=True)
    return rect, row, (WIDE, tall)
