"""The stash jar (H3) and the knitted K (L2) read weakly at game size: the same drawings with their fine texture calmed, each
material given a clear value of its own (bright buds, a pale cold glass, a lifted purple) and a firm outline.
  <venv python> tools/slayride/fx/symbol_contrast.py    art/slayride/symbols_static/_<ID>_orig.png -> <ID>.png, assets/flat/<ID>.webp"""
from PIL import Image
import numpy as np, cv2, os
R=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..','..')).replace('\\','/')+'/'; S=R+'art/slayride/symbols_static/'
def outline(im, px, col=(12,12,18)):
    a=np.asarray(im).copy(); al=a[...,3]; ker=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*px+1,)*2); g=cv2.GaussianBlur(cv2.dilate(al,ker),(0,0),1.2).astype(np.float32)/255
    f=al.astype(np.float32)/255; out=np.zeros_like(a,np.float32); A=f+g*(1-f)
    for c in range(3): out[...,c]=(a[...,c]*f+col[c]*g*(1-f))/np.maximum(A,1e-3)
    out[...,3]=A*255; return Image.fromarray(out.clip(0,255).astype(np.uint8),'RGBA')
def smooth(rgb,n=3,d=11,sc=60,ss=9):
    for _ in range(n): rgb=cv2.bilateralFilter(rgb,d,sc,ss)
    return rgb
def tone(rgb,al,gain,sat,gamma):
    h=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV).astype(np.float32); v=h[...,2]/255; h[...,2]=np.clip(v**gamma*gain,0,1)*255; h[...,1]=np.clip(h[...,1]*sat,0,255); return cv2.cvtColor(h.astype(np.uint8),cv2.COLOR_HSV2RGB)
jar=Image.open(S+'_H3_orig.png'); a=np.asarray(jar).copy(); rgb=a[...,:3].copy()
# the jar: its glass, buds, lid and bow each a clear value: buds bright green with their darks kept, the glass a pale cold rim, the darks between them deeper
s=smooth(rgb,3,13,70,11); h=cv2.cvtColor(s,cv2.COLOR_RGB2HSV); H,Sa,V=[h[...,i].astype(int) for i in range(3)]
green=(H>28)&(H<75)&(Sa>50); f=s.astype(np.float32)
v=V/255.; f[green]=np.stack([np.interp(v[green],[0,.35,.7,1],[8,38,112,190]),np.interp(v[green],[0,.35,.7,1],[20,104,200,250]),np.interp(v[green],[0,.35,.7,1],[8,22,48,96])],-1)
glass=(H>=75)&(H<125)&(V>90); f[glass]=np.stack([np.interp(v[glass],[.3,.7,1],[60,150,240]),np.interp(v[glass],[.3,.7,1],[120,212,252]),np.interp(v[glass],[.3,.7,1],[170,244,255])],-1)
warm=((H<28)|(H>165))&(Sa>70); q=tone(s,None,1.18,1.2,.85); f[warm]=q[warm]
jar2=outline(Image.fromarray(np.dstack([f.clip(0,255).astype(np.uint8),a[...,3]]),'RGBA'),9)
# the K: the knit's fine pattern calmed, its purple lifted and cleaned, reds and whites kept strong, a firm outline
k=Image.open(S+'_L2_orig.png'); b=np.asarray(k).copy(); r2=b[...,:3].copy(); s=smooth(r2,5,15,85,13); s=tone(s,None,1.16,1.22,.72); h=cv2.cvtColor(s,cv2.COLOR_RGB2HSV); H=h[...,0].astype(int); pur=(H>118)&(H<165); f=s.astype(np.float32); vv=h[...,2]/255.
f[pur]=np.stack([np.interp(vv[pur],[0,.45,1],[40,122,206]),np.interp(vv[pur],[0,.45,1],[14,52,140]),np.interp(vv[pur],[0,.45,1],[70,186,255])],-1)*.85+f[pur]*.15
K2=outline(Image.fromarray(np.dstack([f.clip(0,255).astype(np.uint8),b[...,3]]),'RGBA'),9)
for n, im in (('H3', jar2), ('L2', K2)):
    im.save(S + n + '.png'); f = Image.open(R + f'frontend/assets/flat/{n}.webp').convert('RGBA'); box = f.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox(); c = im.crop(im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox())
    k = min((box[2] - box[0]) / c.width, (box[3] - box[1]) / c.height); c = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS); o = Image.new('RGBA', f.size); o.alpha_composite(c, ((f.width - c.width) // 2, (f.height - c.height) // 2)); o.save(R + f'frontend/assets/flat/{n}.webp', 'WEBP', quality=90)
