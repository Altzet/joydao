# спрайты → один лист static/img/ostrov-1.webp и карта isl.json: имя → [x,y,w,h на листе, x,y на кадре]
import json,os,sys
from PIL import Image,ImageChops
import numpy as np
D='/tmp/m/spr/';base=Image.open(D+'base.png').convert('RGBA');ba=np.array(base)[...,3]
from PIL import ImageFilter
LAND=np.array(Image.fromarray(ba).filter(ImageFilter.GaussianBlur(7))).astype(float)/255;LAND=np.clip(LAND*2-1,0,1)
OUT=sys.argv[1] if len(sys.argv)>1 else '/tmp/m/ostrov-1.webp';L=[]
skip={'golden0','house_'}
for f in sorted(os.listdir(D)):
    k=f[:-4]
    if k in skip:continue
    a=np.array(Image.open(D+f).convert('RGBA'))
    if k!='base':
        rgb=a[...,:3].astype(int).max(2);al=a[...,3].astype(float);sh=np.clip((44-rgb)/30,0,1)*(al<240)   # тень: почти чёрное и полупрозрачное
        if k not in('pier','bridge5','balloon'):al*=1-sh*(1-LAND)     # за берегом тень не падает
        dim=np.clip((al-46)*.95,0,150) if k not in('pier','bridge5') else np.clip((al-70)*.6,0,90);al=al*(1-sh)+dim*sh
        al[al<14]=0;a[...,3]=al.astype('uint8')
    im=Image.fromarray(a);bb=im.getchannel('A').getbbox();L.append((k,im.crop(bb),bb))
L.sort(key=lambda t:-t[1].height);W=1600;x=y=row=0;P={}
for k,im,bb in L:
    if x+im.width>W:x=0;y+=row+2;row=0
    P[k]=(x,y);x+=im.width+2;row=max(row,im.height)
S=Image.new('RGBA',(W,y+row));M={}
for k,im,bb in L:S.paste(im,P[k]);M[k]=[*P[k],im.width,im.height,bb[0],bb[1]]
S.save(OUT,quality=82,alpha_quality=80,method=6);json.dump(M,open('/tmp/m/isl.json','w'),separators=(',',':'));print(S.size,os.path.getsize(OUT)//1024,'KB',len(M))
