W_=float(A.get('w',900));which=A['it']
s=bpy.data.lights.new('sun','SUN');s.energy=4.6;s.angle=.035;s.color=(1,.86,.66);so=bpy.data.objects.new('sun',s);so.rotation_euler=Euler((math.radians(48),0,math.radians(-52)));ROOT.objects.link(so)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=(.62,.78,1,1);bg.inputs[1].default_value=.75
c=bpy.data.cameras.new('c');c.type='ORTHO';c.ortho_scale=6.6;co=bpy.data.objects.new('c',c);el=math.radians(38);tz=.55
co.location=(0,-30*math.cos(el),tz+30*math.sin(el));co.rotation_euler=(math.pi/2-el,0,0);ROOT.objects.link(co);S.camera=co
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.render.film_transparent=True;S.render.image_settings.color_mode='RGBA'
S.cycles.samples=SPP;S.cycles.use_denoising=True;S.cycles.max_bounces=10;S.cycles.transmission_bounces=8;S.cycles.use_adaptive_sampling=True
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=.35
R0=2.35
def rr(th):return R0*(1+.085*np.sin(3*th+PH[0])+.055*np.sin(5*th+PH[1])+.05*np.sin(2*th+PH[2]))
def bz(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float);t=np.hypot(x,y*1.0)/rr(np.arctan2(y,x))
    k=sm(1.0,.35,t);return -.03+.34*k+.035*vn(x,y,2.6)*k
def bc(X,Y,z):
    n=vn(X,Y,5,1);q=mixc(C('#F3DDA6')*np.ones(z.shape+(1,)),C('#E3C283'),sm(-.5,.7,n));q=mixc(q,C('#C9A468'),.75*sm(.05,-.0,z));
    gr=sm(.0,.25,vn(X,Y,1.7,9)+.9*sm(.1,1.3,Y)-.62)*sm(.17,.24,z);q=mixc(q,C('#7FB145'),gr);return q
g=np.arange(-3.1,3.1,.022);o=grid('land',g,g,bz,bc,vcmat('land',.95,.45,18))
me=o.data;import bmesh;bm=bmesh.new();bm.from_mesh(me);bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z<=-.012],context='VERTS');bm.to_mesh(me);bm.free()
Z=lambda x,y:float(bz(x,y))
hz=bz
def star(x,y,r,m,a=0):
    b=B();
    for i in range(5):
        t=a+i*1.2566
        for k in range(5):b.ball(r*(.30-.045*k),m,T(math.cos(t)*r*.22*k,math.sin(t)*r*.22*k,.02)@SC(1,1,.6),8)
    b.obj('star',T(x,y,Z(x,y)),0)
def shell(x,y,s,m):
    b=B()
    for i in range(7):t=-.9+i*.3;b.ball(.05*s,m,T(.07*s*math.sin(t)*1.2,.07*s*math.cos(t),.02)@RZ(-t)@SC(.45,1.5,.55),8)
    b.obj('sh',T(x,y,Z(x,y)),0)
rg=random.Random(4)
for i in range(420):
    x,y=rg.uniform(-2,2),rg.uniform(-2,2)
    if Z(x,y)>.19 and float(vn(x,y,1.7,9)+.9*sm(.1,1.3,y))-.62>.05:inst(TF[i%4],T(x,y,Z(x,y))@RZ(i)@SC(1.5))
def flw(P):
    for i,(x,y) in enumerate(P):inst(FL[i%5],T(x,y,Z(x,y))@RZ(i)@SC(1.9))
def rk(x,y,s,m=STONE):
    b=B();b.ball(.2*s,m,n=8);b.v=[tuple(v*(1+.2*math.sin(j*2.3+x)) for v in p) for j,p in enumerate(b.v)];b.sm=[False]*len(b.f);b.obj('rk',T(x,y,Z(x,y)+.03)@SC(1.2,1,.8),0)
if which=='bottle':
    gm=bpy.data.materials.new('glass');gm.use_nodes=True;p=gm.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=rgb('#C2EEE0');p.inputs['Transmission Weight'].default_value=1;p.inputs['Roughness'].default_value=.03;p.inputs['IOR'].default_value=1.25
    CORK=mat('cork','#B9834C',.9,var=.25,scale=14,bump=.5);PAP=mat('pap','#FFF0C6',.85,emit=.32);RIB=mat('rib','#E8472C',.5,emit=.35)
    M=T(.08,.0,.66)@RZ(math.radians(22))@RX(0)@RY(math.radians(62))@SC(1.2)@T(0,0,-1.42)
    out=[(.02,0),(.50,.0),(.60,.07),(.62,.2),(.62,1.45),(.58,1.68),(.42,1.92),(.25,2.1),(.215,2.25),(.215,2.62),(.27,2.64),(.27,2.76),(.215,2.78)]
    inn=[(.165,2.78),(.165,2.2),(.2,2.08),(.37,1.86),(.53,1.64),(.565,1.44),(.565,.2),(.54,.12),(.46,.07),(.02,.07)]
    b=B();b.lathe(out+inn,gm,M,56);b.obj('bot',bev=0)
    b=B();b.cyl(.158,.42,CORK,M@T(0,0,2.55),20,.185);b.obj('cork',bev=.01)
    N=M@T(-.05,0,.22);b=B()  # свёрнутая записка с лентой
    sp=[]
    for k in range(60):a=k*.21;q=.36-.0045*k;sp.append((q*math.cos(a),q*math.sin(a)))
    v=[(x,y,h) for h in(0,1.36) for x,y in sp];b.add(v,[(k,k+1,k+61,k+60) for k in range(59)],PAP,N,True);b.obj('pap',bev=0)
    b=B();b.lathe([(.372,.58),(.385,.6),(.385,.74),(.372,.76)],RIB,N,32);
    b.obj('rib',bev=0)
    star(1.3,-1.15,.36,ORG,.4);shell(-1.35,-1.0,1.7,WHT);shell(-.75,-1.45,1.2,PINK);rk(-1.75,.6,1.1);rk(-1.5,.9,.7,STONEL);flw([(1.1,1.15),(.8,1.3),(-.3,1.4),(-.6,1.25),(1.35,.95)])
elif which=='bazar':
    for (x,y,sc,r) in ((-.62,.55,1.55,.18),(.85,.62,1.35,-.3)):
        n0=len(ROOT.objects);shop(0,0,.0);S_=T(x,y,Z(x,y))@RZ(r)@SC(sc)@T(0,0,-Z(0,0))
        for o in list(ROOT.objects)[n0:]:o.matrix_world=S_@o.matrix_world
    b=B()
    for x,y,m,r in ((-.95,-.72,RED,.2),(-.45,-.95,ORG,-.15),(.35,-.7,YEL,.1),(.95,-.55,GRN,-.25)):crate(b,T(x,y,Z(x,y))@RZ(r)@SC(1.7),m)
    b.obj('crates',bev=.01)
    b=B()
    for sx,sy in((-1.75,.0),(1.75,.15)):
        P=T(sx,sy,Z(sx,sy));b.box(.08,.08,1.5,WOOD,P);lantern(b,P@T(0,0,1.42)@SC(1.7))
    bunting(b,Vector((-1.75,0,Z(-1.75,0)+1.45)),Vector((1.75,.15,Z(1.75,.15)+1.45)),.3,11,.15);b.obj('bunt',bev=0)
    star(1.45,-1.0,.3,ORG,.4);shell(-1.45,-1.05,1.4,WHT);flw([(-1.5,.75),(1.5,.75),(-1.3,1.05),(.1,1.35),(1.3,1.05)])
else:
    M0=pier(.25,-1.45,.0);boat(1.45,-2.15,.45)
    arch(-.35,.05,.0,1.35)
    b=B()
    for sx,sy in((-1.45,-.35),(.95,.1)):
        P=T(sx,sy,Z(sx,sy));b.box(.09,.09,1.15,WOOD,P);b.beam(P@Vector((0,0,1.1)),P@Vector((.3,0,1.1)),.05,WOOD);lantern(b,P@T(.27,0,.72)@SC(2.1))
    b.obj('lamps',bev=.01)
    flw([(-1.5,.2),(-1.3,-.1),(-.2,.1),(.0,.35),(.9,.9),(1.2,.7),(-1.55,.5)]);rk(1.5,.35,1.2);rk(1.75,.1,.7,STONEL);shell(-1.3,-1.15,1.5,WHT)
for o in ROOT.objects:
    if o.name.startswith('pier'):
        for v in o.data.vertices:v.co.z=max(v.co.z,-.02)
S.render.filepath=OUT;bpy.ops.render.render(write_still=True)
