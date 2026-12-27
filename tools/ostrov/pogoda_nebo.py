"""Небо, солнце, луна, дождь и снег для картинок погоды бота: python pogoda_nebo.py <вид> <кадр.png> <куда.jpg> [знак.png]"""
import sys,math,random
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
X=lambda h:tuple(int(h[i:i+2],16) for i in(1,3,5))
SKY={'sun':('#5FB4E6','#A9DAF0','#FFF0CF'),'rain':('#6F8093','#97A7B5','#C3CDD2'),'snow':('#8FB3D3','#BFD6E6','#F3E7DC'),'frost':('#0F1A40','#27386F','#6D6FA0'),'wind':('#7F9DB8','#B3C6D2','#EFE0C4'),'zakat':('#7FB2DA','#F3C9B0','#FFD79A'),'vecher':('#3A3F7E','#A56F98','#FFB27A')}
v,src,out=sys.argv[1:4];f=Image.open(src).convert('RGBA');W,H=f.size;u=W/1200;r=random.Random(8)
a=np.asarray(f);hz=int(np.where(a[:,-W//12:,3].min(1)<=250)[0].max())+2  # линия горизонта: ниже неё кадр сплошной
sky=[X(c) for c in SKY[v]];y=np.linspace(0,1,hz+2);g=np.stack([np.interp(y,(0,.55,1),[c[k] for c in sky]) for k in range(3)],1).astype(np.uint8)
b=Image.new('RGB',(W,H),sky[2]);b.paste(Image.fromarray(np.repeat(g[:,None],W,1)),(0,0))
def small(fn,blur=0,q=4):  # широкие свечения считаем на четверти размера
    m=Image.new('L',(W//q,H//q),0);fn(ImageDraw.Draw(m),1/q);return m.filter(ImageFilter.GaussianBlur(blur*u/q)).resize((W,H),Image.BICUBIC)
def disc(x,y,R,s=2):
    m=Image.new('L',(W*s,H*s),0);ImageDraw.Draw(m).ellipse([(x-R)*u*s,(y-R)*u*s,(x+R)*u*s,(y+R)*u*s],fill=255);return m.resize((W,H),Image.LANCZOS)
def glow(x,y,R,bl,col,k):b.paste(col,(0,0,W,H),small(lambda d,q:d.ellipse([(x-R)*u*q,(y-R)*u*q,(x+R)*u*q,(y+R)*u*q],fill=255),bl).point(lambda p:int(p*k)))
if v=='sun':
    glow(985,102,150,70,(255,236,170),.75);glow(985,102,80,26,(255,226,130),.8);b.paste((255,205,84),(0,0),disc(985,102,52));b.paste((255,226,128),(0,0),disc(979,95,40).filter(ImageFilter.GaussianBlur(9*u)))
if v=='zakat':glow(985,115,150,70,(255,232,150),.9);b.paste((255,176,74),(0,0),disc(985,100,50));b.paste((255,206,110),(0,0),disc(980,94,38).filter(ImageFilter.GaussianBlur(9*u)))
if v=='vecher':
    glow(960,190,170,80,(255,190,120),.6)
    for i in range(60):x,yy,q=r.random()*W,r.random()*hz*.55,r.uniform(.6,1.6)*u;ImageDraw.Draw(b).ellipse((x-q,yy-q,x+q,yy+q),fill=(236,220,226))
if v=='snow':glow(900,150,60,60,(255,238,214),.7)
if v=='wind':glow(985,170,60,60,(255,236,190),.8)
if v=='frost':
    s=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(s)
    for i in range(150):
        x,yy,q=r.random()*W,r.random()**1.3*hz*.92,r.uniform(.6,1.9)*u;d.ellipse((x-q,yy-q,x+q,yy+q),fill=(255,246,226,int(r.uniform(90,240)*(1-yy/hz*.8))))
    b.paste(s,(0,0),s);glow(960,92,60,42,(214,224,255),.5)
    m=np.asarray(disc(960,92,50)).astype(int)-np.asarray(disc(985,79,45)).astype(int);b.paste((255,243,208),(0,0),Image.fromarray(np.clip(m,0,255).astype(np.uint8)))
a=a.copy();a[hz-3:hz,:,3]=np.where(a[hz-9,:,3]>200,a[hz-3:hz,:,3],0);f=Image.fromarray(a);b.paste(f,(0,0),f)
# дымка у горизонта прячет край моря; поверх острова не ложится: он ближе
yy=np.arange(H);k=np.exp(-np.clip(yy-hz,0,None)/(13*u))*(yy>=hz);sea=a[...,:3].astype(np.int16);ref=np.median(sea[hz+4:hz+int(12*u)+5,-int(60*u):].reshape(-1,3),0)
near=np.abs(sea-ref).max(2)<(34 if v!='frost' else 26)
near=np.asarray(Image.fromarray((near*255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(1.2)))/255
hm=Image.fromarray((k[:,None]*near*170).astype(np.uint8));b.paste(tuple(sky[2]),(0,0,W,H),hm)
if v=='rain':
    b=Image.blend(b,Image.new('RGB',(W,H),(140,156,172)),.10)
    for n,L,w,al,bl in((520,34,1.2,70,.6),(230,62,2.0,95,.5),(46,120,3.4,70,1.6)):
        s=Image.new('L',(W,H),0);d=ImageDraw.Draw(s)
        for i in range(n):x,yy,l=r.uniform(-40,W+40),r.uniform(-80,H),L*u*r.uniform(.6,1.2);d.line((x,yy,x-l*.20,yy+l),fill=int(al*r.uniform(.5,1.3)),width=max(1,round(w*u)))
        b.paste((236,244,250),(0,0,W,H),s.filter(ImageFilter.GaussianBlur(bl*u)))
    s=Image.new('L',(W*2,H*2),0);d=ImageDraw.Draw(s)   # круги от капель на воде
    for i in range(130):
        x,yy=r.randrange(W),r.randrange(hz+int(150*u),H);t=(yy-hz)/(H-hz);c=a[yy,x]
        if 120*u<x<1080*u and yy<610*u:continue
        if int(c[2])>int(c[0])+18:q=(3+15*t)*u*r.uniform(.6,1.2);d.ellipse(((x-q)*2,(yy-q*.3)*2,(x+q)*2,(yy+q*.3)*2),outline=int(150*r.uniform(.4,1)),width=2)
    b.paste((240,248,250),(0,0,W,H),s.resize((W,H),Image.LANCZOS))
if v=='snow':
    for n,q0,q1,al,bl in((420,1.0,2.0,190,.5),(170,2.2,3.6,215,.8),(34,5,9,170,3.2)):
        s=Image.new('L',(W,H),0);d=ImageDraw.Draw(s)
        for i in range(n):x,yy,q=r.random()*W,r.random()*H,r.uniform(q0,q1)*u;d.ellipse((x-q,yy-q,x+q,yy+q),fill=int(al*r.uniform(.6,1)))
        b.paste((255,255,255),(0,0,W,H),s.filter(ImageFilter.GaussianBlur(bl*u)))
if v in('frost','vecher'):  # тёплый свет окон и фонаря
    n=np.asarray(b).astype(np.int16);m=Image.fromarray((((n[...,0]>205)&(n[...,2]<190)&(np.arange(H)[:,None]>hz*.8))*255).astype(np.uint8)).resize((W//4,H//4),Image.BOX).filter(ImageFilter.GaussianBlur(5*u)).resize((W,H),Image.BICUBIC);b.paste((255,178,84),(0,0,W,H),m.point(lambda p:min(150 if v=='frost' else 80,int(p*(1.3 if v=='frost' else .7)))))
if len(sys.argv)>4:
    z=Image.open(sys.argv[4]).convert('RGBA');z=z.resize((round(z.width*u),round(z.height*u)),Image.LANCZOS) if u!=1 else z;b.paste(z,(0,0),z)
b.save(out,quality=88,optimize=True,progressive=True)
