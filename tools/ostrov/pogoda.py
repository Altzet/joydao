# погода для сообщений бота: v=sun|rain|snow|frost|wind — остров с домом в море, камера с горизонтом; небо и осадки кладёт pogoda_nebo.py
V=A['v'];rg=random.Random(5);SNOW={'snow':1,'frost':.5}.get(V,0)
R0=3.75
def rr(th):return R0*(1+.07*np.sin(3*th+PH[0])+.045*np.sin(5*th+PH[1])+.05*np.sin(2*th+PH[2]))
tq=lambda x,y:np.hypot(x,np.asarray(y,float)*1.12)/rr(np.arctan2(np.asarray(y,float)*1.12,x))
def hz(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float);t=tq(x,y)+.012*vn(x,y,2.4,3)
    return -.35*sm(1.0,1.2,t)+.16*sm(1.0,.9,t)+.42*sm(.9,.78,t)+.3*sm(.8,.2,t)+.05*vn(x,y,.9)*sm(.9,.7,t)
Z=lambda x,y:float(hz(x,y))
HX,HY,HR=-1.15,.75,-.12
GX,GY=1.55,-.75
PTH=[[(-.75,-4.6),(-.7,-3.4),(-.95,-2.2),(-1.2,-1.1),(-1.25,.1)],[(-1.0,-1.9),(-.2,-1.5),(.35,-1.0)]]
PALL=np.vstack([dense(p) for p in PTH])
def gcol(X,Y,z):
    n=vn(X,Y,1.6,5);n2=vn(X,Y,5,1);one=np.ones(z.shape+(1,));dry=V=='wind'
    c=mixc(C('#6FA83C')*one,C('#94BF4B' if not dry else '#A9B24A'),sm(-.6,.7,n));c=mixc(c,C('#4F8B36'),.5*sm(.1,.8,n2))
    sand=mixc(C('#F3DDA6')*one,C('#E3C283'),sm(-.5,.7,n2));t=tq(X,Y)+.012*vn(X,Y,2.4,3)
    if V=='rain':sand=sand*.72
    c=mixc(c,sand,sm(.82,.86,t));c=mixc(c,C('#B08D5C'),.7*sm(.95,1.0,t));d=pdist(X,Y)+.05*n2
    return mixc(c,sand*.94,sm(.30,.21,d))
g=np.arange(-4.8,4.8,.028);grid('land',g,g,hz,gcol,vcmat('land',.95,.5,14))
SEA={'sun':('#8FE3D0','#25AEB8','#1286A8'),'rain':('#7FB5B2','#3F8794','#2F6C80'),'snow':('#A6D6DC','#4F9DB4','#3B83A0'),'frost':('#4E86A8','#214F7C','#16375F'),'wind':('#8CCBC6','#3B93A2','#256F88')}[V]
def seac(X,Y,z):
    t=tq(X,Y)+.02*vn(X,Y,1.5,2);c=mixc(C(SEA[0])*np.ones(X.shape+(1,)),C(SEA[1]),sm(1.0,1.35,t));c=mixc(c,C(SEA[2]),sm(1.3,2.6,t))
    for r,wd,k in((1.02,.016,1),(1.11,.010,.75),(1.23,.007,.45)):c=mixc(c,C('#FFFFFF'),(k if V!='frost' else k*.5)*np.exp(-((t+.02*vn(X,Y,3.1,4)-r)/wd)**2)*sm(-.75,.1,vn(X,Y,1.9,r*9)+(1.02>=r)*.9))
    if V=='wind':c=mixc(c,C('#FFFFFF'),.8*sm(.80,.93,vn(X*.55,Y*1.6,1.7,7))*sm(1.3,1.6,t))
    return c
wv={'wind':.05,'rain':.02}.get(V,.012);wm=vcmat('sea',.2 if V!='frost' else .12,.35 if V!='wind' else .6,2.2)
gx=np.concatenate([-np.geomspace(700,14,60),np.arange(-13.9,13.9,.06),np.geomspace(14,700,60)]);gy=np.concatenate([np.arange(-11.5,14,.06),np.geomspace(14.1,850,90)])
wm.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value={'sun':.02,'frost':.2}.get(V,.07)
grid('sea',gx,gy,lambda X,Y:.03+wv*vn(X,Y,2.4)*np.clip(20/(np.abs(Y)+1),0,1),seac,wm)
# камни у берега
def rk(x,y,s,m=STONE):
    b=B();b.ball(.2*s,m,n=8);b.v=[tuple(v*(1+.22*math.sin(j*2.3+x*5)) for v in p) for j,p in enumerate(b.v)];b.sm=[False]*len(b.f);b.obj('rk',T(x,y,Z(x,y)+.03)@SC(1.2,1,.8),0)
for i in range(46):
    a=i*2*math.pi/46+rg.uniform(-.05,.05);k=rg.uniform(.84,1.02);q=float(rr(a))*k;x,y=q*math.cos(a),q*math.sin(a)/1.12
    if y<-1.5 and abs(x+.72)<.75:continue
    if i%3 or y>0:rk(x,y,rg.uniform(.7,1.9),[STONE,STONEL][i%2])
b=B()
for p in PTH:
    for q in dense(p,.1):
        for _ in range(2):
            x,y=q[0]+rg.uniform(-.2,.2),q[1]+rg.uniform(-.2,.2)
            if tq(x,y)<.86:b.ball(rg.uniform(.04,.08),[STONE,STONEL,WHITE][rg.randrange(3)],T(x,y,Z(x,y)+.004)@SC(1.2,1,.5),7)
b.obj('peb',bev=0)
# дом, деревья
house(HX,HY,HR,1.35)
if V=='snow':bench(GX-.1,GY+.1,.12)
else:garden(GX,GY,-.05)
SH=Matrix([[1,0,.52,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]) if V=='wind' else Matrix()
def tr(c,x,y,s):put(c,T(x,y,Z(x,y)-.02)@SH@SC(s));KEEP.append((x,y,.16))
if V in('snow','frost'):
    for x,y,s in((1.35,1.6,1.45),(2.15,1.2,1.1),(.65,2.0,1.15),(-2.75,1.35,1.2),(-3.0,.5,.8),(2.75,.55,.75)):tr(PINE,x,y,s)
else:
    tr(OAK,1.45,1.45,1.35);tr(APP,2.65,.75,1.15);tr(PINE,.5,2.0,1.25);tr(PINE,-2.75,1.35,1.2);tr(OAK2,-3.05,.35,.95)
for x,y,s in((-2.35,-.75,1.3),(-2.75,-1.0,1.0),(.4,.95,1.2),(2.9,-.5,1.1),(-.05,.55,.9),(1.9,.75,1.1)):put(BUSH,T(x,y,Z(x,y))@SC(s))
if V!='snow':
    for i in range(15000 if V!='frost' else 9000):
        x,y=rg.uniform(-3.4,3.4),rg.uniform(-3.1,2.6)
        if float(tq(x,y))<.83 and free(x,y,-.06):inst(TF[i%4],T(x,y,Z(x,y))@(SH if V=='wind' else Matrix())@RZ(i)@SC(rg.uniform(.8,1.3)))
if V in('sun','rain','wind'):
    k=0
    while k<(75 if V=='sun' else 40):
        x,y=rg.uniform(-3.2,3.2),rg.uniform(-2.7,1.6)
        if float(tq(x,y))<.8 and free(x,y,.04):inst(FL[k%5],T(x,y,Z(x,y))@SH@RZ(k)@SC(1.6));k+=1
def puff(x,y,z,s,sd,m,flat=.5):
    r=random.Random(sd);b=B()
    for i in range(54):
        a=r.uniform(-1,1);q=(1-a*a)**.5;b.ball(s*r.uniform(.16,.42)*(.5+.65*q),m,T(x+a*s*1.75,y+r.uniform(-.35,.35)*s,z+r.uniform(0,flat)*s*q),18)
    b.obj('cloud',bev=0)
NOSNOW=set()
if V=='sun':
    CL=mat('cloud','#FFFFFF',1,emit=.45);puff(-1.0,16,7.0,1.25,3,CL);puff(13.6,24,5.6,1.5,4,CL);puff(-14.5,24,6.6,1.7,6,CL)
    boat(4.7,-.2,.35)
    bench(-2.2,-1.75,-.25)
elif V=='rain':
    CL=mat('cloud','#8E9BAA',1,emit=.06);CD=mat('cloudd','#6E7C8E',1,emit=.05)
    puff(2.6,8,6.4,1.9,3,CL);puff(-2.6,10,6.9,2.2,4,CD);puff(8.2,11,6.9,2.2,6,CD);puff(-8.2,13,7.2,2.3,8,CL)
    # зонт в траве
    b=B();n=8;UM=[mat('um1','#E8A33D',.5,trans=.3),mat('um2','#FFF3DA',.5,trans=.3)];prf=[(.001,.5),(.32,.45),(.60,.30),(.80,.06)]
    for s_ in range(n):
        vv=[];m_=6
        for r_,h_ in prf:
            for j in range(m_+1):
                a=(s_+j/m_)*2*math.pi/n;w_=1-.10*math.sin(math.pi*j/m_)*(r_/.8);vv.append((r_*w_*math.cos(a),r_*w_*math.sin(a),h_+.05*math.sin(math.pi*j/m_)*(r_/.8)))
        b.add(vv,[(k*(m_+1)+j,k*(m_+1)+j+1,(k+1)*(m_+1)+j+1,(k+1)*(m_+1)+j) for k in range(3) for j in range(m_)],UM[s_%2],sm=True)
    b.rod((0,0,-.62),(0,0,.6),.02,WOODD);b.ball(.035,RED,T(0,0,.61),8)
    b.obj('umb',T(-2.25,-1.6,Z(-2.25,-1.6)+.62)@RY(-.42)@RX(.30)@SC(1.0),0)
elif V=='snow':
    CL=mat('cloud','#D7E2EC',1,emit=.15);puff(-4.5,12,6.6,1.6,3,CL);puff(4.2,14,7.2,1.7,4,CL);puff(13.5,18,7.2,1.9,6,CL);NOSNOW.add('cloud')
    x,y=-2.15,-1.45;SN=mat('snowm','#F7FBFF',.8,bump=.2);CO=mat('coal','#2B2624',.7);b=B();b.ball(.40,SN,T(0,0,.32),22);b.ball(.29,SN,T(0,0,.86),20);b.ball(.21,SN,T(0,0,1.28),18)
    b.lathe([(.035,0),(.002,.26)],ORG,T(.02,-.18,1.28)@RX(math.pi/2),10)
    for q in(-.075,.075):b.ball(.026,CO,T(q,-.185,1.36),8)
    for i in range(5):a=-.6+i*.3;b.ball(.016,CO,T(.11*math.sin(a),-.195,1.19+.03*abs(a)),6)
    for h_ in(.78,.92):b.ball(.028,CO,T(0,-.285,h_),8)
    b.lathe([(.20,1.05),(.245,1.08),(.245,1.13),(.20,1.16)],RED,n=20);b.box(.1,.045,.34,RED,T(.13,-.24,.76)@RY(.12))
    b.lathe([(.27,1.43),(.27,1.46),(.17,1.47),(.16,1.72),(.01,1.73)],BLUE,n=20)
    for sg in(-1,1):b.rod((sg*.26,0,.92),(sg*.62,-.04,1.14),.018,WOODD);b.rod((sg*.52,-.03,1.08),(sg*.60,-.03,1.24),.012,WOODD)
    b.obj('snowman',T(x,y,Z(x,y))@RZ(.2)@SC(1.05),0)
elif V=='frost':
    # грядки укрыты: дуги и ткань
    FC=mat('cover','#F4F0E4',.85,trans=.25,bump=.2);b=B();M=T(GX,GY,Z(GX,GY))@RZ(-.05)
    for i in range(3):
        X=-.52+i*.52;vv=[];n=12
        for j in range(15):
            Y=-.56+j*.08;k=1+.035*math.sin(j*2.2)
            for q in range(n+1):a=math.pi*q/n;vv.append((X+.235*k*math.cos(a),Y,.03+.50*k*math.sin(a)**.8))
        b.add(vv,[(j*(n+1)+q,j*(n+1)+q+1,(j+1)*(n+1)+q+1,(j+1)*(n+1)+q) for j in range(14) for q in range(n)],FC,M,True)
        for e in(0,14):b.add([vv[e*(n+1)+q] for q in range(n+1)],[tuple(range(n+1))],FC,M)
        for sx in(-1,1):b.ball(.055,STONE,M@T(X+sx*.24,-.58,.03),7)
    b.obj('cover',bev=0)
    x,y=-.35,-2.0;b=B();P=T(x,y,Z(x,y));b.box(.07,.07,1.2,WOODD,P);b.beam(P@Vector((0,0,1.16)),P@Vector((-.28,0,1.16)),.045,WOODD);lantern(b,P@T(-.25,0,.8)@SC(2));b.obj('lamp',bev=.006)
    def pl(x,y,z,e,r=.1):
        l=bpy.data.lights.new('l','POINT');l.energy=e;l.color=(1,.6,.27);l.shadow_soft_size=r;o=bpy.data.objects.new('l',l);o.visible_glossy=False;o.location=(x,y,z);ROOT.objects.link(o)
    pl(x-.25,y-.2,Z(x,y)+.8,38);pl(HX-.1,HY-1.35,1.35,42,.3);pl(HX+1.55,HY-.4,1.35,20,.2)
elif V=='wind':
    CL=mat('cloud','#C3CEDA',1,emit=.12);CD=mat('cloudd','#93A2B3',1,emit=.08)
    for x,y,z,s,sd,m in((-2.6,13,6.7,1.5,3,CD),(5.6,14,7.2,1.6,4,CL),(-10.5,17,6.7,1.8,6,CL),(13.5,20,6.6,1.6,8,CD)):
        puff(0,0,0,s,sd,m,.35);o=ROOT.objects[-1];o.matrix_world=T(x,y,z)@SC(1.5,1,.7)
    # бельё на верёвке, которое сдувает вбок
    b=B();a_,c_=(-3.05,-1.25),(-1.45,-1.75);z0,z1=Z(*a_),Z(*c_)
    for (x,y),z in((a_,z0),(c_,z1)):b.rod((x,y,z-.1),(x,y,z+1.3),.035,WOOD)
    A0,A1=Vector((*a_,z0+1.24)),Vector((*c_,z1+1.24));P=lambda t:A0.lerp(A1,t)+Vector((0,0,-.10*math.sin(math.pi*t)))
    for i in range(16):b.rod(P(i/16),P((i+1)/16),.01,CLOTH,5)
    for t0,t1,L_,col in((.05,.36,.62,mat('lin1','#FFF6E2',.8,trans=.3)),(.40,.63,.50,mat('lin2','#5FA8B8',.8,trans=.3)),(.68,.95,.58,mat('lin3','#E2674A',.8,trans=.3))):
        n=12;vv=[]
        for j in range(n+1):
            s_=j/n
            for i in range(n+1):
                q=P(t0+(t1-t0)*i/n);f=s_**.8;vv.append((q.x+L_*.80*f,q.y-.25*L_*f+.06*math.sin(s_*7+i*.45)*s_,q.z-L_*(.52*s_)+.05*math.sin(s_*6+i*.3)*s_))
        b.add(vv,[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(n) for i in range(n)],col,sm=True)
        for t in(t0+.03,t1-.03):b.box(.02,.03,.07,WOODL,Matrix.Translation(P(t)+Vector((0,0,-.03))))
    b.obj('laundry',bev=0)
    b=B()
    for i in range(70):
        x,y,z=rg.uniform(-4.5,5.5),rg.uniform(-3.2,2.5),rg.uniform(.9,4.0);s_=rg.uniform(.07,.13)
        b.add([(-s_,0,0),(0,-s_*.45,s_*.15),(s_,0,0),(0,s_*.45,s_*.15)],[(0,1,2),(0,2,3)],[L2,L3,ORG,YEL][i%4],T(x,y,z)@Euler((rg.uniform(0,6),rg.uniform(-.6,.6),rg.uniform(-.6,.6))).to_matrix().to_4x4())
    b.obj('fly',bev=0)
# дым из трубы
if V in('snow','frost','rain'):
    SM=mat('smoke','#F3F4F6' if V!='frost' else '#B9C6DC',1,emit=.15,trans=.5);NOSNOW.add('smoke');b=B()
    Q=T(HX,HY,Z(HX,HY))@RZ(HR)@SC(1.35);q=Q@Vector((.42,.24,.86+.98))
    for i in range(34):t=i/33;j=.10*t+.02;b.ball((.06+.13*t)*rg.uniform(.7,1.1),SM,T(q.x+.55*t*t+rg.uniform(-j,j),q.y+rg.uniform(-j,j),q.z+1.2*t+rg.uniform(-j,j)),14)
    b.obj('smoke',bev=0)
# снег и иней: светлым становится всё, что смотрит вверх
if SNOW:
    for m in bpy.data.materials:
        if not m.use_nodes or m.name.startswith('sea') or m.name in NOSNOW|{'glow','snowm','coal','cloud'}:continue
        nt=m.node_tree;n=nt.nodes;l=nt.links;leaf=m.name in('leaf1','leaf2','leaf3','pn1','pn2','gr1','gr2','leafd')
        ge=n.new('ShaderNodeNewGeometry');sx=n.new('ShaderNodeSeparateXYZ');l.new(ge.outputs['Normal'],sx.inputs[0]);mr=n.new('ShaderNodeMapRange');mr.interpolation_type='SMOOTHSTEP'
        tile=m.name=='tile' and V=='snow';mr.inputs['From Min'].default_value=.12 if leaf else -.1 if tile else .4;mr.inputs['From Max'].default_value=.6 if leaf else .22 if tile else .72;mr.inputs['To Max'].default_value=1. if V=='snow' else (.42 if m.name!='tile' else .3);l.new(sx.outputs['Z'],mr.inputs['Value'])
        for nd,inp in[(q,'Base Color') for q in n if q.type=='BSDF_PRINCIPLED']+[(q,'Color') for q in n if q.type=='BSDF_TRANSLUCENT']:
            s_=nd.inputs[inp];mx=n.new('ShaderNodeMix');mx.data_type='RGBA';I=[i for i in mx.inputs if i.type=='RGBA'];O=[o for o in mx.outputs if o.type=='RGBA'][0]
            I[0].default_value=s_.default_value;I[1].default_value=rgb('#F4F8FF' if V=='snow' else '#D5E4F6')
            if s_.links:l.new(s_.links[0].from_socket,I[0])
            l.new(mr.outputs['Result'],mx.inputs[0]);l.new(O,s_)
SUN,WC,EXP={'sun':((48,-48,4.8,(1,.85,.62)),((.62,.8,1,1),.8),.4),'rain':((35,-30,.9,(.85,.92,1)),((.58,.68,.8,1),.95),.35),'snow':((62,-55,2.3,(1,.85,.68)),((.56,.72,1,1),.7),.0),
 'frost':((52,48,1.15,(.6,.72,1)),((.2,.28,.6,1),.75),.75),'wind':((50,-50,2.6,(1,.9,.74)),((.6,.7,.86,1),.85),.3)}[V]
s=bpy.data.lights.new('sun','SUN');s.energy=SUN[2];s.angle=.05 if V not in('rain',) else .8;s.color=SUN[3];so=bpy.data.objects.new('sun',s);so.rotation_euler=Euler((math.radians(SUN[0]),0,math.radians(SUN[1])));ROOT.objects.link(so)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=WC[0];bg.inputs[1].default_value=WC[1]
c=bpy.data.cameras.new('c');c.sensor_width=36;c.lens=36/(2*math.tan(math.radians(25.5)));c.clip_end=2000;co=bpy.data.objects.new('c',c)
co.location=(.1,-12.0,3.8);d=Vector((.1,0,2.12))-co.location;co.rotation_euler=d.to_track_quat('-Z','Y').to_euler();ROOT.objects.link(co);S.camera=co
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.render.film_transparent=True;S.render.image_settings.color_mode='RGBA'
S.cycles.samples=SPP;S.cycles.use_denoising=True;S.cycles.max_bounces=5;S.cycles.transparent_max_bounces=4;S.cycles.use_adaptive_sampling=True
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=EXP
S.render.filepath=OUT;bpy.ops.render.render(write_still=True)
