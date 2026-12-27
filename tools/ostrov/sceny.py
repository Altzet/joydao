# сцены к сообщениям бота: v=<имя картинки>; остров или два, камера с горизонтом; небо кладёт pogoda_nebo.py (sun | zakat | vecher)
V=A['v'];rg=random.Random(5)
SKYV={'most3':'zakat','most4':'vecher','mutual':'zakat','bottle':'zakat','mood':'vecher','garden':'zakat','visit':'zakat','guess':'zakat','help':'vecher'}.get(V,'sun')
TWO=V in('most1','most2','most3','most4','meet','mutual')
ISL=[(-4.35,.15,2.75,0),(4.35,.15,2.75,2.1)] if TWO else [(0,0,3.75,0)]
def rr(th,R,p):return R*(1+.07*np.sin(3*th+PH[0]+p)+.045*np.sin(5*th+PH[1]+p)+.05*np.sin(2*th+PH[2]+p))
def tq(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float);o=None
    for cx,cy,R,p in ISL:
        a=x-cx;b=(y-cy)*1.12;t=np.hypot(a,b)/rr(np.arctan2(b,a),R,p);o=t if o is None else np.minimum(o,t)
    return o
def hz(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float);t=tq(x,y)+.012*vn(x,y,2.4,3)
    return -.35*sm(1.0,1.2,t)+.16*sm(1.0,.9,t)+.42*sm(.9,.78,t)+.25*sm(.8,.2,t)+.05*vn(x,y,.9)*sm(.9,.7,t)
Z=lambda x,y:float(hz(x,y));POND=(99,99,.1)  # пруда в этих сценах нет
PTH=[[(-6.6,-.9),(-5.2,-1.0),(-3.6,-.55),(-2.0,-.3)],[(2.0,-.3),(3.4,-.6),(5.0,-1.0),(6.8,-.9)]] if TWO else [[(-.75,-4.6),(-.7,-3.4),(-.95,-2.2),(-1.2,-1.1),(-1.25,.1)]]
if V=='exchange':PTH=[[(-.2,-4.6),(-.2,-3.4),(-.1,-2.2),(.2,-1.3),(1.2,-.9)]]
if V=='visit':PTH=[[(.1,-4.6),(.05,-3.4),(0,-2.2),(-.3,-1.0),(-.9,.1)]]
PALL=np.vstack([dense(p) for p in PTH])
def gcol(X,Y,z):
    n=vn(X,Y,1.6,5);n2=vn(X,Y,5,1);one=np.ones(z.shape+(1,))
    c=mixc(C('#6FA83C')*one,C('#94BF4B'),sm(-.6,.7,n));c=mixc(c,C('#4F8B36'),.5*sm(.1,.8,n2))
    sand=mixc(C('#F3DDA6')*one,C('#E3C283'),sm(-.5,.7,n2));t=tq(X,Y)+.012*vn(X,Y,2.4,3)
    c=mixc(c,sand,sm(.82,.86,t));c=mixc(c,C('#B08D5C'),.7*sm(.95,1.0,t));return mixc(c,sand*.94,sm(.30,.21,pdist(X,Y)+.05*n2))
EX=8.2 if TWO else 4.8
grid('land',np.arange(-EX,EX,.03),np.arange(-4.8,4.8,.03),hz,gcol,vcmat('land',.95,.5,14))
SEA={'sun':('#8FE3D0','#25AEB8','#1286A8'),'zakat':('#A6DCC8','#3AA3AC','#2C7F9C'),'vecher':('#6FA9BE','#33709A','#27568A')}[SKYV]
def seac(X,Y,z):
    t=tq(X,Y)+.02*vn(X,Y,1.5,2);c=mixc(C(SEA[0])*np.ones(X.shape+(1,)),C(SEA[1]),sm(1.0,1.35,t));c=mixc(c,C(SEA[2]),sm(1.3,2.6,t))
    for r,wd,k in((1.02,.016,1),(1.11,.010,.75),(1.23,.007,.45)):c=mixc(c,C('#FFFFFF'),k*np.exp(-((t+.02*vn(X,Y,3.1,4)-r)/wd)**2)*sm(-.75,.1,vn(X,Y,1.9,r*9)+(1.02>=r)*.9))
    return c
wm=vcmat('sea',.2,.35,2.2);wm.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.05
gx=np.concatenate([-np.geomspace(700,14,60),np.arange(-13.9,13.9,.06),np.geomspace(14,700,60)]);gy=np.concatenate([np.arange(-11.5,14,.06),np.geomspace(14.1,850,90)])
grid('sea',gx,gy,lambda X,Y:.03+.012*vn(X,Y,2.4)*np.clip(20/(np.abs(Y)+1),0,1),seac,wm)
def rk(x,y,s,m=STONE):
    b=B();b.ball(.2*s,m,n=8);b.v=[tuple(v*(1+.22*math.sin(j*2.3+x*5)) for v in p) for j,p in enumerate(b.v)];b.sm=[False]*len(b.f);b.obj('rk',T(x,y,Z(x,y)+.03)@SC(1.2,1,.8),0)
for cx,cy,R_,p in ISL:
    for i in range(46):
        a=i*2*math.pi/46+rg.uniform(-.05,.05);q=float(rr(a,R_,p))*rg.uniform(.84,1.02);x,y=cx+q*math.cos(a),cy+q*math.sin(a)/1.12
        if TWO and abs(x)<2.9 and abs(y+.3)<.8:continue
        if not TWO and y<-1.5 and abs(x+.5)<(2.6 if V=='bottle' else 1.0):continue
        if i%3 or y>0:rk(x,y,rg.uniform(.7,1.9 if not TWO else 1.4),[STONE,STONEL][i%2])
b=B()
for p in PTH:
    for q in dense(p,.1):
        for _ in range(2):
            x,y=q[0]+rg.uniform(-.2,.2),q[1]+rg.uniform(-.2,.2)
            if tq(x,y)<.86:b.ball(rg.uniform(.04,.08),[STONE,STONEL,WHITE][rg.randrange(3)],T(x,y,Z(x,y)+.004)@SC(1.2,1,.5),7)
b.obj('peb',bev=0)
def tr(c,x,y,s):put(c,T(x,y,Z(x,y)-.02)@SC(s));KEEP.append((x,y,.16))
def pl(x,y,z,e,r=.1,c=(1,.6,.27)):
    l=bpy.data.lights.new('l','POINT');l.energy=e;l.color=c;l.shadow_soft_size=r;o=bpy.data.objects.new('l',l);o.visible_glossy=False;o.location=(x,y,z);ROOT.objects.link(o)
def lamp(x,y,h=1.15,sg=1,k=1.8):
    b=B();P=T(x,y,Z(x,y));b.box(.07,.07,h,WOODD,P);b.beam(P@Vector((0,0,h-.04)),P@Vector((.26*sg,0,h-.04)),.045,WOODD);lantern(b,P@T(.23*sg,0,h-.36)@SC(k));b.obj('lamp',bev=.006)
    if SKYV=='vecher':pl(x+.23*sg,y-.2,Z(x,y)+h-.3,26)
def puff(x,y,z,s,sd,m):
    r=random.Random(sd);b=B()
    for i in range(54):a=r.uniform(-1,1);q=(1-a*a)**.5;b.ball(s*r.uniform(.16,.42)*(.5+.65*q),m,T(x+a*s*1.75,y+r.uniform(-.35,.35)*s,z+r.uniform(0,.5)*s*q),18)
    b.obj('cloud',bev=0)
CL=mat('cloud','#FFFFFF' if SKYV=='sun' else '#FFE3D2' if SKYV=='zakat' else '#A99BC4',1,emit=.45 if SKYV!='vecher' else .12)
puff(-1.0,16,7.0,1.25,3,CL);puff(13.6,24,5.6,1.5,4,CL);puff(-14.5,24,6.6,1.7,6,CL)
BU=[];DEC=1
# ---- предметы ----
def shovel(x,y,rot,lean=.12,s=1.0,m=IRON):
    b=B();b.rod((0,0,.05),(0,0,1.25),.028,WOODL,10);b.rod((-.13,0,1.25),(.13,0,1.25),.028,WOOD,10);v=[(-.13,0,.12),(.13,0,.12),(.12,.02,-.12),(0,.03,-.26),(-.12,.02,-.12)];b.add(v,[(0,1,2,3,4)],m);b.add([(p[0],p[1]+.02,p[2]) for p in v],[(4,3,2,1,0)],m);b.cyl(.045,.12,m,T(0,0,.08),10)
    b.obj('shov',T(x,y,Z(x,y)+.1)@RZ(rot)@RY(lean)@SC(s),0)
def can(M,m=None):
    m=m or mat('can','#2F8F7C',.4);b=B();b.lathe([(.26,0),(.27,.02),(.24,.46),(.18,.50)],m,n=28);b.lathe([(.275,.05),(.275,.09)],YEL,n=28,cap=False);b.rod((.2,0,.12),(.62,0,.56),.045,m,12);b.lathe([(.05,0),(.13,.10),(.13,.13),(.0,.13)],m,T(.62,0,.56)@RY(math.radians(50)),16)
    P=[(-.18+(-.30)*math.sin(t),0,.27+.24*math.cos(t)) for t in np.linspace(.1,3.0,40)]
    for p,q in zip(P,P[1:]):b.rod(p,q,.026,m,8)
    P=[(.17*math.cos(t),0,.46+.24*math.sin(t)) for t in np.linspace(0,math.pi,40)]
    for p,q in zip(P,P[1:]):b.rod(p,q,.024,m,8)
    b.obj('can',M,0)
SOI2=mat('soil2','#7A5234',.95,var=.25,scale=9,bump=.7);LEAF=mat('lf','#8FD048',.55,emit=.05)
def sprout(x,y,s=1.0,i=0):
    b=B();b.lathe([(.26,-.05),(.22,.03),(.14,.085),(.02,.10)],SOI2,n=16);b.rod((0,0,.05),(.01,0,.30),.018,LEAF,6)
    for sg in(-1,1):b.ball(.10,LEAF,T(.01+sg*.10,-.01,.33)@RY(-sg*.45)@SC(1.15,.6,.24),12)
    b.obj('sprout',T(x,y,Z(x,y))@RZ(i*.5-.4)@SC(s),0)
FONT=None
def text(ch,M,size,m,ex=.035):
    global FONT
    FONT=FONT or bpy.data.fonts.load('/tmp/m/Unbounded.ttf');cu=bpy.data.curves.new('t','FONT');cu.body=ch;cu.font=FONT;cu.size=size;cu.extrude=ex;cu.align_x='CENTER';cu.align_y='CENTER';cu.offset=.018;o=bpy.data.objects.new('t',cu);o.data.materials.append(m);o.matrix_world=M;ROOT.objects.link(o)
PAPER=mat('paper','#FFF8E6',.7)
def heart(b,M,s,m):
    P=[(16*math.sin(t)**3/16*s,0,(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))/16*s) for t in np.linspace(0,2*math.pi,41)[:-1]];n=len(P)
    b.add(P+[(x,-.05,z) for x,y,z in P],[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],m,M)
def card(x,y,rot,tilt,edge,what,s=1.0,dz=0):
    M=T(x,y,Z(x,y)+dz)@RZ(rot)@RX(-.10)@RY(tilt)@SC(s);b=B();b.box(1.12,.07,1.56,edge,M@T(0,.012,0));b.obj('cd',bev=.03);b=B();b.box(1.0,.06,1.44,PAPER,M@T(0,-.012,.06));b.obj('cp',bev=.02)
    if what=='?':text('?',M@T(0,-.05,.80)@RX(math.pi/2),1.05,edge)
    elif what=='h':b=B();heart(b,M@T(0,-.05,.82),.34,edge);b.obj('hr',bev=0)
    elif what=='l':
        b=B();
        for i,w in enumerate((.62,.72,.5)):b.box(w,.02,.055,mat('ink','#8B7B66',.8),M@T(-.36+w/2,-.045,.42+(2-i)*.17))
        b.ball(.13,edge,M@T(0,-.04,1.16)@SC(1,.25,1),16);b.obj('ln',bev=0)
def bottle(M,cork=True):
    gm=bpy.data.materials.new('glass');gm.use_nodes=True;p=gm.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=rgb('#C2EEE0');p.inputs['Transmission Weight'].default_value=1;p.inputs['Roughness'].default_value=.03;p.inputs['IOR'].default_value=1.25
    CORK=mat('cork','#B9834C',.9,var=.25,scale=14,bump=.5);PAP=mat('pap','#FFF0C6',.85,emit=.32);RIB=mat('rib','#E8472C',.5,emit=.35)
    out=[(.02,0),(.50,.0),(.60,.07),(.62,.2),(.62,1.45),(.58,1.68),(.42,1.92),(.25,2.1),(.215,2.25),(.215,2.62),(.27,2.64),(.27,2.76),(.215,2.78)];inn=[(.165,2.78),(.165,2.2),(.2,2.08),(.37,1.86),(.53,1.64),(.565,1.44),(.565,.2),(.54,.12),(.46,.07),(.02,.07)]
    b=B();b.lathe(out+inn,gm,M,56);b.obj('bot',bev=0);b=B();b.cyl(.158,.42,CORK,M@T(0,0,2.55),20,.185);b.obj('cork',bev=.01);N=M@T(-.05,0,.22)
    sp=[((.36-.0045*k)*math.cos(k*.21),(.36-.0045*k)*math.sin(k*.21)) for k in range(60)];b=B();b.add([(x,y,h) for h in(0,1.36) for x,y in sp],[(k,k+1,k+61,k+60) for k in range(59)],PAP,N,True);b.obj('pap',bev=0);b=B();b.lathe([(.372,.58),(.385,.6),(.385,.74),(.372,.76)],RIB,N,32);b.obj('rib',bev=0)
# ---- мосты как на карте: 1 канатный, 2 подвесной, 3 дощатый, 4 каменный, 0 — недостроенный ----
def most(k,x0=-2.45,x1=2.45,y=-.3):
    za=min(Z(x0,y),Z(x1,y))+.03;L=x1-x0;w=.42;sag={0:.0,1:.34,2:.26,3:-.16,4:-.55}[k];f=lambda t:za+.05-sag*math.sin(math.pi*t);X=lambda t:x0+L*t;b=B();r=random.Random(3)
    N=34;ROPE=mat('rope','#D9B26A',.9,var=.2,scale=20)
    if k in(1,2):
        for sx in(0,1):
            for sy in(-1,1):b.rod((X(sx),y+sy*w,za-.5),(X(sx),y+sy*w,za+.92),.062,WOOD,12);b.lathe([(.078,.66),(.085,.70),(.078,.74),(.085,.78),(.078,.82)],ROPE,T(X(sx),y+sy*w,za),12);b.ball(.07,WOODL,T(X(sx),y+sy*w,za+.93),10)
        rl=lambda t:f(t)+.74-.10*math.sin(math.pi*t)
        for sy in(-1,1):
            for i in range(28):
                a,c=i/28,(i+1)/28
                for g,q in((lambda t:f(t),.026),(rl,.028))+(((lambda t:(f(t)+rl(t))/2,.018),) if k==1 else ()):b.rod((X(a),y+sy*w,g(a)),(X(c),y+sy*w,g(c)),q,ROPE,8)
            for i in range(1,17):
                t=i/17;b.rod((X(t),y+sy*w,f(t)),(X(t+(.02 if k==1 else 0)),y+sy*w,rl(t)),.013,ROPE,6)
        n=26
        for i in range(n):
            t=(i+.5)/n
            if k==1 and i%4 not in(0,):   # канатный: редкие доски на верёвках
                b.rod((X(t),y-w,f(t)),(X(t+.012),y+w,f(t)),.013,ROPE,6);continue
            b.box(L/n*(.80 if k==2 else 1.0),2*w+.08,.05,[WOODL,WOOD][r.randrange(2)] if k==2 else WOODL,T(X(t),y,f(t))@RY(r.uniform(-.05,.05))@RZ(r.uniform(-.04,.04)))
    elif k in(0,3):
        n=34
        for i in range(n):
            t=(i+.5)/n
            if k==0 and .34<t<.66:continue
            b.box(L/n*.90,2*w+.06,.06,[WOODL,WOODL,WOOD][r.randrange(3)],T(X(t),y,f(t))@RZ(r.uniform(-.02,.02)))
        for i in range(9):
            t=i/8
            if k==0 and .33<t<.67:continue
            for sy in(-1,1):
                b.rod((X(t),y+sy*w,-.5),(X(t),y+sy*w,f(t)+.62),.05,WOOD,10);b.ball(.055,WOODL,T(X(t),y+sy*w,f(t)+.63),8)
                b.lathe([(.075,.045),(.11,.05),(.075,.055)],mat('foam','#FFFFFF',.6),T(X(t),y+sy*w,0),14,cap=False) if .1<t<.9 else None
                if i<8 and not(k==0 and .25<=t<.75):
                    for h in(.32,.56):b.beam((X(t),y+sy*w,f(t)+h),(X(t+.125),y+sy*w,f(t+.125)+h),.04,WOODL,.06)
        for t in((0,1) if k==3 else (0,.25,.75,1)):
            for sy in(-1,1):lantern(b,T(X(t),y+sy*w,f(t)+.67)@SC(1.7))
    else:
        MB=mat('marble','#E9DCC2',.6,var=.08,scale=4,bump=.2);n=44
        for i in range(n):
            t=(i+.5)/n;sl=math.atan2(f((i+1)/n)-f(i/n),L/n)
            for j in range(3):b.box(L/n*.95,2*w/3*.95,.07,[STONEL,MB,STONE][(i*2+j*3+i*j)%3],T(X(t),y-w+(j+.5)*2*w/3,f(t)-.02)@RY(-sl))
        lo=lambda t:-.3+(f(.5)+.3-.22)*max(0,math.sin(math.pi*((t*2)%1)))**.55*(.80+.20*math.sin(math.pi*t)) if .04<t<.96 else -.3
        for sy in(-1,1):
            Y=y+sy*(w+.03);M_=72
            for i in range(M_):
                a,c=i/M_,(i+1)/M_;v=[]
                for q in(Y-.06,Y+.06):v+=[(X(a),q,min(lo(a),f(a)-.12)),(X(c),q,min(lo(c),f(c)-.12)),(X(c),q,f(c)+.30),(X(a),q,f(a)+.30)]
                b.add(v,[(0,1,2,3),(7,6,5,4),(0,4,5,1)],[MB,STONEL][(i//3)%2]);b.beam((X(a),Y,f(a)+.32),(X(c),Y,f(c)+.32),.17,MB,.07)
            for t in(0,.25,.5,.75,1):b.box(.2,.2,.52,MB,T(X(t),Y,f(t)-.02));b.box(.25,.25,.05,STONEL,T(X(t),Y,f(t)+.5));b.rod((X(t),Y,f(t)+.54),(X(t),Y,f(t)+.80),.02,IRON,6);lantern(b,T(X(t),Y,f(t)+.78)@SC(1.9));pl(X(t),Y-.12,f(t)+.95,7) if sy<0 else None
            for q in range(150):t=r.random();b.ball(r.uniform(.03,.06),[PINK,WHT,L2,L1,L2,RED][q%6],T(X(t),Y+sy*.07,f(t)+.30-r.uniform(0,.20)*(1+math.sin(t*40))),7)
        # опора между арками
        b.box(.34,2*w+.3,f(.5)+.2,MB,T(X(.5),y,-.3))
    b.obj('most',bev=.006)
def two():
    house(-4.95,.95,.18,.98);tr(OAK2,-3.2,1.2,1.05);tr(PINE,-6.7,1.0,1.1);tr(APP,-6.5,-.75,.8) if False else tr(BUSH,-6.3,-.5,1.3)
    hut(4.85,.95,-.25) if V in('most1','meet','mutual') else house(4.95,.95,-.25,.92);tr(BLO,3.3,1.2,1.15);tr(PINE,6.55,1.15,1.1);tr(PINE,4.35,1.75,.95);tr(BUSH,6.2,-.55,1.3);tr(BUSH,-4.2,-1.35,1.0);tr(BUSH,3.7,-1.5,1.0)
CAM=((.1,-12.0,3.8),(.1,0,2.12),51)
if TWO:
    two();CAM=((0,-10.7,3.35),(0,0,1.72),51)
    if V=='meet':most(0);lamp(-2.75,.55,1.1);lamp(2.75,.55,1.1,-1)
    elif V=='mutual':most(1);bottle(T(-.75,-3.3,.24)@RZ(.22)@RY(math.radians(74))@SC(.60));CAM=((0,-10.7,3.35),(0,0,1.50),51)
    else:most(int(V[-1]))
    if V=='most1' and False:boat(.6,-2.9,.3)
else:
    if V=='bottle':
        house(-1.7,1.1,-.1,1.05);tr(OAK,1.5,1.4,1.15);tr(PINE,.4,1.9,1.1);tr(BUSH,2.7,.3,1.2);tr(BUSH,-2.9,-.2,1.1)
        x,y=.05,-2.95;bottle(T(x-.85,y-.25,Z(x,y)+.50)@RZ(.20)@RY(math.radians(80))@SC(.74))
        b=B()
        for i in range(5):
            t=.4+i*1.2566
            for k in range(5):b.ball(.34*(.30-.045*k),ORG,T(math.cos(t)*.34*.22*k,math.sin(t)*.34*.22*k,.02)@SC(1,1,.6),8)
        b.obj('star',T(1.75,-2.55,Z(1.75,-2.55)),0)
        for sx,sy,m,s_ in((-1.6,-2.75,WHT,1.9),(1.3,-2.95,PINK,1.5)):
            b=B()
            for i in range(7):t=-.9+i*.3;b.ball(.05*s_,m,T(.07*s_*math.sin(t)*1.2,.07*s_*math.cos(t),.02)@RZ(-t)@SC(.45,1.5,.55),8)
            b.obj('sh',T(sx,sy,Z(sx,sy)),0)
        KEEP.append((-.5,-2.75,.55));KEEP.append((.5,-2.6,.5));CAM=((.1,-9.8,2.95),(.1,0,1.12),48)
    elif V in('party','guess'):
        house(-1.9,1.15,-.1,1.05);tr(OAK,2.35,1.2,1.15);tr(PINE,.75,1.9,1.1);tr(BUSH,-3.0,-.2,1.1);tr(BUSH,3.0,.1,1.1)
        AMB=mat('amb','#E8A33D',.5);GR=mat('grc','#1F7A5C',.5);CR=mat('crl','#E2583F',.5)
        if V=='party':card(-1.15,-1.5,.12,-.13,AMB,'?',1.12);card(1.35,-1.5,-.12,.13,CR,'?',1.12);card(.1,-1.95,0,0,GR,'?',1.22)
        else:
            card(-.72,-1.65,.10,-.08,GR,'h',1.25);card(.92,-1.65,-.10,.08,CR,'h',1.25)
            b=B();M=T(2.45,-1.75,Z(2.45,-1.75)+.10)@RZ(.5)@RY(math.radians(78))@SC(1.25);b.lathe([(.09,.0),(.09,.12)],PINK,M,12);b.lathe([(.095,.12),(.095,.2)],IRON,M,12);b.lathe([(.09,.2),(.09,1.05)],AMB,M,6,sm=False);b.lathe([(.09,1.05),(.03,1.24)],WOODL,M,6,sm=False);b.lathe([(.03,1.24),(.002,1.31)],IRON,M,6);b.obj('pencil',bev=0)
        KEEP.extend([(-1,-1.6,.6),(.1,-1.8,.7),(1.2,-1.6,.6)])
    elif V=='joint':
        house(-2.0,1.05,-.1,1.05);tr(PINE,.6,1.95,1.1);tr(OAK,2.6,1.05,1.05);tr(BUSH,-3.0,-.2,1.1)
        b=B();b.lathe([(1.15,-.1),(1.0,.08),(.55,.22),(.02,.26)],SOI2,T(.25,-1.15,Z(.25,-1.15)),40);b.obj('mnd',bev=0);put(APP,T(.25,-1.15,Z(.25,-1.15)+.2)@SC(1.45));KEEP.append((.25,-1.15,1.15))
        shovel(-1.0,-1.75,.3,-.16,1.5);shovel(1.5,-1.7,-.3,.16,1.5,mat('sh2','#B8483A',.5));can(T(-.55,-2.45,Z(-.55,-2.45))@RZ(.35)@SC(1.0));can(T(1.0,-2.45,Z(1.0,-2.45))@RZ(math.pi-.35)@SC(1.0),mat('can2','#E8A33D',.4))
    elif V=='deed':
        house(-2.0,1.05,-.1,1.05);tr(PINE,.6,1.95,1.1);tr(OAK,2.5,1.1,1.1);tr(BUSH,-3.0,-.2,1.1);KEEP.append((-.1,-1.4,1.0));KEEP.append((1.5,-1.8,.5));KEEP.append((-1.7,-1.9,.45))
        M=T(-.1,-1.45,Z(-.1,-1.45)-.02)@RX(-.12)@SC(1.15);b=B();b.box(1.9,.08,1.7,WOODL,M);b.box(1.76,.07,1.56,PAPER,M@T(0,-.02,.05));b.box(1.76,.09,.34,mat('crl','#E2583F',.5),M@T(0,-.025,1.29))
        for q in(-.55,-.18,.18,.55):b.rod(M@Vector((q,-.07,1.56)),M@Vector((q,-.07,1.76)),.03,IRON,8)
        for i in range(4):
            for j in range(6):
                hot=(i,j)==(2,3);b.box(.21,.03,.21,mat('amb','#E8A33D',.5) if hot else mat('cel','#EADFC6',.8) if (i,j)<(2,3) else mat('cel2','#F4ECD8',.8),M@T(-.70+j*.28,-.05,.98-i*.29))
        heart(b,M@T(.14,-.10,.98-2*.29+.10),.085,mat('grc','#1F7A5C',.5));b.obj('cal',bev=.012)
        Q=T(1.5,-1.85,Z(1.5,-1.85)+.5)@RZ(-.15);b=B();CK=mat('clock','#2F8F7C',.4);b.lathe([(.44,-.12),(.47,-.08),(.47,.10),(.42,.14)],CK,Q@RX(math.pi/2),36);b.lathe([(.40,.145),(.0,.146)],PAPER,Q@RX(math.pi/2),36)
        for i in range(12):a=i*.5236;b.box(.03,.02,.07,IRON,Q@RY(a)@T(0,-.155,.28))
        b.beam(Q@Vector((0,-.17,0)),Q@Vector((-.15,-.17,.15)),.045,IRON);b.beam(Q@Vector((0,-.17,0)),Q@Vector((.10,-.17,.27)),.035,IRON);b.ball(.04,RED,Q@T(0,-.17,0),8)
        for sg in(-1,1):b.ball(.17,YEL,Q@T(sg*.30,0,.46)@RY(sg*.55)@SC(1,1,.7),14);b.rod(Q@Vector((sg*.24,0,-.36)),Q@Vector((sg*.36,0,-.54)),.04,CK,8)
        b.obj('clock',bev=0);sprout(-1.75,-1.95,2.0)
    elif V=='garden':
        house(-2.1,1.15,-.1,1.0);tr(PINE,.5,1.95,1.1);tr(BLO,2.6,1.15,1.2);tr(BUSH,-3.0,-.2,1.1);KEEP.append((.2,-1.45,1.75));KEEP.append((-1.2,-1.45,1.0));KEEP.append((1.5,-1.45,1.0))
        for i in range(8):
            for j in range(2):pass
        for j,yy in enumerate((-.95,-1.8)):
            for i in range(5):sprout(-1.85+i*.82+j*.25,yy,1.65,i+j)
        M=T(-1.35,-1.35,Z(0,-1.2)+1.5)@RY(math.radians(34))@SC(1.35);can(M);W1=mat('drop','#BDEBFA',.1,emit=.35);b=B();o=M@Vector((.72,0,.64))
        for i in range(90):t=rg.random();a=rg.uniform(-1,1);b.ball(rg.uniform(.018,.034),W1,T(o.x-.02+.75*t+.16*a*t,o.y+rg.uniform(-.2,.2)*(.4+t),o.z-.05-1.75*t*t)@SC(.8,.8,1.5),7)
        b.obj('drops',bev=0)
    elif V=='help':
        light(1.35,.35);hut(-1.55,.85,.15);tr(PINE,-2.9,.8,1.15);tr(PINE,-.2,1.9,1.2);tr(BUSH,2.7,-.1,1.2);tr(BUSH,-2.7,-.7,1.1);pl(1.35,.0,Z(1.35,.35)+2.9,90,.2,(1,.8,.45))
        M=T(-.05,-1.95,Z(-.05,-1.95)+.72)@RX(math.radians(80))@SC(1.15);RW=[mat('ringr','#E2583F',.45),mat('ringw','#FFFBF0',.5)]  # спасательный круг
        n=48;m=16;v=[(( .62+.17*math.cos(q*2*math.pi/m))*math.cos(a*2*math.pi/n),(.62+.17*math.cos(q*2*math.pi/m))*math.sin(a*2*math.pi/n),.17*math.sin(q*2*math.pi/m)) for a in range(n) for q in range(m)]
        b=B()
        for g_ in(0,1):b.add(v,[(a*m+q,((a+1)%n)*m+q,((a+1)%n)*m+(q+1)%m,a*m+(q+1)%m) for a in range(n) if ((a+3)//6)%2==g_ for q in range(m)],RW[g_],M,True)
        b.obj('ring',bev=0);b=B();P=T(-.05,-1.72,Z(-.05,-1.72));b.rod(P@Vector((-.75,0,-.1)),P@Vector((-.75,0,1.5)),.055,WOOD);b.rod(P@Vector((.75,0,-.1)),P@Vector((.75,0,1.5)),.055,WOOD);b.beam(P@Vector((-.9,0,1.42)),P@Vector((.9,0,1.42)),.09,WOODL);b.rod(P@Vector((0,-.1,1.42)),P@Vector((0,-.2,1.2)),.03,CLOTH);b.obj('stand',bev=.01)
        boat(-4.4,-1.7,.5);KEEP.append((0,-1.8,.9));lamp(-2.0,-1.35,1.15)
    elif V=='visit':
        house(-1.35,1.0,-.12,1.25);tr(OAK,1.9,1.3,1.25);tr(BLO,-3.0,.45,1.0);tr(PINE,.55,2.0,1.15);arch(.05,-2.0,0,1.75)
        b=B()
        for sg in(-1,1):
            for i in range(9):
                x=.05+sg*(.95+i*.21);y=-2.0+.035*i*i*.5
                if tq(x,y)<.86:b.box(.12,.04,.62,WHITE,T(x,y,Z(x,y)-.03));b.lathe([(.085,0),(.001,.09)],WHITE,T(x,y,Z(x,y)+.59)@SC(1,.4,1),4);b.box(.23,.03,.06,WHITE,T(x,y+.03,Z(x,y)+.18));b.box(.23,.03,.06,WHITE,T(x,y+.03,Z(x,y)+.42))
        b.obj('fence',bev=.006);lamp(-1.35,-1.5,1.2);sign(1.75,-1.2,3,1.25);KEEP.append((0,-2.0,.5))
    elif V=='exchange':
        tr(OAK,-2.5,1.0,1.15);tr(PINE,-1.2,1.8,1.15);tr(PINE,2.9,.9,1.0);tr(BUSH,-3.0,-.4,1.1);house(1.9,1.25,-.2,.95)
        n0=len(ROOT.objects);shop(0,0,.0);S_=T(-.15,-.75,Z(-.15,-.75))@SC(1.75)
        for o in list(ROOT.objects)[n0:]:o.matrix_world=S_@T(0,0,-Z(0,0))@o.matrix_world
        b=B();crate(b,T(-1.95,-1.75,Z(-1.95,-1.75))@RZ(.3)@SC(2),RED);crate(b,T(-1.45,-2.2,Z(-1.45,-2.2))@RZ(-.2)@SC(2),YEL);crate(b,T(1.75,-1.75,Z(1.75,-1.75))@RZ(-.25)@SC(2),ORG);crate(b,T(1.3,-2.25,Z(1.3,-2.25))@RZ(.15)@SC(2),GRN);b.obj('cr',bev=.008);boat(4.6,-1.2,.35);KEEP.extend([(-.15,-.9,1.5),(-1.7,-2,.5),(1.5,-2,.5)])
    elif V=='mood':
        house(-1.2,.75,-.12,1.25);tr(OAK,1.5,1.25,1.3);tr(BLO,2.6,.3,1.1);tr(PINE,.45,2.0,1.2);tr(PINE,-2.8,1.1,1.1);bench(1.2,-1.35,.15);lamp(.1,-1.5,1.2)
        for k_,(h,e) in enumerate((('#FFC21F',.75),('#2FC45A',.6),('#FF7414',.7),('#7A45FF',.9))):
            b=B();m=mat('aura%d'%k_,h,.5,emit=e);n=160;q0=1.13+k_*.105;vv=[]
            for i in range(n):
                a=i*2*math.pi/n
                for dq in(0,.05):q=float(rr(a,3.75,0))*(q0+dq);vv.append((q*math.cos(a),q*math.sin(a)/1.12,.10+.03*math.sin(a*5+k_)))
            b.add(vv,[(2*i,2*i+1,(2*i+3)%(2*n),(2*i+2)%(2*n)) for i in range(n)],m,sm=True);b.obj('aura',bev=0)
        CAM=((.1,-13.0,4.7),(.1,0,2.35),51)
    elif V=='note':
        house(-2.0,1.05,-.1,1.05);tr(PINE,.6,1.95,1.1);tr(OAK,2.5,1.1,1.15);tr(BUSH,-3.0,-.2,1.1);KEEP.extend([(.1,-1.5,.8),(1.55,-2,.7)])
        P=T(-.25,-1.45,Z(-.25,-1.45))@RZ(-.35)@SC(1.45);BX=mat('box','#2F7F93',.45);b=B();b.box(.13,.13,.85,WOOD,P);n=16;pr=[(-.32,.85)]+[(-.32*math.cos(math.pi*i/n),1.13+.32*math.sin(math.pi*i/n)) for i in range(n+1)]+[(.32,.85)];k=len(pr)
        b.add([(x,yy,z) for yy in(-.55,.45) for x,z in pr],[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(i,k+i,k+(i+1)%k,(i+1)%k) for i in range(k)],BX,P);b.add([(x*.86,-.556,.85+(z-.85)*.9+.03) for x,z in pr],[tuple(range(k))],mat('dark','#1D3B45',.9),P)
        b.box(.05,.04,.46,RED,P@T(.36,-.1,1.05));b.box(.05,.2,.13,RED,P@T(.36,-.2,1.42));b.box(.48,.62,.03,PAPER,P@T(0,-.62,1.02)@RX(.10));b.obj('mail',bev=.012)
        M=T(1.45,-1.95,Z(1.45,-1.95)+.02)@RZ(-.14)@RX(-.22)@RY(.06)@SC(1.35);b=B();b.box(1.25,.06,.84,PAPER,M);LN=mat('fold','#D9C7A0',.8);b.beam(M@Vector((-.6,-.04,.80)),M@Vector((0,-.045,.36)),.022,LN);b.beam(M@Vector((.6,-.04,.80)),M@Vector((0,-.045,.36)),.022,LN);b.beam(M@Vector((-.6,-.04,.04)),M@Vector((-.2,-.04,.48)),.018,LN);b.beam(M@Vector((.6,-.04,.04)),M@Vector((.2,-.04,.48)),.018,LN);b.obj('env',bev=.02);b=B();heart(b,M@T(0,-.05,.38),.13,RED);b.obj('seal',bev=0)
for i in range(17000 if not TWO else 20000):
    x,y=rg.uniform(-EX,EX) if TWO else rg.uniform(-3.4,3.4),rg.uniform(-3.1,2.7)
    if float(tq(x,y))<.83 and free(x,y,-.06):inst(TF[i%4],T(x,y,Z(x,y))@RZ(i)@SC(rg.uniform(.8,1.3)))
k=0
for i in range(900):
    x,y=rg.uniform(-EX,EX),rg.uniform(-2.7,1.6)
    if k<80 and float(tq(x,y))<.8 and free(x,y,.05):inst(FL[k%5],T(x,y,Z(x,y))@RZ(k)@SC(1.6));k+=1
SUN,WC,EXP={'sun':((48,-48,4.8,(1,.85,.62)),((.62,.8,1,1),.8),.4),'zakat':((58,-58,4.2,(1,.70,.44)),((.80,.76,.95,1),.75),.35),'vecher':((60,-55,1.5,(1,.68,.55)),((.42,.42,.80,1),.8),.7)}[SKYV]
if SKYV=='vecher':
    for o in list(ROOT.objects):
        if o.name.startswith('house'):q=o.matrix_world@Vector((-.1,-1.15,.75));pl(q.x,q.y,q.z,7,.3)
s=bpy.data.lights.new('sun','SUN');s.energy=SUN[2];s.angle=.05;s.color=SUN[3];so=bpy.data.objects.new('sun',s);so.rotation_euler=Euler((math.radians(SUN[0]),0,math.radians(SUN[1])));ROOT.objects.link(so)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=WC[0];bg.inputs[1].default_value=WC[1]
c=bpy.data.cameras.new('c');c.sensor_width=36;c.lens=36/(2*math.tan(math.radians(CAM[2]/2)));c.clip_end=2000;co=bpy.data.objects.new('c',c)
co.location=CAM[0];d=Vector(CAM[1])-co.location;co.rotation_euler=d.to_track_quat('-Z','Y').to_euler();ROOT.objects.link(co);S.camera=co
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.render.film_transparent=True;S.render.image_settings.color_mode='RGBA'
S.cycles.samples=SPP;S.cycles.use_denoising=True;S.cycles.max_bounces=8 if V in('bottle','mutual') else 5;S.cycles.transmission_bounces=8;S.cycles.transparent_max_bounces=4;S.cycles.use_adaptive_sampling=True
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=EXP
S.render.filepath=OUT;bpy.ops.render.render(write_still=True)
