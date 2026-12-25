# виды сада: v=meadow|island|dusk|plan, p=bg (пустой фон) | spr (все растения одним кадром) | br (мост острова)
V=A['v'];PT=A.get('p','bg');rg=random.Random(11)
DEL1=mat('del1','#4F7FE0',.55,obj=.12);DEL2=mat('del2','#7FA6F2',.55);CRE=mat('cre','#FFE3B0',.6);COR=mat('cor','#F4766A',.6,obj=.12);LEAF=mat('lf','#A6E05A',.55,emit=.12);PAD=mat('pad','#3F9A4E',.5);WAT=mat('water','#3FA6BC' if V!='dusk' else '#2F6C93',.05)
SPR=[]
ELS={'meadow':20,'dusk':20,'island':27,'plan':66}
# места растений в кадре спрайтов: мелкие рядом, деревья выше
_e=math.sin(math.radians(ELS[V]));SPOTS=[(-11+2*k,-1.9/_e) for k in range(11)]+[(x,.1/_e) for x in(-11.4,-9.2,-6.6,-3.4,.6,5.6)]
# ---- предметы сада ----
def bloomy(x,y,i,s=1.0):
    b=B();r=random.Random(i*7+2);C_=[PINK,COR,CRE,PINK,WHT][i%5]
    for k in range(18):a=k*2.4;q=.055*math.sqrt(k);b.ball(r.uniform(.06,.09),[L1,L2,L3][k%3],T(q*math.cos(a),q*math.sin(a),.05+.04*(k%3))@SC(1.2,1.0,.8),7)
    for k in range(6):
        a=k*1.047+i;q=.2 if k<5 else .02;h=.36+.09*(k%2)+(.08 if k==5 else 0);p=(q*math.cos(a),q*math.sin(a),h);b.rod((p[0]*.3,p[1]*.3,.05),p,.014,GRN,5)
        tl=RX(.75 if V!='plan' else .1)
        for m in range(6):t=m*1.047;b.ball(.062,C_,T(*p)@tl@T(.078*math.cos(t),.078*math.sin(t),0)@SC(1,1,.5),8)
        b.ball(.046,YEL if C_ is not CRE else ORG,T(*p)@tl@T(0,0,.03),8)
    b.obj('posy',T(x,y,Z(x,y))@SC(s),0)
def spike(x,y,i,s=1.0):
    b=B();r=random.Random(i*5+1)
    for k in range(12):a=k*2.4;q=.05*math.sqrt(k);b.ball(r.uniform(.05,.08),[L1,L2,GRN][k%3],T(q*math.cos(a),q*math.sin(a),.05+.03*(k%3))@SC(1.2,1.0,.8),7)
    for k in range(4):
        a=k*1.57+i;px,py=.11*math.cos(a),.11*math.sin(a);H_=.62+.12*(k%2);b.rod((px*.4,py*.4,.03),(px,py,H_),.013,GRN,5)
        for j in range(15):
            t=j/14;w=.066*(1-t*.75);q=j*2.4;b.ball(.042*(1-.5*t),DEL2 if (j+k)%3==0 else DEL1,T(px+w*math.cos(q),py+w*math.sin(q),H_*(.42+.62*t)),7)
    b.obj('spike',T(x,y,Z(x,y))@SC(s),0)
SOI2=mat('soil2','#7A5234',.95,var=.25,scale=9,bump=.7)
def sprout(x,y,i,s=1.0):
    SPR.append((x,y));b=B();b.lathe([(.24,-.03),(.21,.03),(.13,.085),(.02,.10)],SOI2,n=16)
    for k in range(9):a=k*.7+i;b.ball(.028,SOI2,T(.21*math.cos(a),.21*math.sin(a),.02),6)
    b.rod((0,0,.05),(.01,0,.27),.017,LEAF,6)
    for sg in(-1,1):b.ball(.085,LEAF,T(.01+sg*.085,-.01,.30)@RY(-sg*.45)@SC(1.15,.6,.24),10)
    b.obj('sprout',T(x,y,Z(x,y))@RZ(i*.4-.4)@SC(s*1.5),0)
def goal(x,y,lv,s=1.0):
    M=T(x,y,Z(x,y)-.02)
    if lv==1:
        sprout(x,y,1,1.35*s)
    elif lv==2:put(OAK2,M@SC(.42*s,.42*s,.5*s))
    elif lv==3:put(OAK2,M@SC(.78*s))
    elif lv==4:put(OAK,M@SC(1.08*s))
    else:golden(x,y,1.0*s)
def pond(x,y,rx,ry,n,done,ze=None):
    z=Z(x,y) if ze is None else ze;b=B();k=56
    b.add([(rx*math.cos(i*6.2832/k),ry*math.sin(i*6.2832/k),0) for i in range(k)],[tuple(range(k))],WAT);b.obj('water',T(x,y,z+.05),0)
    b=B();q=int((rx+ry)*13)
    for i in range(q):
        a=i*6.2832/q;s=rg.uniform(.07,.13);b.ball(s,[STONE,STONEL][i%2],T((rx+.03)*math.cos(a),(ry+.03)*math.sin(a),.04)@RZ(a)@SC(1,1.25,.75),8)
    b.obj('rim',T(x,y,z),0)
    b=B()
    for i in range(n):
        a=i/n*6.2832+.5;u=.62 if n>2 else .3;px,py=rx*u*math.cos(a),ry*u*math.sin(a);s=.17
        v=[(0,0,0)]+[(s*math.cos(.25+t*5.8/13),s*math.sin(.25+t*5.8/13),.008) for t in range(14)];b.add(v,[(0,j,j+1) for j in range(1,14)],PAD,T(px,py,.066)@RZ(i))
        if i<done:
            for l,(m,rr_,up) in enumerate(((8,.085,.05),(7,.055,.085))):
                for j in range(m):t=j*6.2832/m+l*.4;b.ball(.052,PINK if l==0 else WHT,T(px+rr_*math.cos(t),py+rr_*math.sin(t),.07+up)@RZ(t)@RY(-.7)@SC(1.2,.62,.35),8)
            b.ball(.035,YEL,T(px,py,.17),8)
        else:b.ball(.05,PINK,T(px,py,.12)@SC(.75,.75,1.4),8)
    b.v and b.obj('lily',T(x,y,z),0)
def fence(P,h=.42):
    b=B()
    for i,(x,y) in enumerate(P):
        b.box(.07,.07,h,WHITE if V!='dusk' else WOODL,T(x,y,Z(x,y)-.03));b.lathe([(.05,0),(.001,.07)],WHITE if V!='dusk' else WOODL,T(x,y,Z(x,y)+h-.03),4)
        if i:
            a=P[i-1]
            for q in(.14,.29):b.beam((a[0],a[1],Z(*a)+q),(x,y,Z(x,y)+q),.035,WHITE if V!='dusk' else WOODL,.055)
    b.obj('fence',bev=.006)
def lamp(x,y,h=1.15,e=30):
    b=B();P=T(x,y,Z(x,y));b.box(.07,.07,h,WOODD,P);b.beam(P@Vector((0,0,h-.04)),P@Vector((.26,0,h-.04)),.045,WOODD);lantern(b,P@T(.22,0,h-.36)@SC(1.9),mat('gl2','#FFC258',.4,emit=.9) if V=='dusk' else GLOW);b.obj('lamp',bev=.006)
    if V=='dusk':
        l=bpy.data.lights.new('l','POINT');l.energy=e;l.color=(1,.62,.28);l.shadow_soft_size=.12;o=bpy.data.objects.new('l',l);o.visible_glossy=False;o.location=(x+.22,y-.16,Z(x,y)+h-.3);ROOT.objects.link(o)
def grass(n,box,ok,s0=1.0):
    k=0
    for i in range(n):
        x,y=rg.uniform(box[0],box[1]),rg.uniform(box[2],box[3])
        if ok(x,y) and all((x-a)**2+(y-c_)**2*(1.0 if y>c_ else .55)>.1 for a,c_ in SPR):inst(TF[i%4],T(x,y,Z(x,y))@RZ(i)@SC(s0*rg.uniform(.8,1.25)));k+=1
def wild(P):
    for i,(x,y) in enumerate(P):inst(FL[i%5],T(x,y,Z(x,y))@RZ(i)@SC(1.1))
def setpath(P):
    global PALL
    PALL=np.vstack([dense(p) for p in P])
def pebbles(P,w=.2):
    b=B()
    for p in P:
        for q in dense(p,.1):
            for _ in range(2):x,y=q[0]+rg.uniform(-w,w),q[1]+rg.uniform(-w,w);b.ball(rg.uniform(.04,.075),[STONE,STONEL,WHITE][rg.randrange(3)],T(x,y,Z(x,y)+.005)@SC(1.2,1,.5),7)
    b.obj('peb',bev=0)
pdist0=lambda x,y:float(pdist(np.array([[x]]),np.array([[y]]))[0,0])
ground=lambda X,Y:mixc(mixc(C('#6FA83C')*np.ones(X.shape+(1,)),C('#94BF4B'),sm(-.6,.7,vn(X,Y,1.6,5))),C('#4F8B36'),.5*sm(.1,.8,vn(X,Y,5,1)))
sandc=lambda X,Y:mixc(C('#E2C994')*np.ones(X.shape+(1,)),C('#C5A36E'),sm(-.5,.6,vn(X,Y,5,1)))
EL,OS,TX,TY,TZ=38,9,0,0,0;SUN=(48,-52,4.6,(1,.86,.66));WC=((.62,.78,1,1),.75);EXP=.35
if PT=='spr':
    # все растения стоят на прозрачной земле, которая ловит тень; камера без перспективы — кадр режет sad_list.py
    hz=lambda x,y:np.zeros(np.shape(x))
    b=B();b.add([(-40,-40,0),(40,-40,0),(40,40,0),(-40,40,0)],[(0,1,2,3)],mat('cat','#5E9A3C'));b.obj('land',bev=0).is_shadow_catcher=True
    def lilies(x,y,done):
        z=.0;b=B();s_=.17;v=[(0,0,0)]+[(s_*math.cos(.25+t*5.8/13),s_*math.sin(.25+t*5.8/13),.008) for t in range(14)];b.add(v,[(0,j,j+1) for j in range(1,14)],PAD,T(0,0,.01))
        if done:
            for l,(m,rr_,up) in enumerate(((8,.085,.05),(7,.055,.085))):
                for j in range(m):t=j*6.2832/m+l*.4;b.ball(.052,PINK if l==0 else WHT,T(rr_*math.cos(t),rr_*math.sin(t),.02+up)@RZ(t)@RY(-.7)@SC(1.2,.62,.35),8)
            b.ball(.035,YEL,T(0,0,.12),8)
        else:b.ball(.05,PINK,T(0,0,.07)@SC(.75,.75,1.4),8)
        b.obj('lily',T(x,y,z)@SC(1.15),0)
    def mound(x,y):
        b=B();b.lathe([(.26,-.03),(.23,.03),(.14,.085),(.02,.10)],SOI2,n=16)
        for k in range(9):a=k*.7;b.ball(.03,SOI2,T(.22*math.cos(a),.22*math.sin(a),.02),6)
        b.obj('mound',T(x,y,0)@SC(1.6),0)
    SM=[lambda x,y:bloomy(x,y,0),lambda x,y:bloomy(x,y,1),lambda x,y:bloomy(x,y,2),lambda x,y:bloomy(x,y,4),lambda x,y:spike(x,y,0),lambda x,y:spike(x,y,1),lambda x,y:sprout(x,y,0),lambda x,y:sprout(x,y,1),lambda x,y:sprout(x,y,2),lambda x,y:lilies(x,y,1),lambda x,y:lilies(x,y,0)]
    for k,f in enumerate(SM):f(*SPOTS[k])
    TREES=[mound]+[lambda x,y,l=l:goal(x,y,l) for l in range(1,6)]
    for k,f in enumerate(TREES):f(*SPOTS[len(SM)+k])
elif V in('meadow','dusk'):
    PTH=[[(.1,-5.2),(.35,-3.6),(-.15,-2.1),(.55,-.5),(.35,1.2),(.9,2.6)]] if V=='meadow' else [[(-1.1,-5.2),(-.5,-3.6),(.5,-2.2),(.3,-.7),(-.5,.8),(-.2,2.5)]]
    setpath(PTH);PO=(-2.75,-1.55,1.15,.92) if V=='meadow' else (2.65,-1.75,1.2,.92)
    def hz(x,y):
        x=np.asarray(x,float);y=np.asarray(y,float)
        z=.07*vn(x,y,.7)+.55*sm(3.6,6.6,y)*(1+.75*np.sin(x*.6+(.9 if V=='meadow' else 2.9)))-3.4*sm(6.8,9.6,y)+(1.75+.55*np.sin(x*.5+(2.4 if V=='meadow' else .4))+.18*np.sin(x*1.7))*sm(9.8,13,y)-6*sm(13.4,16,y)
        k=sm(1.5,1.02,np.hypot((x-PO[0])/PO[2],(y-PO[1])/PO[3]));return z*(1-k)
    def col(X,Y,z):
        q=ground(X,Y);d=pdist(X,Y)+.05*vn(X,Y,5,1);q=mixc(q,sandc(X,Y),sm(.36,.26,d));far=sm(8,11,Y);return mixc(q,C('#7FB0A8' if V=='meadow' else '#4A5F86'),.8*far)
    grid('land',np.arange(-8,8,.04),np.arange(-6,16,.04),hz,col,vcmat('land',.95,.5,14))
    ok0=lambda x,y,m=0:pdist0(x,y)>.33+m and math.hypot((x-PO[0])/(PO[2]+.1+m),(y-PO[1])/(PO[3]+.1+m))>1
    pebbles(PTH)
    pond(*PO,0,0,.0)
    fence([(x,3.45+.1*math.sin(x*1.3)) for x in np.arange(-6,6.1,.42)])
    for i,(x,y,s) in enumerate([(-4.6,6.2,1.2),(-4.0,6.5,1.0),(-3.3,6.3,.85),(.9,6.4,.8),(1.4,6.6,.95),(4.3,6.0,1.1),(5.0,6.3,1.3),(3.6,6.5,.8)]):put(PINE,T(x,y,Z(x,y))@SC(s*.7))
    for x,y in[(-4.9,3.2),(-2.7,3.75),(.2,3.8),(3.0,3.8),(5.0,3.1),(-1.2,4.4),(1.8,4.6),(4.3,4.7),(-3.8,4.8)]:put(BUSH,T(x,y,Z(x,y))@SC(1.5))
    if V=='dusk':
        for x,y in((-1.45,1.75),(1.55,.95),(-1.75,-2.6),(4.15,-.1)):lamp(x,y,1.3,48)
    grass(26000,(-5.2,5.2,-5.2,4.6),lambda x,y:ok0(x,y,-.05));grass(5000,(-6.5,6.5,4.4,7.6),lambda x,y:True,1.4)
    wild([p for p in((rg.uniform(-4.8,4.8),rg.uniform(-4.6,3.2)) for _ in range(90)) if ok0(*p)])
    EL,OS,TX,TY,TZ=(20,9.5,0,0,1.55)
    if V=='dusk':SUN=(58,-60,1.0,(.62,.7,1));WC=((.3,.33,.62,1),.95);EXP=.75
if PT!='spr' and V=='island':
    CXY=(0,0);R0=3.55
    rr=lambda th:R0*(1+.06*np.sin(3*th+1)+.04*np.sin(5*th+2.2))
    PTH=[[(3.6,-.35),(2.5,-.55),(1.2,-1.0),(-.1,-.35),(-.7,.9)]];setpath(PTH);PO=(-1.75,-.75,.92,.68)
    def hz(x,y):
        x=np.asarray(x,float);y=np.asarray(y,float)*1.25;t=np.hypot(x,y)/rr(np.arctan2(y,x));z=.22*sm(1,.55,t)+.05*vn(x,y,.9)*sm(1,.8,t)-.18*sm(.93,1.0,t)
        k=sm(1.5,1.02,np.hypot((x-PO[0])/PO[2],(y/1.25-PO[1])/PO[3]));return z*(1-k)+.17*k
    # верх
    tv=lambda x,y:float(np.hypot(x,y*1.25)/rr(np.arctan2(y*1.25,x)))
    def col(X,Y,z):
        d=pdist(X,Y)+.05*vn(X,Y,5,1);return mixc(ground(X,Y),sandc(X,Y),sm(.3,.21,d))
    o=grid('land',np.arange(-4.2,4.2,.035),np.arange(-3.4,3.4,.035),hz,col,vcmat('land',.95,.5,14))
    import bmesh;bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if tv(v.co.x,v.co.y)>1.0],context='VERTS');bm.to_mesh(o.data);bm.free()
    # каменный низ
    n=150;m=46;vv=[];cc=[]
    for j in range(m):
        u=j/(m-1);r=(1-u)**.62*(1-.12*math.sin(u*9))
        for i in range(n):
            th=i*2*math.pi/n;q=r*float(rr(th))*(1.0);x,y=q*math.cos(th),q*math.sin(th)/1.25;zz=-.12-3.0*u-.0;f=.34*float(vn(x*1.3+zz,y*1.3-zz*1.4,2.1,3))*min(1,u*7);k=1+f*.55
            vv.append((x*k,y*k,zz+f*.35))
            a=.5+.5*float(vn(x+zz*.6,y-zz*.8,3.2,2))+.0;c0=C('#7A5B40')*(1-a)+C('#B08D66')*a
            if u<.09:c0=C('#6B4A30')
            cc.append(tuple(c0)+(1,))
    f=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m-1) for i in range(n)]
    me=bpy.data.meshes.new('rock');me.from_pydata(vv,[],f);me.update();ca=me.color_attributes.new('Col','FLOAT_COLOR','POINT');ca.data.foreach_set('color',np.array(cc,np.float32).ravel());me.materials.append(vcmat('rock',.95,.9,6))
    ob=bpy.data.objects.new('rock',me);ROOT.objects.link(ob);dm=ob.modifiers.new('d','DECIMATE');dm.ratio=.16
    b=B()
    for i in range(64):   # камни по краю
        a=i*2*math.pi/64;q=float(rr(a))*rg.uniform(.95,1.0);x,y=q*math.cos(a),q*math.sin(a)/1.25
        if abs(y+.35)<.35 and x>2:continue
        b.ball(rg.uniform(.12,.24),STONE if i%3 else STONEL,T(x,y,-.1)@RZ(i)@SC(1.2,1,.9),7)
    b.sm=[False]*len(b.f);b.obj('edge',bev=0)
    for i in range(30):   # зелень свисает
        a=math.pi+i*math.pi/29;q=float(rr(a))*.985;put(BUSH,T(q*math.cos(a),q*math.sin(a)/1.25,-.2)@SC(rg.uniform(.45,.95)))
    pebbles([[(3.3,-.4),(2.5,-.55),(1.2,-1.0),(-.1,-.35),(-.7,.9)]],.16);pond(*PO,0,0,.17)
    KZ=lambda x,y,m=0:tv(x,y)<.88 and pdist0(x,y)>.28+m and math.hypot((x-PO[0])/(PO[2]+.08+m),(y-PO[1])/(PO[3]+.08+m))>1
    grass(24000,(-3.6,3.6,-2.9,2.9),lambda x,y:tv(x,y)<.97 and KZ(x*.9,y*.9,-.06) and pdist0(x,y)>.24,.85)
    wild([p for p in((rg.uniform(-3.3,3.3),rg.uniform(-2.6,2.6)) for _ in range(90)) if KZ(*p)])
    if PT=='br':
        for o in list(ROOT.objects):o.is_holdout=True
    # мост к другу: доска за общее дело, 4 сделано из 6
    b=B();X0,X1=3.4,6.3;ZB=lambda t:.14-.55*math.sin(math.pi*min(1,t*.5+.0))*.6*(t)+.0
    for i in range(17):
        t=(i+.5)/17;x=X0+(X1-X0)*t;b.box(.135,.62,.05,WOODL if i%4 else WOOD,T(x,-.4,ZB(t)))
    for sy in(-1,1):
        for i in range(5):t=i/4;x=X0+(X1-X0)*t;b.box(.06,.06,.5,WOOD,T(x,-.4+sy*.32,ZB(t)))
        for i in range(16):
            a,c_=i/16,(i+1)/16;g_=lambda t:.46-.1*math.sin(math.pi*((t*4)%1 if t<1 else 0));b.rod((X0+(X1-X0)*a,-.4+sy*.32,ZB(a)+g_(a)),(X0+(X1-X0)*c_,-.4+sy*.32,ZB(c_)+g_(c_)),.016,THATCH,6)
    b.obj('br',bev=.006)
    if PT=='bg':
        for o in list(ROOT.objects):
            if o.name.startswith('br'):bpy.data.objects.remove(o)
    CL=mat('cloud','#FFFFFF',1,emit=.42)
    def cloud(x,y,z,s,sd):
        r=random.Random(sd);b=B()
        for i in range(60):
            a=r.uniform(-1,1);q=(1-a*a)**.5;b.ball(s*r.uniform(.16,.42)*(.5+.65*q),CL,T(x+a*s*1.7,y+r.uniform(-.35,.35)*s,z+r.uniform(0,.5)*s*q),18)
        b.obj('cloud',bev=0)
    if PT=='bg':
        cloud(-3.9,-2.2,-2.35,1.15,1);cloud(3.7,-2.4,-2.6,1.25,2);cloud(.4,-3.0,-3.05,.95,5);cloud(-4.4,4.5,1.5,.62,3);cloud(3.9,5,2.0,.7,4);cloud(5.4,.6,-1.0,.62,6);cloud(-5.2,1.5,-.9,.6,7)
    EL,OS,TX,TY,TZ=(27,9.2,.15,0,-.3);SUN=(50,-48,4.4,(1,.83,.64));WC=((.72,.8,1,1),.85)
if PT!='spr' and V=='plan':
    PTH=[[(0,-4.5),(0,0),(0,4.5)],[(-6,0),(0,0),(6,0)]];setpath(PTH)
    hz=lambda x,y:.02*vn(x,y,.8)
    Bx=[(-2.32,1.5),(2.32,1.5),(-2.32,-1.55),(2.32,-1.55)];BW,BH=3.95,2.42
    def col(X,Y,z):
        q=ground(X,Y);d=pdist(X,Y)+.04*vn(X,Y,5,1);return mixc(q,sandc(X,Y),sm(.3,.22,d))
    grid('land',np.arange(-6,6,.035),np.arange(-5,5,.035),hz,col,vcmat('land',.95,.5,14));pebbles(PTH,.17)
    SOB=mat('soilb','#6A452B',.95,var=.3,scale=6,bump=1)
    b=B()
    for i,(x,y) in enumerate(Bx):
        for sy in(-1,1):b.box(BW+.1,.1,.24,WOODL,T(x,y+sy*BH/2,0))
        for sx in(-1,1):b.box(.1,BH+.1,.24,WOODL,T(x+sx*BW/2,y,0))
        for sx in(-1,1):
            for sy in(-1,1):b.box(.17,.17,.32,WOOD,T(x+sx*BW/2,y+sy*BH/2,0))
        if i in(1,3):b.box(BW-.08,BH-.08,.12,SOB,T(x,y,0))
    b.obj('beds',bev=.012)
    inb=lambda x,y,i,m=.1:abs(x-Bx[i][0])<BW/2-m and abs(y-Bx[i][1])<BH/2-m
    pond(Bx[2][0]-.15,Bx[2][1]+.12,1.45,.78,0,0,.02)
    bench(Bx[2][0]+1.45,Bx[2][1]+.75,-.5)
    house(Bx[3][0]+1.15,Bx[3][1]+.3,-.0,.68)
    lawn=lambda x,y:pdist0(x,y)>.27 and not inb(x,y,1,-.12) and not inb(x,y,3,-.12) and math.hypot((x-Bx[2][0]+.15)/1.5,(y-Bx[2][1]-.12)/.84)>1 and not any(abs(abs(x-a)-BW/2)<.09 and abs(y-c_)<BH/2+.1 or abs(abs(y-c_)-BH/2)<.09 and abs(x-a)<BW/2+.1 for a,c_ in Bx)
    hz0=lambda x,y:.02*vn(x,y,.8);hz=hz0;grass(26000,(-5.2,5.2,-3.8,3.8),lawn)
    EL,OS,TX,TY,TZ=(66,9.5,0,0,0);SUN=(42,-50,4.4,(1,.87,.68))
if PT=='spr':
    if V=='island':EL,SUN,WC=27,(50,-48,4.4,(1,.83,.64)),((.72,.8,1,1),.85)
    elif V=='plan':EL,SUN=66,(42,-50,4.4,(1,.87,.68))
    else:EL=20
    if V=='dusk':SUN=(58,-60,1.0,(.62,.7,1));WC=((.3,.33,.62,1),.95);EXP=.75
    OS,TX,TY,TZ=24,0,0,0
s=bpy.data.lights.new('sun','SUN');s.energy=SUN[2];s.angle=.035;s.color=SUN[3];so=bpy.data.objects.new('sun',s);so.rotation_euler=Euler((math.radians(SUN[0]),0,math.radians(SUN[1])));ROOT.objects.link(so)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=WC[0];bg.inputs[1].default_value=WC[1]
c=bpy.data.cameras.new('c');c.type='ORTHO';c.ortho_scale=OS;c.clip_end=200;co=bpy.data.objects.new('c',c);el=math.radians(EL)
co.location=(TX,TY-30*math.cos(el),TZ+30*math.sin(el));co.rotation_euler=(math.pi/2-el,0,0);ROOT.objects.link(co);S.camera=co
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.render.film_transparent=True;S.render.image_settings.color_mode='RGBA'
S.cycles.samples=SPP;S.cycles.use_denoising=True;S.cycles.max_bounces=5;S.cycles.transparent_max_bounces=4;S.cycles.use_adaptive_sampling=True
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=EXP
S.render.filepath=OUT;bpy.ops.render.render(write_still=True)
