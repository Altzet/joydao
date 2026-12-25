"""Небо, облака, луна и звёзды за садом: comp(вид, кадр без неба, куда)."""
import sys,math,random
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
def grad(w,h,st):
    y=np.linspace(0,1,h);a=np.stack([np.interp(y,[s[0] for s in st],[s[1][k] for s in st]) for k in range(3)],1);return Image.fromarray(np.repeat(a[:,None],w,1).astype(np.uint8))
def X(h):h=h.lstrip('#');return tuple(int(h[i:i+2],16) for i in(0,2,4))
SKY={'meadow':[(0,X('#8CCBE6')),(.38,X('#DDF0F2')),(1,X('#FBEFD6'))],'dusk':[(0,X('#141F47')),(.09,X('#3C3B70')),(.16,X('#9A5F7C')),(.23,X('#EE9C6A')),(1,X('#EE9C6A'))],'island':[(0,X('#8FC6E8')),(.55,X('#DCEBF0')),(1,X('#FCE3C2'))],'plan':[(0,X('#7FB145')),(1,X('#7FB145'))]}
def comp(v,src,out):
    f=Image.open(src).convert('RGBA');w,h=f.size;b=grad(w,h,SKY[v]).convert('RGBA');u=w/360
    if v in('meadow','dusk','island'):
        g=Image.new('RGBA',(w,h),(0,0,0,0));d=ImageDraw.Draw(g)
        if v=='dusk':
            r=random.Random(3)
            for i in range(60):x,y,q=r.random()*w,r.random()*h*.2,r.uniform(.3,.85)*u;d.ellipse((x-q,y-q,x+q,y+q),fill=(255,244,220,int(r.uniform(90,240)*(1-y/h/.24))))
            m=Image.new('L',(w*2,h*2),0);md=ImageDraw.Draw(m);cx,cy,q=140*u*2,19*u*2,9.5*u*2;md.ellipse((cx-q,cy-q,cx+q,cy+q),fill=255);md.ellipse((cx-q+7*u,cy-q-5*u,cx+q+7*u,cy+q-5*u),fill=0);m=m.resize((w,h),1)
            gl=m.filter(ImageFilter.GaussianBlur(9*u));b.paste(Image.new('RGBA',(w,h),(255,232,180,255)),(0,0),gl.point(lambda p:int(p*.9)));g.paste((255,243,212,255),(0,0),m)
        if v=='meadow':
            c=Image.new('L',(w,h),0);cd=ImageDraw.Draw(c)
            for x,y,s in((60,22,1),(200,14,.7),(310,34,1.1)):
                for a,e,rx,ry in((-22,3,16,6),(0,-2,20,10),(20,3,17,7)):cd.ellipse(((x+(a-rx)*s)*u,(y+(e-ry)*s)*u,(x+(a+rx)*s)*u,(y+(e+ry)*s)*u),fill=235)
            c=c.filter(ImageFilter.GaussianBlur(2.6*u));g.paste((255,255,255,255),(0,0),c)
        b=Image.alpha_composite(b,g)
    b=Image.alpha_composite(b,f).convert('RGB')
    if v=='dusk':
        a=np.asarray(b).astype(np.float32);k=np.clip(a.min(2)-222,0,30)/30;hl=Image.fromarray((a*k[...,None]).astype(np.uint8)).resize((w//4,h//4));gl=np.asarray(hl.filter(ImageFilter.GaussianBlur(2.2*u)).resize((w,h),2)).astype(np.float32)
        yy=np.arange(h)[:,None,None]/h;b=Image.fromarray(np.clip(a+gl*np.array([1.5,.95,.4])*(yy>.3),0,255).astype(np.uint8))
    b.save(out)
