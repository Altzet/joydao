"""Режет кадр растений на картинки и собирает по листу на вид: sad-<вид>.webp (растения), sad-<вид>-fon.webp (фон) и sad.json (координаты для GSP в nunu.html)."""
import json,math
from PIL import Image
import numpy as np
from sad_nebo import comp
OUT='/tmp/m/sad/out/';U=2700/24   # точек на единицу сцены
NAMES=['f0','f1','f2','f3','b0','b1','w0','w1','w2','l1','l0','t0','t1','t2','t3','t4','t5']
import os;os.makedirs(OUT,exist_ok=True)
def crop(im,x0,x1,y0,y1):
    a=im[y0:y1,x0:x1].astype(np.float32);k=np.clip((a[...,3]-14)*255/241,0,255);a[...,3]=k;ys,xs=np.where(k>4)
    b=(xs.min(),ys.min(),xs.max()+1,ys.max()+1);return Image.fromarray(a.astype(np.uint8)[b[1]:b[3],b[0]:b[2]]),x0+b[0],y0+b[1]
J={}
for v in('meadow','island','dusk','plan'):
    comp(v,f'sad/{v}-bg.png',f'sad/{v}-fon.png');Image.open(f'sad/{v}-fon.png').save(OUT+f'sad-{v}-fon.webp',quality=74,method=6)
    im=np.asarray(Image.open(f'sad/{v}-spr.png').convert('RGBA'));H,W=im.shape[:2];ys=H/2+1.9*U,H/2-.1*U;mid=int((ys[0]+ys[1])/2+(.35 if v!='plan' else .1)*U);sp={}
    SX=[-11+2*k for k in range(11)];TX=[-11.4,-9.2,-6.6,-3.4,.6,5.6]
    px=lambda x:int(max(0,min(W,W/2+x*U)))
    for i,n in enumerate(NAMES):
        if i<11:x=SX[i];q=crop(im,px(x-.75),px(x+1.25),mid,H);ay=ys[0]
        else:x=TX[i-11];n_=(TX+[12.5])[i-10];q=crop(im,px(x-.55 if i<14 else x-1.3),px(min(x+3.6,n_-(.55 if i<13 else 1.05))),0,mid);ay=ys[1]
        if v=='island' and i>=11:   # у острова край близко: длинная тень дерева легла бы на небо
            a=np.asarray(q[0]).copy();X=(np.arange(a.shape[1])+q[1]-(W/2+x*U))/U;fade=np.clip((.62-X)/.45,0,1);sh=(a[...,:3].max(2)<14)&(a[...,3]<250);a[...,3]=np.where(sh,a[...,3]*fade[None],a[...,3]);xe=np.where(a[...,3].max(0)>4)[0].max()+1;q=(Image.fromarray(a[:,:xe]),q[1],q[2])
        sp[n]=(q[0],(W/2+x*U-q[1])/U,(ay-q[2])/U)
    if v=='island':
        b=np.asarray(Image.open('sad/island-br.png').convert('RGBA'));q=crop(b,0,1080,0,720);sp['br']=(q[0],-q[1]/U,-q[2]/U)
    # полки
    x=y=h=0;L=[];WW=900
    for n,(m,ax,ay) in sorted(sp.items(),key=lambda z:-z[1][0].height):
        if x+m.width+6>WW:x=0;y+=h+6;h=0
        L.append((n,m,x+3,y+3,ax,ay));x+=m.width+6;h=max(h,m.height)
    S=Image.new('RGBA',(WW,y+h+6),(0,0,0,0));J[v]={'s':[WW,y+h+6]}
    for n,m,X,Y,ax,ay in L:
        S.paste(m,(X,Y));J[v][n]=[X,Y,m.width,m.height,round(ax,2),round(ay,2)]
    S.save(OUT+f'sad-{v}.webp',quality=84,method=6);S.save(f'sad/{v}-list.png')
json.dump(J,open('sad.json','w'),separators=(',',':'));print(json.dumps(J,separators=(',',':')))
