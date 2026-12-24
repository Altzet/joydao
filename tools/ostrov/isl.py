import bpy,sys,math,random,numpy as np
from mathutils import Matrix,Vector,Euler,noise
A=dict(a.split('=') for a in sys.argv[1:])
STAGE=A.get('stage','3');W=int(A.get('w',800));H=int(A.get('h',620));SPP=int(A.get('spp',32));OUT=A.get('out','/tmp/m/o.png');MODE=A.get('mode','scene')
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
try:
    S.render.engine='CYCLES'
except Exception:
    import addon_utils;addon_utils.enable('cycles',default_set=True);S.render.engine='CYCLES'
R=random.Random(7);NR=np.random.default_rng(7)
T=lambda x=0,y=0,z=0:Matrix.Translation((x,y,z))
def RX(a):return Matrix.Rotation(a,4,'X')
def RY(a):return Matrix.Rotation(a,4,'Y')
def RZ(a):return Matrix.Rotation(a,4,'Z')
def SC(x,y=None,z=None):
    y=x if y is None else y;z=x if z is None else z;return Matrix.Diagonal((x,y,z,1))
def rgb(h):
    h=h.lstrip('#');c=[int(h[i:i+2],16)/255 for i in(0,2,4)]
    return tuple(((v+.055)/1.055)**2.4 if v>.04045 else v/12.92 for v in c)+(1,)
MS={}
def mat(name,col,rough=.75,emit=0,var=.0,scale=6,bump=0,trans=0,col2=None,obj=0):
    if name in MS:return MS[name]
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n['Principled BSDF']
    p.inputs['Base Color'].default_value=rgb(col);p.inputs['Roughness'].default_value=rough
    if emit:p.inputs['Emission Color'].default_value=rgb(col);p.inputs['Emission Strength'].default_value=emit
    tc=n.new('ShaderNodeTexCoord')
    src=None
    if var or col2:
        nz=n.new('ShaderNodeTexNoise');nz.inputs['Scale'].default_value=scale;nz.inputs['Detail'].default_value=4;l.new(tc.outputs['Object'],nz.inputs['Vector'])
        cr=n.new('ShaderNodeValToRGB');cr.color_ramp.elements[0].position=.32;cr.color_ramp.elements[1].position=.68
        a=rgb(col);b=rgb(col2) if col2 else tuple(min(1,c*(1+var)) for c in a[:3])+(1,)
        cr.color_ramp.elements[0].color=a if col2 else tuple(c*(1-var) for c in a[:3])+(1,);cr.color_ramp.elements[1].color=b
        l.new(nz.outputs['Fac'],cr.inputs['Fac']);src=cr.outputs['Color']
    if obj:
        oi=n.new('ShaderNodeObjectInfo');hs=n.new('ShaderNodeHueSaturation');mr=n.new('ShaderNodeMapRange')
        mr.inputs['To Min'].default_value=1-obj;mr.inputs['To Max'].default_value=1+obj;l.new(oi.outputs['Random'],mr.inputs['Value']);l.new(mr.outputs['Result'],hs.inputs['Value'])
        mh=n.new('ShaderNodeMapRange');mh.inputs['To Min'].default_value=.5-obj*.12;mh.inputs['To Max'].default_value=.5+obj*.12;l.new(oi.outputs['Random'],mh.inputs['Value']);l.new(mh.outputs['Result'],hs.inputs['Hue'])
        hs.inputs['Color'].default_value=rgb(col)
        if src:l.new(src,hs.inputs['Color'])
        src=hs.outputs['Color']
    if src:l.new(src,p.inputs['Base Color'])
    if bump:
        nb=n.new('ShaderNodeTexNoise');nb.inputs['Scale'].default_value=scale*3;l.new(tc.outputs['Object'],nb.inputs['Vector'])
        bp=n.new('ShaderNodeBump');bp.inputs['Strength'].default_value=bump;bp.inputs['Distance'].default_value=.05;l.new(nb.outputs['Fac'],bp.inputs['Height']);l.new(bp.outputs['Normal'],p.inputs['Normal'])
    if trans:
        tr=n.new('ShaderNodeBsdfTranslucent');mx=n.new('ShaderNodeMixShader');mx.inputs['Fac'].default_value=trans
        if src:l.new(src,tr.inputs['Color'])
        else:tr.inputs['Color'].default_value=rgb(col)
        l.new(p.outputs['BSDF'],mx.inputs[1]);l.new(tr.outputs['BSDF'],mx.inputs[2]);l.new(mx.outputs['Shader'],n['Material Output'].inputs['Surface'])
    MS[name]=m;return m
WOOD=mat('wood','#8A5A34',.8,var=.25,scale=9,bump=.3);WOODL=mat('woodl','#B98350',.75,var=.2,scale=9,bump=.25);WOODD=mat('woodd','#5B3A22',.85,var=.2,scale=8)
PLAST=mat('plast','#F6E7C8',.9,var=.06,scale=5,bump=.15);STONE=mat('stone','#A79C8C',.9,var=.2,scale=5,bump=.5);STONEL=mat('stonel','#CFC4AE',.9,var=.12,scale=5,bump=.4)
TILE=mat('tile','#C4512F',.65,var=.12,scale=3,obj=.22);THATCH=mat('thatch','#C79A4E',.95,var=.25,scale=14,bump=.6)
GLOW=mat('glow','#FFC765',.4,emit=5);WHITE=mat('white','#FBF3E2',.6);RED=mat('red','#CF4327',.55);REDL=mat('redl','#E4633E',.6)
BLUE=mat('blue','#2F7F93',.6);YEL=mat('yel','#F1B73B',.6);GRN=mat('grn','#4F8F45',.7);IRON=mat('iron','#3A3532',.5);CLOTH=mat('cloth','#FFF6E2',.8);SOIL=mat('soil','#5D3E28',.95,var=.2,scale=8,bump=.6)
PINK=mat('pink','#E76B95',.6,obj=.15);LIL=mat('lil','#9A78D0',.6,obj=.15);WHT=mat('wht','#FFFBEF',.6);ORG=mat('org','#F08A34',.5);FIRE=mat('fire','#FF7A1E',.5,emit=9);FIREY=mat('firey','#FFD04A',.5,emit=14)
COL=bpy.data.collections;ROOT=S.collection
class B:
    def __init__(s):s.v=[];s.f=[];s.m=[];s.sm=[];s.ml=[]
    def _m(s,m):
        if m not in s.ml:s.ml.append(m)
        return s.ml.index(m)
    def add(s,v,f,m,M=Matrix(),sm=False):
        o=len(s.v);s.v+=[tuple(M@Vector(p)) for p in v];s.f+=[tuple(i+o for i in q) for q in f];s.m+=[s._m(m)]*len(f);s.sm+=[sm]*len(f)
    def box(s,x,y,z,m,M=Matrix()):  # центр по xy, низ z=0
        a,b=x/2,y/2;s.add([(-a,-b,0),(a,-b,0),(a,b,0),(-a,b,0),(-a,-b,z),(a,-b,z),(a,b,z),(-a,b,z)],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,M)
    def lathe(s,pr,m,M=Matrix(),n=24,sm=True,cap=True,ms=None):
        v=[];f=[]
        for r,z in pr:v+=[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z) for i in range(n)]
        for k in range(len(pr)-1):
            g=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for i in range(n)]
            if ms:s.add(v,[],m,M);o=len(s.v)-len(v);s.f+=[tuple(j+o for j in q) for q in g];s.m+=[s._m(ms[k%len(ms)])]*n;s.sm+=[sm]*n
            else:f+=g
        if cap:f+=[tuple(range(n-1,-1,-1)),tuple((len(pr)-1)*n+i for i in range(n))]
        s.add(v,f,m,M,sm)
    def cyl(s,r,h,m,M=Matrix(),n=16,r2=None):s.lathe([(r,0),(r if r2 is None else r2,h)],m,M,n)
    def beam(s,a,b,w,m,h=None):
        a,b=Vector(a),Vector(b);d=b-a;q=d.to_track_quat('Z','Y').to_matrix().to_4x4();s.box(w,h or w,d.length,m,Matrix.Translation(a)@q)
    def rod(s,a,b,r,m,n=8):
        a,b=Vector(a),Vector(b);d=b-a;s.cyl(r,d.length,m,Matrix.Translation(a)@d.to_track_quat('Z','Y').to_matrix().to_4x4(),n)
    def ball(s,r,m,M=Matrix(),n=14):
        k=n//2;s.lathe([(max(1e-4,r*math.sin(math.pi*i/k)),-r*math.cos(math.pi*i/k)) for i in range(k+1)],m,M,n,cap=False)
    def obj(s,name,M=Matrix(),bev=.012,col=None):
        me=bpy.data.meshes.new(name);me.from_pydata(s.v,[],s.f)
        for m in s.ml:me.materials.append(m)
        me.polygons.foreach_set('material_index',s.m);me.polygons.foreach_set('use_smooth',s.sm);me.update()
        o=bpy.data.objects.new(name,me);o.matrix_world=M;(col or ROOT).objects.link(o)
        if bev:
            b=o.modifiers.new('b','BEVEL');b.width=bev;b.segments=2;b.limit_method='ANGLE';b.angle_limit=.9
        return o
def inst(src,M,col=None):
    o=bpy.data.objects.new(src.name,src.data);o.matrix_world=M
    for m in src.modifiers:
        if m.type=='BEVEL':
            b=o.modifiers.new('b','BEVEL');b.width=m.width;b.segments=m.segments;b.limit_method='ANGLE';b.angle_limit=.9
    (col or ROOT).objects.link(o);return o
HID=bpy.data.collections.new('src')  # не в сцене: исходники для копий
# ---------- рельеф ----------
PH=(2.3,4.0,.4);K=1.2 if STAGE=='5' else 1.0
def rad(th):return 5.0*K*(1+.085*np.sin(3*th+PH[0])+.055*np.sin(5*th+PH[1])+.05*np.sin(2*th+PH[2]))
def sm(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def vn(x,y,s,o=0):
    x=np.asarray(x,float)*s+o;y=np.asarray(y,float)*s-o
    return .5*np.sin(x*1.3+1.7*np.sin(y*.9))+.3*np.sin(y*2.1+1.3*np.cos(x*1.7))+.2*np.sin((x+y)*3.1+np.sin(x*2.7-y))
POND=(2.55,-.55,.72)
PADS=[(.15,.95,1.25),(-2.75,1.75,.95),(3.15,2.05,.7),(-2.45,-1.45,.95),(1.35,-2.15,.85),(-.95,-.75,.5),(-1.2,-2.55,.95)]
def h0(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float)
    th=np.arctan2(y,x);t=np.hypot(x,y)/rad(th)+.018*vn(x,y,2.2,3)
    top=.95+.5*sm(.9,.15,t)+.10*vn(x,y,.8)+.55*sm(-1.,3.6,y)
    beachside=sm(-.35,-.8,y/5+.25*np.sin(th*2+.6))          # спереди пляж ниже
    cl=sm(.895,.845-.05*beachside,t+.012*vn(x,y,4.5,1))
    z=.20*sm(1.0,.90,t)+(top-.2)*cl
    z=np.where(t>1,-.55*sm(1.0,1.22,t),z)
    pr=np.hypot((x-POND[0])/1.25,(y-POND[1]));z=z-.34*sm(POND[2]+.05,POND[2]-.3,pr)
    return z
if K>1:PADS+=[(-4.2,-.55,.95),(3.95,-1.75,.95),(.95,-3.35,.75),(-2.75,-3.55,.7),(-.45,-4.35,.45)]
PZ=[float(h0(p[0],p[1])) for p in PADS]
def hz(x,y):
    z=h0(x,y)
    for (px,py,pr),pz in zip(PADS,PZ):
        k=sm(pr*1.35,pr*.8,np.hypot(np.asarray(x)-px,np.asarray(y)-py));z=z*(1-k)+pz*k
    return z
if MODE=='dio':
    hz=lambda x,y:np.zeros(np.shape(x))
Z=lambda x,y:float(hz(x,y))
PATH=[([(-.35,-5.3),(-.42,-4.5),(-.5,-3.4)] if K>1 else [(-.35,-4.3),(-.5,-3.4)])+[(-.15,-2.6),(-.35,-1.6),(.05,-.6),(.15,.15)],*([[(-.45,-3.6),(.3,-3.4)],[(1.9,-1.75),(2.6,-1.75),(3.2,-1.75)],[(-3.0,-1.5),(-3.6,-1.0)]] if K>1 else []),[(-.35,-1.6),(-1.2,-1.45),(-1.9,-1.5)],[(-.15,-2.6),(.6,-2.4)],[(0,-.5),(-.5,-.65)],[(-.35,-2.0),(-.6,-2.3)],[(.0,-.3),(-1.0,.35),(-1.7,1.0),(-2.4,1.2)],[(.1,-.4),(1.2,.35),(2.0,1.2),(2.8,1.75)]]
def dense(p,step=.04):
    P=[Vector((*q,0)) for q in p];P=[P[0]*2-P[1]]+P+[P[-1]*2-P[-2]];o=[]
    for i in range(1,len(P)-2):
        a,b,c,d=P[i-1:i+3];n=max(2,int((c-b).length/step))
        for k in range(n):
            t=k/n;o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return np.array([(q.x,q.y) for q in o])
PD=[dense(p) for p in PATH];PALL=np.vstack(PD)
def pdist(x,y):
    q=np.stack([np.ravel(x),np.ravel(y)],1);o=np.full(len(q),9.)
    for i in range(0,len(q),20000):o[i:i+20000]=np.sqrt(((q[i:i+20000,None]-PALL[None,::2])**2).sum(2)).min(1)
    return o.reshape(np.shape(x))
def vcmat(name,rough,bump,bs,extra=None):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n['Principled BSDF'];a=n.new('ShaderNodeAttribute');a.attribute_name='Col'
    nz=n.new('ShaderNodeTexNoise');nz.inputs['Scale'].default_value=bs;nz.inputs['Detail'].default_value=6;g=n.new('ShaderNodeNewGeometry');l.new(g.outputs['Position'],nz.inputs['Vector'])
    bp=n.new('ShaderNodeBump');bp.inputs['Strength'].default_value=bump;bp.inputs['Distance'].default_value=.08;l.new(nz.outputs['Fac'],bp.inputs['Height']);l.new(bp.outputs['Normal'],p.inputs['Normal'])
    l.new(a.outputs['Color'],p.inputs['Base Color']);p.inputs['Roughness'].default_value=rough;p.inputs['Specular IOR Level'].default_value=.22 if name=='sea' else .3;return m
def grid(name,xs,ys,zf,cf,m):
    X,Y=np.meshgrid(xs,ys);z=zf(X,Y);nx,ny=len(xs),len(ys);me=bpy.data.meshes.new(name)
    v=np.stack([X,Y,z],2).reshape(-1,3);i=np.arange(nx*ny).reshape(ny,nx);f=np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],2).reshape(-1,4)
    me.vertices.add(len(v));me.vertices.foreach_set('co',v.ravel());me.loops.add(f.size);me.loops.foreach_set('vertex_index',f.ravel())
    me.polygons.add(len(f));me.polygons.foreach_set('loop_start',np.arange(0,f.size,4));me.polygons.foreach_set('use_smooth',np.ones(len(f),bool));me.update();me.validate()
    ca=me.color_attributes.new('Col','FLOAT_COLOR','POINT');ca.data.foreach_set('color',np.concatenate([cf(X,Y,z),np.ones((ny,nx,1))],2).ravel())
    me.materials.append(m);o=bpy.data.objects.new(name,me);ROOT.objects.link(o);return o
C=lambda h:np.array(rgb(h)[:3])
def mixc(a,b,k):return a*(1-k[...,None])+b*k[...,None]
def land(X,Y,z):
    gx,gy=np.gradient(z,.03);sl=np.hypot(gx,gy);n=vn(X,Y,1.6,5);n2=vn(X,Y,5,1)
    c=mixc(C('#6FA83C')*np.ones(z.shape+(1,)),C('#94BF4B'),sm(-.6,.7,n));c=mixc(c,C('#4F8B36'),.5*sm(.1,.8,n2))
    rock=mixc(C('#7F6750')*np.ones(z.shape+(1,)),C('#B79A78'),sm(-.5,.6,vn(X+z*.7,Y-z*.9,4.2,2)+.5*np.sin(z*11+n2)));c=mixc(c,rock,sm(.6,1.0,sl)*sm(.18,.35,z))
    sand=mixc(C('#F3DDA6')*np.ones(z.shape+(1,)),C('#E3C283'),sm(-.5,.7,n2));c=mixc(c,sand,sm(.42,.27,z)*sm(1.9,1.2,sl));c=mixc(c,C('#C9A468'),.6*sm(.07,-.02,z))
    pr=np.hypot((X-POND[0])/1.25,(Y-POND[1]));c=mixc(c,C('#C2A878'),sm(POND[2]+.09,POND[2]-.02,pr))
    d=pdist(X,Y)+.05*n2;c=mixc(c,mixc(C('#D9BE8B')*np.ones(z.shape+(1,)),C('#C5A36E'),sm(-.5,.6,n2)),sm(.24,.15,d)*sm(1.6,1.0,sl));return c
g=np.arange(-7.9,7.9,.03) if K>1 else np.arange(-6.6,6.6,.03)
if MODE!='dio':grid('land',g,g,hz,land,vcmat('land',.95,.55,14))
# ---------- вода ----------
def tt(X,Y):
    return np.hypot(X,Y)/rad(np.arctan2(Y,X))
def sea(X,Y,z):
    t=tt(X,Y)+.02*vn(X,Y,1.5,2);c=mixc(C('#7FDCCB')*np.ones(X.shape+(1,)),C('#1FA6B0'),sm(1.0,1.22,t));c=mixc(c,C('#0F7391'),sm(1.18,1.75,t));c=mixc(c,C('#0B5C7C'),sm(1.7,2.7,t)*(.8+.2*vn(X,Y,.6)))
    w=vn(X,Y,3.1,4)*.012
    for r,wd,k in((1.018,.016,1),(1.085,.009,.75),(1.17,.006,.4)):
        c=mixc(c,C('#FFFFFF'),k*np.exp(-((t+w*(1+r-1)-r)/wd)**2)*sm(-.75,.1,vn(X,Y,1.9,r*9)+(1.02>=r)*.9))
    return c
wm=vcmat('sea',.22,.3,2.2)
g2=np.arange(-16,16,.055)
if MODE!='dio':grid('sea',g2,g2,lambda X,Y:.03+.012*vn(X,Y,2.4),sea,wm)
# пруд
b=B();n=48;b.add([(POND[0]+1.25*POND[2]*.98*math.cos(i*2*math.pi/n),POND[1]+POND[2]*.98*math.sin(i*2*math.pi/n),0) for i in range(n)],[tuple(range(n))],mat('pond','#3C9DA8',.06));pz=Z(POND[0],POND[1])+.24
if MODE!='dio':b.obj('pond',T(0,0,pz),0)
# ---------- листва ----------
def cards(name,P,N,size,mats,midx,jit=.7,aspect=1.5,col=HID):
    n=len(P);N=N/np.linalg.norm(N,axis=1,keepdims=True);d=N+NR.normal(0,jit,(n,3));d/=np.linalg.norm(d,axis=1,keepdims=True)
    u=np.cross(d,NR.normal(0,1,(n,3)));u/=np.linalg.norm(u,axis=1,keepdims=True);v=np.cross(d,u);sz=(size*NR.uniform(.65,1.25,n))[:,None]
    q=np.stack([P-u*sz*aspect/2,P-v*sz*.42,P+u*sz*aspect/2+d*sz*.15,P+v*sz*.42],1).reshape(-1,3);me=bpy.data.meshes.new(name)
    me.from_pydata(q.tolist(),[],np.arange(4*n).reshape(n,4).tolist())
    for m in mats:me.materials.append(m)
    me.polygons.foreach_set('material_index',midx);me.polygons.foreach_set('use_smooth',np.ones(n,bool));me.update()
    me.normals_split_custom_set(np.repeat(N*.75+d*.25,4,0).tolist());o=bpy.data.objects.new(name,me);col.objects.link(o);return o
def join_mesh(name,objs):
    # складываем в одну пустышку-коллекцию: копии — экземпляры коллекции
    c=bpy.data.collections.new(name)
    for o in objs:
        for k in list(o.users_collection):k.objects.unlink(o)
        c.objects.link(o)
    return c
def put(c,M,col=None):
    o=bpy.data.objects.new(c.name,None);o.instance_type='COLLECTION';o.instance_collection=c;o.matrix_world=M;(col or ROOT).objects.link(o);return o
L1=mat('leaf1','#4F9438',.6,trans=.35,obj=.10);L2=mat('leaf2','#7DB843',.6,trans=.35,obj=.10);L3=mat('leaf3','#A9CF52',.6,trans=.4);LD=mat('leafd','#2F5F2B',.9)
B1=mat('bl1','#F4A6BE',.6,trans=.35);B2=mat('bl2','#FFD3DE',.6,trans=.4);BD=mat('bld','#C9738F',.9)
P1=mat('pn1','#2F6E4A',.7,trans=.2);P2=mat('pn2','#4C9160',.7,trans=.2)
def tree(name,blobs,ms,dark,n=3600,size=.13,fruit=None,trunk=1.0):
    P=[];N=[];w=np.array([b[3]**2 for b in blobs]);w=w/w.sum();b=B()
    for (x,y,z,r),k in zip(blobs,w):
        q=NR.normal(0,1,(int(n*k),3));q/=np.linalg.norm(q,axis=1,keepdims=True);q[:,2]=np.where(q[:,2]<-.55,-q[:,2],q[:,2]);P.append(np.array([x,y,z])+q*(r*NR.uniform(.82,1.05,len(q)))[:,None]*[1,1,.88]);N.append(q)
        b.ball(r*.84,dark,T(x,y,z)@SC(1,1,.88),12)
    P=np.vstack(P);N=np.vstack(N);hgt=(P[:,2]-P[:,2].min())/np.ptp(P[:,2]);mi=np.where(NR.random(len(P))<hgt*.8,1,0);mi=np.where((hgt>.6)&(NR.random(len(P))<.3),2,mi)
    b.lathe([(.13*trunk,-.1),(.085*trunk,.12),(.07*trunk,.5),(.06*trunk,blobs[0][2])],WOODD,n=10)
    for x,y,z,r in blobs[1:4]:b.rod((0,0,.35),(x*.8,y*.8,z-.1),.03*trunk,WOODD)
    if fruit:
        for _ in range(26):
            x,y,z,r=R.choice(blobs);a=R.uniform(0,6.28);e=R.uniform(-.5,.7);b.ball(.05,fruit,T(x+r*1.02*math.cos(a)*math.cos(e),y+r*1.02*math.sin(a)*math.cos(e),z+r*.9*math.sin(e)),10)
    o=b.obj(name+'t',bev=0,col=HID);return join_mesh(name,[o,cards(name+'l',P,N,size,ms,mi)])
OAK=tree('oak',[(0,0,1.15,.52),(.38,.1,.98,.36),(-.38,-.05,1.0,.38),(.05,-.36,.95,.34),(-.05,.33,1.05,.36),(.12,0,1.48,.34)],[L1,L2,L3],LD)
OAK2=tree('oak2',[(0,0,1.0,.42),(.24,-.1,.85,.3),(-.26,.05,.9,.31),(0,0,1.35,.3)],[L1,L2,L3],LD,2400)
APP=tree('apple',[(0,0,.82,.4),(.27,-.08,.72,.28),(-.27,.0,.74,.29),(.0,-.25,.75,.26)],[L1,L2,L3],LD,2300,.11,RED,.8)
BLO=tree('bloss',[(0,0,1.0,.42),(.3,-.1,.88,.3),(-.3,.05,.92,.32),(0,-.28,.9,.27),(.04,0,1.32,.28)],[B1,B2,B2],BD,2800,.11)
BUSH=tree('bush',[(0,0,.14,.2),(.16,0,.1,.14),(-.15,.05,.11,.15)],[L1,L2,L2],LD,700,.09,trunk=.1)
def pine(name):
    P=[];N=[];b=B();b.cyl(.06,.5,WOODD,T(0,0,-.1),8)
    for i in range(6):
        z=.32+i*.24;r=.50*(1-i/6.6);n=int(620*r/.5)+80;a=NR.uniform(0,6.283,n);t=np.sqrt(NR.uniform(.05,1,n));rr=r*t
        P.append(np.stack([rr*np.cos(a),rr*np.sin(a),z+.30*(1-t)+NR.normal(0,.012,n)],1));N.append(np.stack([np.cos(a),np.sin(a),np.full(n,.9)],1));b.lathe([(r*.86,z-.01),(.02,z+.30)],LD,n=12)
    P=np.vstack(P);N=np.vstack(N);o=b.obj(name+'t',bev=0,col=HID);return join_mesh(name,[o,cards(name+'l',P,N,.1,[P1,P2],(NR.random(len(P))<.45).astype(int),.45,2.0)])
PINE=pine('pine')
# трава и цветы
def tuft(name,ms,n=9,h=.13,w=.016,sp=.05):
    v=[];f=[];mi=[]
    for i in range(n):
        a=R.uniform(0,6.28);x,y=R.uniform(-sp,sp),R.uniform(-sp,sp);hh=h*R.uniform(.6,1.2);l=hh*R.uniform(.2,.6);dx,dy=math.cos(a),math.sin(a);o=len(v)
        v+=[(x-dy*w,y+dx*w,-.02),(x+dy*w,y-dx*w,-.02),(x+dx*l*.4+dy*w*.7,y+dy*l*.4-dx*w*.7,hh*.6),(x+dx*l*.4-dy*w*.7,y+dy*l*.4+dx*w*.7,hh*.6),(x+dx*l,y+dy*l,hh)];f+=[(o,o+1,o+2,o+3),(o+3,o+2,o+4)];mi+=[i%len(ms)]*2
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);[me.materials.append(m) for m in ms];me.polygons.foreach_set('material_index',mi);o=bpy.data.objects.new(name,me);HID.objects.link(o);return o
G1=mat('gr1','#6DA83A',.7,trans=.4,obj=.16);G2=mat('gr2','#9CC64C',.7,trans=.4,obj=.14)
TF=[tuft('tuft%d'%i,[G1,G2]) for i in range(4)]
def flower(name,m,c=YEL,h=.17,r=.045,pet=6):
    b=B();b.rod((0,0,-.02),(.01,0,h),.006,GRN,5)
    for i in range(pet):
        a=i*6.283/pet;b.ball(r*.62,m,T(r*math.cos(a)+.01,r*math.sin(a),h)@RZ(a)@SC(1.15,.75,.35),8)
    b.ball(r*.45,c,T(.01,0,h+.008),8);return b.obj(name,bev=0,col=HID)
FL=[flower('f1',PINK),flower('f2',WHT,YEL,.14,.036),flower('f3',LIL,YEL,.19,.038),flower('f4',YEL,ORG,.15,.036),flower('f5',RED,YEL,.17,.042,5)]
def inside(x,y,lim=.8):
    return float(tt(np.array(x),np.array(y)))<lim
def slope(x,y):return math.hypot(Z(x+.05,y)-Z(x-.05,y),Z(x,y+.05)-Z(x,y-.05))/.1
KEEP=[]  # занято постройками (x,y,r)
def free(x,y,r=0,pa=.24):
    if math.hypot((x-POND[0])/1.25,y-POND[1])<POND[2]+.08+r:return False
    if any(math.hypot(x-a,y-b)<c+r for a,b,c in KEEP):return False
    return math.sqrt(((PALL-np.array([x,y]))**2).sum(1).min())>pa+r
# ступени от тропинки к берегу
b=B();y0,y1=(-4.72,-5.45) if K>1 else (-3.42,-4.28);zz0=Z(-.45,y0)+.02;n=8
for i in range(n):
    t=(i+.5)/n;x=-.47+.12*t;b.box(.62+R.uniform(-.05,.05),.17,.2,[STONE,STONEL][i%2],T(x,y0+(y1-y0)*t,zz0+(.12-zz0)*t-.12)@RZ(R.uniform(-.05,.05)))
if MODE!='dio':b.obj('steps',bev=.02)
# ---------- постройки ----------
def roof(b,L,D,h,z,ov=.14,M=Matrix(),m=TILE,col=None,name='roof'):
    """двускатная: конёк вдоль x; черепица отдельными плитками"""
    s=B();s.lathe([(.07,0),(.085,.24)],m,RX(0)@SC(1,.42,1),10);src=s.obj(name+'src',bev=0,col=HID);hw=D/2+ov;sl=math.atan2(h,D/2);ln=math.hypot(hw,hw*math.tan(sl))
    zr=z+h
    for sd in(1,-1):
        rows=int(ln/.17)+1;cols=int((L+2*ov)/.135)
        for i in range(rows):
            for j in range(cols):
                x=-(L/2+ov)+(j+.5)*(L+2*ov)/cols;t=min(ln,(i+1)*.17+.03)
                y=sd*t*math.cos(sl);zz=zr-t*math.sin(sl)+.05
                Q=M@T(x+R.uniform(-.006,.006),y,zz)@RX(sd*(math.pi/2-sl)+ sd*.07)
                inst(src,Q,col)
        a,bb=(-(L/2+ov-.02),0,zr),( -(L/2+ov-.02),sd*hw,zr-hw*math.tan(sl))
        b.add([(-(L/2+ov-.02),0,zr),(L/2+ov-.02,0,zr),(L/2+ov-.02,sd*hw,zr-hw*math.tan(sl)),(-(L/2+ov-.02),sd*hw,zr-hw*math.tan(sl))],[(0,1,2,3)],WOODD)
        for q in(-1,1):b.beam((q*(L/2+ov),0,zr+.01),(q*(L/2+ov),sd*hw,zr-hw*math.tan(sl)+.01),.05,WOODL,.09)
    for j in range(int((L+2*ov)/.2)+1):
        s2=T(-(L/2+ov)+j*.2,0,zr+.05)@RY(math.pi/2);inst(src,M@s2@SC(1.15,2,.95),col)
def window(b,M,w=.26,h=.3):
    b.box(w+.08,.05,h+.08,WOODL,M);b.box(w,.06,h,GLOW,M@T(0,-.012,.04));b.box(.022,.075,h,WOODL,M@T(0,-.012,.04));b.box(w,.075,.022,WOODL,M@T(0,-.012,.04+h/2))
    for q in(-1,1):b.box(.1,.03,h+.04,BLUE,M@T(q*(w/2+.095),-.02,.02))
    b.box(w+.12,.11,.08,WOOD,M@T(0,-.07,-.08))
    for i in range(7):b.ball(.036,[PINK,WHT,RED][i%3],M@T(-w/2+i*w/6,-.08+.02*(i%2),.03),8)
def house(x,y,rot=-.35,sc=1.0):
    M=T(x,y,Z(x,y))@RZ(rot)@SC(sc);b=B();L,D,h=1.45,1.05,.78;KEEP.append((x,y,1.12*sc))
    b.box(L+.08,D+.08,.16,STONE,T(0,0,-.06));b.box(L,D,h,PLAST,T(0,0,.08));zt=.08+h;rh=.62
    for q in(-1,1):b.add([(q*L/2,-D/2,zt),(q*L/2,D/2,zt),(q*L/2,0,zt+rh)],[(0,1,2) if q>0 else (2,1,0)],PLAST)
    for sx in(-1,1):
        for sy in(-1,1):b.box(.08,.08,h,WOOD,T(sx*L/2,sy*D/2,.08))
        b.beam((sx*(L/2+.005),-D/2,zt),(sx*(L/2+.005),D/2,zt),.07,WOOD);b.beam((sx*(L/2+.005),0,zt),(sx*(L/2+.005),0,zt+rh),.05,WOOD);b.beam((sx*(L/2+.005),-D/2,.12),(sx*(L/2+.005),-.12,zt),.045,WOOD)
    b.beam((-L/2,-D/2-.005,zt-.03),(L/2,-D/2-.005,zt-.03),.07,WOOD)
    b.box(.34,.06,.56,WOODL,T(-.1,-D/2-.01,.1));b.box(.28,.07,.5,BLUE,T(-.1,-D/2-.015,.1));b.ball(.018,YEL,T(0,-D/2-.06,.33),8);b.box(.46,.26,.06,STONEL,T(-.1,-D/2-.15,.02))
    b.box(.13,.02,.13,GLOW,T(-.1,-D/2-.05,.42));window(b,T(.4,-D/2-.01,.36));window(b,T(-.52,-D/2-.01,.36),.2);window(b,T(L/2+.01,-.02,.38)@RZ(math.pi/2),.28)
    b.box(.2,.2,.8,STONE,T(.42,.24,zt+.1));b.box(.26,.26,.06,STONEL,T(.42,.24,zt+.88))
    roof(b,L,D,rh,zt,M=M)
    # козырёк
    for q in(-.34,.14):b.beam((q,-D/2-.3,.05),(q,-D/2-.3,.66),.045,WOOD)
    b.add([(-.44,-D/2-.4,.64),(.24,-D/2-.4,.64),(.24,-D/2,.86),(-.44,-D/2,.86)],[(0,1,2,3)],THATCH);b.box(.68,.42,.05,THATCH,T(-.1,-D/2-.2,.725)@RX(.5))
    o=b.obj('house',M)
def hut(x,y,rot=-.35):
    M=T(x,y,Z(x,y))@RZ(rot);b=B();KEEP.append((x,y,.8));L,D,h=.95,.8,.5
    for sy in(-1,1):
        for i in range(5):b.rod((-L/2-.08,sy*D/2,.06+i*.105),(L/2+.08,sy*D/2,.06+i*.105),.055,WOODL,10)
    for sx in(-1,1):
        for i in range(5):b.rod((sx*L/2,-D/2-.08,.06+i*.105),(sx*L/2,D/2+.08,.06+i*.105),.055,WOODL,10)
        b.add([(sx*L/2,-D/2,.56),(sx*L/2,D/2,.56),(sx*L/2,0,1.0)],[(0,1,2)],WOODL)
    b.box(.3,.05,.44,WOODD,T(0,-D/2-.05,.04));b.box(.24,.03,.38,WOOD,T(0,-D/2-.08,.05));b.box(.12,.03,.1,GLOW,T(0,-D/2-.1,.27))
    for sd in(1,-1):b.box(L+.36,.72,.11,THATCH,T(0,sd*.27,.80)@RX(-sd*.83)@T(0,0,-.03))
    b.rod((-L/2-.2,0,1.09),(L/2+.2,0,1.09),.05,THATCH);b.obj('hut',M,.02)
def mill(x,y,rot=-.45):
    M=T(x,y,Z(x,y))@RZ(rot);b=B();KEEP.append((x,y,.85))
    b.lathe([(.62,-.1),(.60,.12),(.56,.14)],STONE,n=12,sm=False);b.lathe([(.54,.1),(.45,.8),(.37,1.5)],PLAST,n=12,sm=False)
    for i in range(12):
        a=(i)*6.283/12;b.beam((.54*math.cos(a),.54*math.sin(a),.1),(.37*math.cos(a),.37*math.sin(a),1.5),.035,WOODL)
    b.lathe([(.60,.62),(.62,.66),(.62,.70),(.45,.70)],WOODL,n=12,sm=False,cap=False)
    for i in range(24):
        a=i*6.283/24;b.rod((.6*math.cos(a),.6*math.sin(a),.68),(.6*math.cos(a),.6*math.sin(a),.86),.012,WOODL,6)
    b.lathe([(.60,.86),(.615,.885),(.60,.9)],WOODL,n=24,cap=False)
    b.lathe([(.45,1.48),(.46,1.54),(.36,1.76),(.17,1.94),(.01,2.0)],TILE,n=20);b.box(.26,.06,.44,WOODL,T(0,-.55,.12));b.box(.2,.08,.38,BLUE,T(0,-.555,.12))
    window(b,T(0,-.42,1.0)@RX(-.08),.16,.2)
    b.rod((0,-.2,1.62),(0,-.66,1.66),.045,WOODD);H=T(0,-.62,1.655)@RX(-.06)
    for k in range(4):
        Q=H@RY(k*math.pi/2+.42);b.box(.045,.045,1.18,WOODD,Q)
        for i in range(9):b.box(.30,.016,.016,WOODL,Q@T(.13,0,.2+i*.115))
        for q in(.02,.15,.28):b.box(.016,.016,.95,WOODL,Q@T(q,0,.2))
        b.box(.27,.008,.92,CLOTH,Q@T(.15,.014,.21))
    b.ball(.075,RED,H@T(0,-.04,0));b.obj('mill',M,.008)
def garden(x,y,rot=.1):
    M=T(x,y,Z(x,y))@RZ(rot);KEEP.append((x,y,.98));b=B()
    for i in range(3):
        X=-.52+i*.52;b.box(.4,1.0,.12,WOODL,T(X,0,-.03));b.box(.34,.94,.1,SOIL,T(X,0,.02))
        for j in range(6):
            Y=-.38+j*.152
            if i==0:
                b.ball(.075,GRN,T(X,Y,.15)@SC(1,1,.8),10);b.ball(.05,L3,T(X,Y,.19),8)
            elif i==1:
                b.rod((X,Y,.1),(X,Y,.42),.008,WOOD,5);b.ball(.07,L1,T(X,Y,.24)@SC(1,1,1.6),8)
                for q in range(3):b.ball(.03,RED,T(X+.06*math.cos(q*2.1+j),Y-.05,.2+.07*q),8)
            else:
                b.ball(.075 if j%2 else .1,ORG,T(X+.04*(-1)**j,Y,.15)@SC(1,1,.78),12);b.ball(.05,L2,T(X-.09*(-1)**j,Y+.05,.13)@SC(1,1,.5),8)
    for i in range(12):  # плетень сзади и слева
        q=-.9+i*.16;b.box(.05,.03,.34,WHITE,T(q,.72,-.03))
    b.box(1.85,.02,.035,WHITE,T(0,.72,.1));b.box(1.85,.02,.035,WHITE,T(0,.72,.22))
    # пугало
    b.rod((.86,-.3,0),(.86,-.3,.62),.018,WOOD);b.rod((.66,-.3,.45),(1.06,-.3,.45),.016,WOOD);b.lathe([(.12,.2),(.07,.48)],BLUE,T(.86,-.3,0),10);b.ball(.07,THATCH,T(.86,-.3,.6),10);b.lathe([(.14,.645),(.06,.66),(.05,.74),(.01,.76)],WOOD,T(.86,-.3,0),12);b.obj('garden',M,.008)
def crate(b,M,m,n=9):
    b.box(.26,.2,.04,WOOD,M)
    for q in(-1,1):b.box(.26,.02,.12,WOODL,M@T(0,q*.1,.02));b.box(.02,.2,.12,WOODL,M@T(q*.13,0,.02))
    for i in range(n):b.ball(.042,m,M@T(-.08+.08*(i%3),-.055+.055*(i//3),.11+.015*((i*7)%3)),9)
def shop(x,y,rot=.42):
    M=T(x,y,Z(x,y))@RZ(rot);b=B();KEEP.append((x,y,.95))
    for sx in(-1,1):b.box(.055,.055,1.0,WOOD,T(sx*.58,-.3,0));b.box(.055,.055,1.18,WOOD,T(sx*.58,.3,0))
    b.box(1.16,.42,.4,WOODL,T(0,-.22,0));b.box(1.3,.54,.045,WOOD,T(0,-.22,.4))
    for i in range(8):b.box(.012,.44,.36,WOODD,T(-.5+i*.143,-.222,.02))
    N=10
    for i in range(N):
        X=-.7+(i+.5)*1.4/N;m=REDL if i%2==0 else CLOTH;w=1.4/N;p=[]
        for k in range(7):t=k/6;p.append((.42-t*1.06,1.22-.30*t-.05*math.sin(t*math.pi)))
        p.append((-.655,.80));v=[(X+s*w/2,yy,zz) for yy,zz in p for s in(-1,1)];b.add(v,[(2*k,2*k+1,2*k+3,2*k+2) for k in range(len(p)-1)],m,sm=True)
        b.lathe([(w/2,-.007),(w/2,.007)],m,T(X,-.655,.80)@RX(math.pi/2)@SC(1,.8,1),14)
    for i,m in enumerate([RED,YEL,GRN,ORG]):crate(b,T(-.45+i*.3,-.24,.445)@RX(.18),m)
    crate(b,T(-.86,-.32,0)@RZ(.5)@SC(1.2),ORG);b.cyl(.13,.3,WOOD,T(.86,-.3,0),14);b.cyl(.135,.03,IRON,T(.86,-.3,.06),14);b.cyl(.135,.03,IRON,T(.86,-.3,.22),14);[b.ball(.05,GRN,T(.86+.06*math.cos(q),-.3+.06*math.sin(q),.32)) for q in(0,1.6,3.1,4.7)]
    for i in range(3):b.cyl(.06,.12,[BLUE,YEL,WHITE][i],T(-.3+i*.3,.2,.62),12)
    b.box(1.1,.16,.03,WOODL,T(0,.22,.59));b.obj('shop',M,.008)
def lantern(b,M,m=GLOW):
    b.box(.09,.09,.015,IRON,M);b.box(.06,.06,.1,m,M@T(0,0,.015));b.lathe([(.07,.115),(.015,.16)],IRON,M,4,sm=False)
def pier(x,y,rot=.0):
    M=T(x,y,0)@RZ(rot);b=B();KEEP.append((x,y,.4))
    for i in range(17):b.box(.66+R.uniform(-.03,.03),.105,.045,WOODL,T(R.uniform(-.015,.015),.35-i*.125,.30)@RZ(R.uniform(-.03,.03)))
    for sx in(-1,1):
        b.box(.05,2.05,.06,WOOD,T(sx*.24,-.62,.245))
        for yy in(.1,-.75,-1.6):b.cyl(.05,.95 if yy<0 else .8,WOOD,T(sx*.34,yy,-.4),10);b.lathe([(.056,.48),(.056,.52)],CLOTH,T(sx*.34,yy,0),10)
        for a,c in((.1,-.75),(-.75,-1.6)):
            P=[(sx*.34,a+(c-a)*t,.5-.12*math.sin(math.pi*t)) for t in np.linspace(0,1,9)]
            for p,q in zip(P,P[1:]):b.rod(p,q,.012,THATCH,6)
    b.rod((.34,-1.6,.5),(.34,-1.6,.86),.02,WOOD);b.rod((.34,-1.6,.86),(.2,-1.6,.86),.015,WOOD);lantern(b,T(.2,-1.6,.68));b.obj('pier',M,.008)
def boat(x,y,rot=.5,sail=True):
    M=T(x,y,.02)@RZ(rot)@RY(.05);b=B();st=[(-.72,.05,.40),(-.55,.22,.33),(-.2,.33,.28),(.2,.33,.28),(.55,.2,.34),(.8,.02,.46)];v=[];f=[]
    for k,(sx,o) in enumerate(((1,0),(.86,.03))):
        for X,w,h in st:v+=[(X*sx,-w*sx,h-o*0),(X*sx,-w*.62*sx,.05+o),(X*sx,0,-.04+o),(X*sx,w*.62*sx,.05+o),(X*sx,w*sx,h-o*0)]
    for i in range(5):
        for j in range(4):a=i*5+j;f+=[(a,a+5,a+6,a+1)];c=a+30;f+=[(c+1,c+6,c+5,c)]
    b.add(v,f,WHITE,sm=True)
    for i in range(5):
        for q in(0,4):b.beam(Vector(v[i*5+q]),Vector(v[i*5+5+q]),.05,BLUE)
    for X in(-.3,.12):b.box(.12,.56,.03,WOODL,T(X,0,.2))
    if sail:
        b.rod((.2,0,.0),(.2,0,1.5),.025,WOOD);b.rod((.2,0,.42),(-.62,0,.46),.018,WOOD)
        n=9;v=[];f=[]
        for i in range(n+1):
            t=i/n;zz=.48+.96*t;ln=.78*(1-t)
            for j in range(n+1):s=j/n;v.append((.18-ln*s,-.16*math.sin(math.pi*s)*(1-t)**.7,zz-.02*s))
        for i in range(n):
            for j in range(n):a=i*(n+1)+j;f.append((a,a+1,a+n+2,a+n+1))
        b.add(v,f,mat('sail','#FFF3DA',.8,trans=.35),sm=True);b.add([(.2,0,1.5),(.2,0,1.38),(.45,.02,1.44)],[(0,1,2)],RED)
    b.obj('boat',M,0)
def balloon(x,y,z):
    b=B();n=32;pr=[(.12,-.98),(.2,-.86),(.42,-.55),(.62,-.2),(.70,.1),(.68,.34),(.55,.58),(.33,.74),(.12,.80),(.001,.81)];pp=[]
    for i in range(len(pr)-1):
        for k in range(4):t=k/4;pp.append((pr[i][0]*(1-t)+pr[i+1][0]*t,pr[i][1]*(1-t)+pr[i+1][1]*t))
    pp.append(pr[-1]);cs=[REDL,CLOTH,YEL,CLOTH];v=[];
    for r,zz in pp:
        for i in range(n):a=i*2*math.pi/n;q=r*(1+.035*abs(math.cos(a*4)));v.append((q*math.cos(a),q*math.sin(a),zz))
    for g in range(4):
        f=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(pp)-1) for i in range(n) if (i//4)%4==g];b.add(v,f,cs[g],sm=True)
    b.lathe([(.12,-1.42),(.16,-1.2),(.165,-1.18),(.14,-1.18),(.11,-1.36)],THATCH,n=14,cap=False);b.cyl(.12,.03,THATCH,T(0,0,-1.42),14)
    for i in range(4):a=i*1.57+.78;b.rod((.15*math.cos(a),.15*math.sin(a),-1.19),(.17*math.cos(a),.17*math.sin(a),-.9),.007,WOODD,5)
    b.ball(.05,FIREY,T(0,0,-1.0)@SC(1,1,1.6),10)
    for i in range(6):a=i*1.047;b.ball(.045,WOOD,T(.165*math.cos(a),.165*math.sin(a),-1.27),8)
    b.obj('balloon',T(x,y,z)@RY(.04)@SC(1.15),0)
def well(x,y,rot=.3):
    M=T(x,y,Z(x,y))@RZ(rot);b=B();KEEP.append((x,y,.42))
    for k in range(4):
        for i in range(12):a=(i+.5*(k%2))*6.283/12;b.box(.155,.1,.098,[STONE,STONEL][(i*5+k*3)%3==0],T(0,0,k*.1-.03)@RZ(a)@T(0,-.27,0))
    b.cyl(.23,.02,mat('pond','#3C9DA8'),T(0,0,.24),20);b.lathe([(.335,.36),(.335,.40),(.21,.40),(.21,.36)],WOODL,n=20,cap=False)
    for q in(-1,1):b.box(.05,.05,.55,WOOD,T(q*.29,0,.36))
    b.rod((-.36,0,.68),(.36,0,.68),.03,WOODL);b.rod((0,0,.68),(0,0,.5),.008,THATCH);b.lathe([(.05,.38),(.065,.5)],WOOD,n=10)
    for sd in(1,-1):b.box(.8,.36,.035,[REDL,REDL][0],T(0,sd*.145,.95)@RX(-sd*.75))
    b.obj('well',M,.012)
def fire(x,y):
    M=T(x,y,Z(x,y));b=B();KEEP.append((x,y,.82))
    for i in range(10):a=i*.628;b.ball(.075,[STONE,STONEL][i%2],T(.25*math.cos(a),.25*math.sin(a),.03)@SC(1,1,.75),8)
    for i in range(5):a=i*1.256;b.rod((.17*math.cos(a),.17*math.sin(a),.02),(0,0,.26),.03,WOODD)
    for i,(r,h,m) in enumerate(((.10,.42,FIRE),(.065,.30,FIREY))):b.lathe([(.02,.06),(r,.13),(r*.75,.22),(r*.3,h*.8),(.002,h)],m,T(0,-.03*i,0),12)
    for a in(2.5,.65,-1.9+.2):
        Q=RZ(a)@T(.62,0,0);b.rod(tuple(Q@Vector((0,-.32,.1))),tuple(Q@Vector((0,.32,.1))),.085,WOODL,12)
    b.obj('fire',M,.01);l=bpy.data.lights.new('fl','POINT');l.energy=35;l.color=(1,.5,.18);l.shadow_soft_size=.12;o=bpy.data.objects.new('fl',l);o.location=(x,y-.05,Z(x,y)+.42);ROOT.objects.link(o)
def light(x,y):
    M=T(x,y,Z(x,y)-.03);b=B();KEEP.append((x,y,.62))
    for i in range(14):a=i*.45;b.ball(.17+.04*(i%3),[STONE,STONEL][i%2],T(.46*math.cos(a),.46*math.sin(a),.0)@SC(1,1,.8),7)
    pr=[(.36-.15*i/18,.1+i*.115) for i in range(19)];b.lathe(pr,WHITE,ms=[WHITE]*4+[RED]*4 and [WHITE,WHITE,WHITE,RED,RED,RED],n=28,cap=False);zt=pr[-1][1]
    b.lathe([(.22,zt-.03),(.33,zt+.03),(.33,zt+.07),(.0,zt+.07)],WHITE,n=24,cap=False)
    for i in range(14):a=i*6.283/14;b.rod((.31*math.cos(a),.31*math.sin(a),zt+.06),(.31*math.cos(a),.31*math.sin(a),zt+.21),.01,IRON,5)
    b.lathe([(.305,zt+.2),(.318,zt+.212),(.305,zt+.225)],IRON,n=24,cap=False);b.cyl(.15,.28,mat('beam','#FFE08A',.3,emit=9),T(0,0,zt+.07),16)
    for i in range(8):a=i*.785;b.rod((.17*math.cos(a),.17*math.sin(a),zt+.07),(.17*math.cos(a),.17*math.sin(a),zt+.36),.011,IRON,5)
    b.lathe([(.24,zt+.35),(.2,zt+.43),(.09,zt+.55),(.02,zt+.6),(.02,zt+.72)],RED,n=24);b.ball(.03,YEL,T(0,0,zt+.73),8)
    b.box(.2,.06,.36,WOODL,T(-.06,-.36,.1)@RX(-.07));b.box(.15,.08,.31,BLUE,T(-.06,-.362,.1)@RX(-.07));b.box(.1,.06,.13,GLOW,T(-.04,-.275,.95)@RX(-.07));b.box(.1,.06,.13,GLOW,T(-.04,-.232,1.45)@RX(-.07));b.obj('light',M,.008)
def duck(x,y,rot,s=1):
    b=B();b.ball(.09,WHT,SC(1.35,.9,.75),12);b.ball(.05,WHT,T(.1,0,.1),10);b.ball(.022,ORG,T(.155,0,.095)@SC(1.4,1,.5),8);b.ball(.045,WHT,T(-.12,0,.04)@SC(1.3,.7,.7),8);b.obj('duck',T(x,y,pz+.03)@RZ(rot)@SC(s),0)
def sheep(x,y,rot,s=1):
    b=B();[b.ball(.075,CLOTH,T(R.uniform(-.1,.1),R.uniform(-.06,.06),.19+R.uniform(-.03,.05)),10) for _ in range(16)];b.ball(.055,IRON,T(.18,0,.25)@SC(1.2,.85,1),10);[b.rod((a,c,0),(a,c,.14),.016,IRON,6) for a in(-.09,.09) for c in(-.05,.05)];b.obj('sheep',T(x,y,Z(x,y))@RZ(rot)@SC(s),0)

# ---------- превращения: десять одинаковых становятся одним красивым ----------
def pmat(name,rough=.45,tr=.3):
    if name in MS:return MS[name]
    m=vcmat(name,rough,.06,30);n=m.node_tree.nodes;l=m.node_tree.links;t=n.new('ShaderNodeBsdfTranslucent');mx=n.new('ShaderNodeMixShader');mx.inputs['Fac'].default_value=tr
    a=[q for q in n if q.type=='ATTRIBUTE'][0];l.new(a.outputs['Color'],t.inputs['Color']);l.new(n['Principled BSDF'].outputs['BSDF'],mx.inputs[1]);l.new(t.outputs['BSDF'],mx.inputs[2]);l.new(mx.outputs['Shader'],n['Material Output'].inputs['Surface']);MS[name]=m;return m
class Petals:
    def __init__(s):s.v=[];s.c=[];s.f=[]
    def add(s,th,ha,prof,c0,c1,nu=13,nv=13,point=2.6,ruf=0,edge=0,tw=0,seed=0):
        """лепесток — сектор поверхности вращения: prof(v)->(r,z); ha — полуширина в радианах"""
        o=len(s.v);
        for j in range(nv):
            vv=j/(nv-1)
            for i in range(nu):
                u=2*i/(nu-1)-1;v=vv*(1-.30*abs(u)**point);wd=ha*(math.sin(math.pi*(.16+.62*vv))**.8)
                rr,z=prof(v);rr+=edge*abs(u)**2.5*vv+ruf*vv**3*math.sin(u*7+seed)*.5;z+=ruf*vv**3*math.sin(u*9+seed*2)*.6
                a=th+u*wd+tw*vv;s.v.append((rr*math.cos(a),rr*math.sin(a),z));k=vv**1.3;s.c.append(tuple(c0[q]*(1-k)+c1[q]*k for q in range(3))+(1,))
        for j in range(nv-1):
            for i in range(nu-1):a=o+j*nu+i;s.f.append((a,a+1,a+nu+1,a+nu))
    def obj(s,name,m,M,col=None):
        me=bpy.data.meshes.new(name);me.from_pydata(s.v,[],s.f);me.polygons.foreach_set('use_smooth',np.ones(len(s.f),bool));ca=me.color_attributes.new('Col','FLOAT_COLOR','POINT');ca.data.foreach_set('color',np.array(s.c).ravel());me.materials.append(m);me.update()
        o=bpy.data.objects.new(name,me);o.matrix_world=M;(col or ROOT).objects.link(o);return o
def lc(h):return rgb(h)[:3]
def leaf_big(P,base,ang,L,w,up=.5,c0='#2F6B2C',c1='#5FA544'):
    o=len(P.v);n=13;m=7;a0=lc(c0);a1=lc(c1)
    for j in range(n):
        t=j/(n-1);wd=w*math.sin(math.pi*t**.8)*(1+.10*math.sin(t*34));r=L*t;z=up*L*(t-.95*t*t)
        for i in range(m):
            u=2*i/(m-1)-1;P.v.append((base[0]+math.cos(ang)*r-math.sin(ang)*u*wd,base[1]+math.sin(ang)*r+math.cos(ang)*u*wd,base[2]+z+abs(u)*wd*.45));k=.25+.6*abs(u) if i!=m//2 else 1;P.c.append(tuple(a0[q]*(1-k)+a1[q]*k for q in range(3))+(1,))
    for j in range(n-1):
        for i in range(m-1):a=o+j*m+i;P.f.append((a,a+1,a+m+1,a+m))
def bloom(kind,M,s=1):
    P=Petals();G=2.39996
    if kind=='rose':
        N=36
        for i in range(N):
            t=i/(N-1);top=.035+.60*t**1.25;H=.60-.26*t**1.5;cu=max(0,t-.28)*.34
            prof=lambda v,top=top,H=H,cu=cu,t=t:(.02+.05*t+top*(v**(1.5-.75*t)),H*math.sin(min(1.0,v*1.02)*math.pi*(.5+.13*t))-cu*max(0,v-.72)**2*7+.05*(1-t))
            P.add(i*G,1.3-.42*t,prof,lc('#4A0210'),lc('#A8081F') if t<.5 else lc('#C41230'),edge=.05*t,seed=i,ruf=.03*t)
    elif kind=='peony':
        N=95
        for i in range(N):
            t=i/(N-1);top=.03+.66*t**.85;H=.50-.30*t**2.2
            prof=lambda v,top=top,H=H,t=t:(.02+top*(v**(1.15-.35*t)),H*math.sin(v*math.pi*(.5+.05*t))+.03*(1-t))
            P.add(i*G+.3*math.sin(i),.62+.12*math.sin(i*1.7) if t<.72 else .62,prof,lc('#B5215F'),lc('#F58FB2') if i%3 else lc('#FFB9CF'),nu=17,nv=11,ruf=.075*(1-.4*t),point=3,seed=i*1.3)
    elif kind=='mum':
        N=330
        for i in range(N):
            t=i/(N-1);top=.02+.66*t**.8;H=.52-.50*t**1.7;inc=(1-t)
            prof=lambda v,top=top,H=H,inc=inc,t=t:(.02+top*math.sin(v*math.pi*(.5+.22*inc))*(1),H*(v**.8)+.10*t*max(0,v-.7)*2)
            P.add(i*G,(.10+.26*(1-t)**3),prof,lc('#A8460A'),lc('#F5A818') if i%4 else lc('#FFC840'),nu=5,nv=9,point=2,edge=-.02)
    elif kind=='sun':
        for ring,(n,l,z0) in enumerate(((21,.72,.02),(21,.66,.05),(21,.58,.08))):
            for i in range(n):
                prof=lambda v,l=l,z0=z0:(.26+(l-.26)*v,z0+.10*math.sin(v*2.6))
                P.add((i+ring/3)*6.283/n,.20,prof,lc('#D06A04'),lc('#FFB60F'),nu=5,nv=9,point=1.6,edge=0)
        D=mat('seed','#4A2C16',.9);b=B();b.ball(.3,D,T(0,0,.03)@SC(1,1,.32),24)
        for i in range(230):q=.285*math.sqrt(i/230);a=i*G;b.ball(.0135,[mat('sd1','#7A4A1E',.8),mat('sd2','#C98524',.7)][i%5==0],T(q*math.cos(a),q*math.sin(a),.03+.096*math.sqrt(max(0,1-(q/.3)**2)))@SC(1,1,1.6),6)
        b.obj('disk',M@SC(s),0)
    P.obj('bloom',pmat('petal',.5,.18),M@SC(s))
def big_flower(x,y,kind='rose',s=1.0,h=.95,side=True):
    z=Z(x,y);KEEP.append((x,y,.45*s));b=B();P=Petals();top=Vector((x,y-.12*s,z+h*s));tl=.78 if kind!='sun' else 1.0
    pts=[Vector((x+.05*math.sin(t*3)*s,y-.12*t*t*s,z+h*s*t)) for t in np.linspace(0,1,12)]
    for p,q in zip(pts,pts[1:]):b.rod(p,q,.038*s,GRN,10)
    b.lathe([(.03,-.12),(.13,-.02),(.17,.05)],GRN,T(*top)@RX(tl)@SC(s),14,cap=False)
    for i in range(7):t=.12+.11*i;p=pts[int(t*11)];leaf_big(P,p,i*2.4+.5,(.62-.03*i)*s,.17*s,.55)
    for i in range(5 if kind!='sun' else 0):leaf_big(P,(top.x,top.y+.02,top.z-.04*s),i*1.2566+.3,.5*s,.08*s,.1)
    P.obj('lv',pmat('leafb',.5,.2),Matrix());b.obj('st',bev=0);bloom(kind,T(*top)@RX(tl)@RZ(.4),s)
    if side:
        for dx,dy,hh,ss,tz in((-.42,-.05,.5,.42,.5),(.44,.02,.62,.5,-.5)):
            q=Vector((x+dx*s,y+dy*s-.08*s,z+hh*s));b=B();b.rod((x+dx*.15*s,y,z),q,.022*s,GRN,8);b.obj('st',bev=0);bloom(kind,T(*q)@RY(-tz*.6)@RX(.7),s*ss)
def grand(x,y,kind='oak',s=1.0,clear=None):
    """одно большое старое дерево с фонариками вместо десяти маленьких"""
    z=Z(x,y);KEEP.append((x,y,.6*s));b=B();rr=random.Random(5);tips=[]
    def limb(p,d,r,n,dep):
        for i in range(n):
            q=p+d*.15*s;b.rod(p,q,r,WOOD if dep<2 else WOODD,10);b.ball(r*1.02,WOOD if dep<2 else WOODD,T(*q),8);p=q;d=(d+Vector((rr.gauss(0,.13),rr.gauss(0,.13),.05))).normalized();r*=.93
        if dep==3 or r<.02*s:tips.append(p);return
        for k in range(3 if dep else 5):
            a=k*(6.283/(3 if dep else 5))+rr.uniform(-.4,.4);e=Vector((math.cos(a),math.sin(a),.55 if dep else .75));limb(p,(d*.45+e*.8).normalized(),r*.68,max(2,4-dep),dep+1)
    limb(Vector((x,y,z-.05)),Vector((.05,0,1)),.22*s,8,0)
    for i in range(9):a=i*.698;b.rod((x+.46*s*math.cos(a),y+.46*s*math.sin(a),z-.05),(x+.10*s*math.cos(a),y+.10*s*math.sin(a),z+.34*s),.055*s,WOOD,8)
    P=[];N=[];ms,dk=([L1,L2,L3],LD) if kind=='oak' else ([B1,B2,B2],BD)
    cen=sum(tips,Vector())/len(tips);hid=lambda q:clear and abs(q[0]-x+.1*s)<.78*s and q[1]<y-.02*s and q[2]<z+2.02*s
    tips=[t for t in tips if not hid(t)]
    for p in tips:
        r=.33*s*rr.uniform(.85,1.2);p=p+(p-cen)*.12;b.ball(r*.72,dk,T(*p)@SC(1,1,.8),10);n=330;q=NR.normal(0,1,(n,3));q/=np.linalg.norm(q,axis=1,keepdims=True);P.append(np.array(p)+q*(r*NR.uniform(.75,1.08,n))[:,None]*[1.05,1.05,.8]);N.append(q)
    P=np.vstack(P);N=np.vstack(N)
    if clear:kp=~((abs(P[:,0]-x+.1*s)<.72*s)&(P[:,1]<y-.0*s)&(P[:,2]<z+1.98*s));P=P[kp];N=N[kp]
    h=(P[:,2]-P[:,2].min())/np.ptp(P[:,2]);mi=np.where(NR.random(len(P))<h*.85,1,0);mi=np.where((h>.55)&(NR.random(len(P))<.35),2,mi);b.obj('gt',bev=0);cards('gl',P,N,.12*s,ms,mi,col=ROOT)
    b=B();lo=sorted(tips,key=lambda p:p.y)[:9 if not clear else 14]
    if clear:lo=[p for p in lo if abs(p.x-x+.1*s)>.8*s]
    for i,p in enumerate(lo):
        L=.34*s+.12*s*(i%3);q=p+Vector((0,-.18*s,-.12*s));b.rod(q,q-Vector((0,0,L)),.006,IRON,5);lantern(b,T(q.x,q.y,q.z-L-.15*s)@SC(1.15*s),mat('glow2','#FFD27A',.4,emit=9))
    b.obj('lan',bev=0)
def falls(x,y,s=1.0):
    """скалы → водопад: подкова уступов, вода широкой лентой, пена и озерцо"""
    z=Z(x,y);KEEP.append((x,y,1.55*s));rr=random.Random(4);CRG=mat('crag','#8C7258',.95,var=.22,scale=4,bump=.5);CRL=mat('cragl','#A8937A',.95,var=.2,scale=4,bump=.5);H=2.15*s
    def rock(px,py,pz,r,sz,m):
        q=B();q.ball(1,m,n=9);q.v=[tuple(c*(1+.2*math.sin(j*2.3+px*7)+.08*math.cos(j*5.1+pz*9)) for c in p) for j,p in enumerate(q.v)];q.sm=[False]*len(q.f);q.obj('fr',T(px,py,pz)@RZ(rr.random()*6)@SC(r,r*rr.uniform(.8,1.1),r*sz),.01)
    for i in range(46):  # стена-подкова
        a=math.pi*(-.06+1.12*i/45);R0=1.15*s;px=x+R0*math.cos(a)*1.12;py=y+R0*math.sin(a)*.55
        cen=abs(math.cos(a));top=H*(1.0 if cen<.62 else 1.13-.62*(cen-.62)/.38)
        k=0;zz=z-.1
        while zz<z+top-.12:
            r=(.36-.07*(zz-z)/H)*s*rr.uniform(.85,1.15);dn=.0 if cen<.62 else rr.uniform(-.12,.12);rock(px+rr.uniform(-.05,.05),py+dn+.13*(zz-z)/H,zz,r,1.0,CRL if rr.random()<.35 else CRG);zz+=r*.95
    # вода: лента через кромку вниз
    W0=.70*s;n=46;m=60;v=[];f=[];c=[];yb=y+.36*s
    for j in range(m):
        t=j/(m-1)
        for i in range(n):
            u=2*i/(n-1)-1;arc=.16*s*(1-u*u)
            if t<.16:yy=yb+.55*s*(1-t/.16)*.6+arc*.2;zz=z+H*1.02
            else:k=(t-.16)/.84;yy=yb+arc*.2-.30*s*math.sqrt(k);zz=z+H*1.02*(1-k**1.25)
            st=.5+.5*math.sin(u*31+2*math.sin(u*9));yy-=.028*s*st;v.append((x+u*W0*(1+.10*t),yy,zz));e=.5*st+.35*max(0,t-.6)/.4+.25*(abs(t-.17)<.06);e=min(1,e);a0=lc('#4DB9CC');a1=(1,1,1);c.append(tuple(a0[q]*(1-e)+a1[q]*e for q in range(3))+(1,))
    P=Petals();P.v=v;P.c=c;P.f=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(m-1) for i in range(n-1)];P.obj('fall',pmat('fallw',.25,.25),Matrix())
    b=B();N=40;b.add([(x+1.0*s*math.cos(i*6.283/N),y-.18*s+.62*s*math.sin(i*6.283/N),z+.055) for i in range(N)],[tuple(range(N))],mat('pool','#3FB2C2',.08));b.obj('pool',bev=0)
    FO=mat('foam','#FFFFFF',1,trans=.4);b=B()
    for i in range(110):u=rr.uniform(-1,1);b.ball(rr.uniform(.03,.10)*s,FO,T(x+u*W0*1.12,yb-.33*s+rr.gauss(0,.07)*s-.05*s,z+.06+abs(rr.gauss(0,.07))*s),8)
    b.obj('foam',bev=0)
    for i in range(24):a=math.pi+math.pi*i/23;rock(x+1.05*s*math.cos(a),y-.18*s+.66*s*math.sin(a),z+.02,rr.uniform(.08,.15)*s,.8,STONE if i%2 else STONEL)
    for q in(-1,1):
        put(PINE,T(x+q*1.12*s,y+.62*s,z+H*.88)@SC(.62*s));put(PINE,T(x+q*.92*s,y+.80*s,z+H*1.02)@SC(.5*s));put(BUSH,T(x+q*.86*s,y+.30*s,z+H*1.06)@SC(.9*s));put(BUSH,T(x+q*1.30*s,y+.1*s,z+H*.55)@SC(.9*s))
def bridge(x,y,rot=0,L=3.2,s=1.0,z0=None):
    """причалы → ажурный мост: белокаменная арка, перила, фонари, цветы"""
    z0=.42 if z0 is None else z0;M=T(x,y,0)@RZ(rot);b=B();w=.40*s;rise=.62*s;zf=lambda t:z0+rise*math.sin(math.pi*t);n=30;MB=mat('marble','#FBF1DE',.45,var=.05,scale=4)
    for i in range(n):
        t=(i+.5)/n;p=(0,-L*i/n,zf(i/n));q=(0,-L*(i+1)/n,zf((i+1)/n));ang=math.atan2(q[2]-p[2],L/n)
        b.box(2*w,L/n*.93,.055,WOODL if i%2 else mat('wl2','#C99762',.7,var=.15,scale=9),T(0,-L*t,zf(t)-.03)@RX(-ang))
    for sx in(-1,1):
        X=sx*(w+.02);N=36
        for k in range(N):  # каменная арка сбоку
            t0,t1=k/N,(k+1)/N;lo=lambda t:-.25+(z0+rise-.02+.25-.16)*math.sin(math.pi*min(1,max(0,(t-.07)/.86)))**.62 if .07<t<.93 else -.25
            v=[]
            for xx in(X-.05,X+.05):v+=[(xx,-L*t0,lo(t0)),(xx,-L*t1,lo(t1)),(xx,-L*t1,zf(t1)+.03),(xx,-L*t0,zf(t0)+.03)]
            b.add(v,[(0,1,2,3),(7,6,5,4),(3,2,6,7),(0,4,5,1)],MB)
        pts=[(X,-L*t,zf(t)+.34*s) for t in np.linspace(0,1,40)]
        for p,q in zip(pts,pts[1:]):b.beam(p,q,.06,MB,.045)
        for k in range(33):
            t=k/32;b.lathe([(.014,0),(.026,.08*s),(.013,.16*s),(.022,.25*s),(.014,.33*s)],MB,T(X,-L*t,zf(t)+.02),8)
        for t in(0.0,.25,.5,.75,1.0):
            b.box(.11,.11,.42*s,MB,T(X,-L*t,zf(t)));b.box(.15,.15,.03,MB,T(X,-L*t,zf(t)+.42*s));b.rod((X,-L*t,zf(t)+.44*s),(X,-L*t,zf(t)+.70*s),.013,IRON,6);lantern(b,T(X,-L*t,zf(t)+.68*s)@SC(1.35),mat('glow2','#FFD27A',.4,emit=9))
        rr=random.Random(sx)
        for k in range(70):
            t=rr.random();b.ball(rr.uniform(.022,.04),[PINK,WHT,L2,L1,PINK][k%5],T(X+sx*.04,-L*t,zf(t)+.34*s-rr.uniform(0,.12)),7)
    b.obj('bridge',M,.004)
def manor(x,y,rot=-.3,s=1.0):
    """домики → усадьба: большой дом, поперечное крыло и башня"""
    global KEEP
    house(x-.15*s,y,rot,1.18*s);M=T(x-.15*s,y,Z(x,y))@RZ(rot)@SC(s)
    b=B();q=M@T(1.02,.18,0);b.box(.98,1.25,.16,STONE,T(1.02,.05,-.06));b.box(.9,1.18,1.12,PLAST,T(1.02,.05,.08));zt=1.2
    for sy in(-1,1):b.add([(1.02-.45,.05+sy*.59,zt),(1.02+.45,.05+sy*.59,zt),(1.02,.05+sy*.59,zt+.6)],[(0,1,2) if sy<0 else (2,1,0)],PLAST)
    for sx in(-1,1):b.box(.08,.08,1.12,WOOD,T(1.02+sx*.45,.05-.59,.08))
    b.beam((.57,-.545,zt),(1.47,-.545,zt),.07,WOOD);b.beam((1.02,-.545,zt),(1.02,-.545,zt+.6),.05,WOOD);b.beam((.57,-.545,.62),(1.47,-.545,.62),.05,WOOD);window(b,T(1.02,-.55,.72));window(b,T(1.02,-.55,.17),.3,.32);window(b,T(1.48,.1,.72)@RZ(1.5708),.26);window(b,T(1.48,.1,.17)@RZ(1.5708),.26)
    roof(b,1.18,.9,.6,zt,M=M@T(1.02,.05,0)@RZ(1.5708)) if False else None
    b.obj('wing',M);b=B();roof(b,1.18,.9,.6,zt,M=M@T(1.02,.05,0)@RZ(1.5708));b.obj('wr',M@T(1.02,.05,0)@RZ(1.5708))
    b=B();tx,ty=-1.12,.18;b.lathe([(.44,-.08),(.42,.16)],STONE,T(tx,ty,0),20);b.lathe([(.38,.1),(.36,1.75),(.42,1.82),(.42,1.9)],PLAST,T(tx,ty,0),24)
    for zz in(.72,1.32):b.lathe([(.385,zz),(.40,zz+.02),(.385,zz+.05)],WOOD,T(tx,ty,0),24,cap=False)
    for a,zz in((-.25,.95),(-.25,1.42),(.75,1.42),(-1.1,1.42)):window(b,T(tx,ty,zz)@RZ(a)@T(0,-.372,0)@SC(.72),.22,.28)
    for i in range(11):  # чешуя конусной крыши
        t=i/11;rr0=.54*(1-t)+.02;n=max(5,int(34*(1-t)))
        for k in range(n):a=(k+.5*(i%2))*6.283/n;b.lathe([(.055,0),(.05,.13)],[RED,REDL,TILE][(i*3+k)%3],T(tx,ty,1.86+t*1.0)@RZ(a)@T(0,-rr0,0)@RX(-.48)@SC(1,.35,1),8)
    b.lathe([(.50,1.86),(.01,2.86)],WOODD,T(tx,ty,0),24);b.rod((tx,ty,2.84),(tx,ty,3.16),.012,IRON,6);b.add([(tx,ty,3.15),(tx,ty,3.0),(tx+.24,ty-.03,3.08)],[(0,1,2)],YEL);b.obj('tower',M,.006);KEEP.append((x,y,1.55*s))

# ---------- гости, участок, дела с друзьями, цели ----------
def bunting(b,p,q,sag=.22,n=9,sz=.085,bulbs=True):
    p,q=Vector(p),Vector(q);f=lambda t:p.lerp(q,t)-Vector((0,0,sag*4*t*(1-t)));C5=[RED,YEL,BLUE,CLOTH,PINK]
    for i in range(20):b.rod(f(i/20),f((i+1)/20),.006,CLOTH,5)
    d=(q-p).normalized()
    for i in range(n):
        c=f((i+.5)/n);b.add([tuple(c-d*sz*.55),tuple(c+d*sz*.55),tuple(c-Vector((0,.01,sz*1.4)))],[(0,1,2)],C5[i%5])
        if bulbs:b.ball(.022,mat('glow2','#FFD27A',.4,emit=9),T(*f((i+1)/n)),8)
def bench(x,y,rot=.2):
    M=T(x,y,Z(x,y))@RZ(rot);b=B();KEEP.append((x,y,.5))
    for i in range(3):b.box(1.1,.085,.035,WOODL,T(0,-.12+i*.1,.26))
    for i in range(3):b.box(1.1,.03,.075,WOODL,T(0,.17+.03*i,.36+i*.1)@RX(-.25))
    for q in(-1,1):b.box(.05,.34,.045,WOOD,T(q*.45,0,.215));b.box(.05,.05,.24,WOOD,T(q*.45,-.13,-.01));b.beam((q*.45,.13,-.01),(q*.45,.25,.62),.05,WOOD);b.box(.05,.34,.03,WOOD,T(q*.5,.0,.42));b.box(.04,.04,.17,WOOD,T(q*.5,-.13,.26))
    b.box(.2,.19,.09,mat('pil','#E76B95',.85),T(-.28,.1,.3)@RX(-.3));b.box(.2,.19,.09,BLUE,T(.22,.1,.3)@RX(-.3));b.obj('bench',M,.014)
def table(x,y,rot=.15,pav=False):
    M=T(x,y,Z(x,y))@RZ(rot);b=B();KEEP.append((x,y,1.05))
    b.box(1.35,.62,.04,WOODL,T(0,0,.42));b.box(1.4,.36,.008,CLOTH,T(0,0,.461))
    for sx in(-1,1):b.beam((sx*.5,-.22,0),(sx*.5,.18,.42),.05,WOOD);b.beam((sx*.5,.22,0),(sx*.5,-.18,.42),.05,WOOD)
    for sy in(-1,1):b.box(1.3,.2,.035,WOODL,T(0,sy*.52,.24));[b.box(.05,.16,.24,WOOD,T(q*.5,sy*.52,0)) for q in(-1,1)]
    b.cyl(.15,.02,WHITE,T(-.05,0,.47),18);b.lathe([(.12,.49),(.13,.56),(.11,.6),(0,.61)],mat('pie','#D9973F',.7,var=.2,scale=9),T(-.05,0,0),18)
    for i in range(6):b.ball(.02,RED,T(-.05+.07*math.cos(i),.07*math.sin(i),.615),6)
    for i,(a,c) in enumerate(((-.5,-.18),(-.5,.18),(.0,-.21),(.0,.21),(.48,-.18),(.48,.18))):b.cyl(.075,.012,[WHITE,BLUE][i%2],T(a,c,.47),14);b.lathe([(.022,.0),(.028,.07)],[YEL,RED,BLUE][i%3],T(a+.12,c*.8,.47),10)
    b.lathe([(.03,0),(.06,.04),(.05,.1),(.03,.14)],BLUE,T(.3,0,.47),14);[b.ball(.035,[PINK,WHT,YEL,RED][i%4],T(.3+.045*math.cos(i*1.6),.045*math.sin(i*1.6),.65+.02*(i%2)),8) for i in range(5)]
    b.cyl(.1,.05,THATCH,T(-.32,.02,.47),14);[b.ball(.036,[RED,ORG,GRN][i%3],T(-.32+.05*math.cos(i*1.26),.02+.05*math.sin(i*1.26),.535),8) for i in range(5)]
    if pav:
        P4=[(-.95,-.8),(.95,-.8),(.95,.8),(-.95,.8)]
        for a,c in P4:b.cyl(.035,1.45,WOOD,T(a,c,0),10);b.ball(.05,YEL,T(a,c,1.47),10);b.lathe([(.12,0),(.14,.12)],WOODL,T(a,c,0),12);[b.ball(.05,[L2,PINK,L1][i%3],T(a+.08*math.cos(i),c+.08*math.sin(i),.15+.03*(i%2)),8) for i in range(6)]
        for i in range(4):bunting(b,(*P4[i],1.42),(*P4[(i+1)%4],1.42))
        bunting(b,(*P4[0],1.42),(*P4[2],1.42),.3);bunting(b,(*P4[1],1.42),(*P4[3],1.42),.3)
    b.obj('table',M,.008)
def gazebo(x,y,rot=.2,s=1.0):
    """беседка для своих: восемь колонн, купол, гирлянды, стол внутри"""
    M=T(x,y,Z(x,y))@RZ(rot)@SC(s);b=B();KEEP.append((x,y,1.1*s));MB=mat('marble','#FBF1DE',.45,var=.05,scale=4);r=.88
    b.lathe([(1.08,-.05),(1.08,.07),(1.0,.07),(1.0,.15),(0,.15)],STONEL,n=8,sm=False,cap=False)
    pts=[(r*math.cos(math.pi/8+i*math.pi/4),r*math.sin(math.pi/8+i*math.pi/4)) for i in range(8)]
    for i,(a,c) in enumerate(pts):
        b.lathe([(.06,.15),(.045,.2),(.04,1.15),(.065,1.22)],MB,T(a,c,0),12);e=pts[(i+1)%8];b.beam((a,c,1.24),(e[0],e[1],1.24),.09,MB)
        if i not in(5,):
            b.beam((a,c,.46),(e[0],e[1],.46),.04,MB)
            for k in range(1,6):t=k/6;b.rod((a+(e[0]-a)*t,c+(e[1]-c)*t,.15),(a+(e[0]-a)*t,c+(e[1]-c)*t,.46),.014,MB,6)
        bunting(b,(a,c,1.2),(e[0],e[1],1.2),.1,3,.07)
    for i in range(9):
        t=i/9;q0=1.05*math.cos(t*1.45)+.02;zz=1.28+.78*math.sin(t*1.5);n=max(6,int(46*math.cos(t*1.45)))
        for k in range(n):a=(k+.5*(i%2))*6.283/n;b.lathe([(.068,0),(.06,.17)],[BLUE,mat('teal','#3E97A6',.6),mat('teal2','#28697B',.6)][(i+k*2)%3],RZ(a)@T(0,-q0,zz)@RX(-.35-t*.9)@SC(1,.3,1),8)
    b.lathe([(1.0,1.27),(.85,1.62),(.5,1.95),(.05,2.08)],WOODD,n=24);b.lathe([(.05,2.05),(.09,2.12),(.03,2.2),(.01,2.36)],YEL,n=14)
    b.cyl(.05,.3,WOOD,T(0,0,.15),10);b.cyl(.3,.03,WOODL,T(0,0,.45),20);b.lathe([(.025,0),(.05,.04),(.03,.12)],WHITE,T(0,0,.48),12);[b.ball(.04,[PINK,WHT,RED][i%3],T(.045*math.cos(i*1.6),.045*math.sin(i*1.6),.63),8) for i in range(4)];lantern(b,T(0,0,.98)@SC(1.5),mat('glow2','#FFD27A',.4,emit=9))
    b.obj('gazebo',M,.006)
def sign(x,y,n=4,s=1.0):
    """указатель: каждая стрелка — друг, у которого был в гостях"""
    M=T(x,y,Z(x,y))@SC(s);b=B();KEEP.append((x,y,.3*s));b.box(.075,.075,1.35,WOOD,T(0,0,-.05));b.lathe([(.075,1.3),(.002,1.42)],WOOD,RZ(.785),4,sm=False)
    for i in range(n):
        m=[YEL,BLUE,REDL,GRN,PINK][i%5];d=1 if i%2==0 else -1;z=1.12-i*.21;Q=T(0,-.05,z)@RZ([.12,-.15,-.22,.2,.05][i%5])@RY([.03,-.04,.05,-.02,0][i%5]);w=.075;L=.5
        p=[(-.12*d,w),(L*d,w),((L+.13)*d,0),(L*d,-w),(-.12*d,-w)];v=[(a,-.02,c) for a,c in p]+[(a,.02,c) for a,c in p];f=[(0,1,2,3,4),(9,8,7,6,5)]+[(k,(k+1)%5,(k+1)%5+5,k+5) for k in range(5)];b.add(v,f,m,Q)
        for k in range(3):b.box(.09,.006,.018,WHITE,Q@T(d*(.06+.13*k),-.025,-.01))
    for i in range(6):b.ball(.055,[STONE,STONEL][i%2],T(.12*math.cos(i),.12*math.sin(i),0)@SC(1,1,.7),8)
    b.obj('sign',M,.008)
def treehouse(x,y,s=1.0):
    """домик на дереве: стоит на старом дубе, для гостей"""
    grand(x,y,'oak',s,True);z=Z(x,y);M=T(x-.10*s,y-.85*s,z+.86*s)@RZ(-.15)@SC(s*.92);b=B()
    for i in range(9):b.box(1.25,.1,.04,WOODL,T(0,-.42+i*.108,0))
    for q in(-1,1):b.beam((q*.45,.0,0),(q*.1,.72,-.55),.055,WOOD);b.beam((q*.5,-.35,0),(q*.12,.72,-.66),.05,WOOD)
    b.box(.72,.56,.55,WOODL,T(.08,.14,.04));[b.box(.735,.575,.012,WOOD,T(.08,.14,.1+k*.09)) for k in range(5)]
    for sy in(-1,1):b.add([(.08-.36,.14+sy*.28,.59),(.08+.36,.14+sy*.28,.59),(.08,.14+sy*.28,.95)],[(0,1,2) if sy<0 else (2,1,0)],WOODL)
    for sd in(-1,1):
        for i in range(5):b.box(.13,.86,.035,[REDL,RED,TILE][i%3],T(.08+sd*(.06+i*.098),.12,.985-i*.095)@RY(sd*.77))
    b.box(.22,.03,.36,BLUE,T(-.08,-.145,.05));b.box(.17,.03,.17,GLOW,T(.25,-.145,.25));b.box(.012,.04,.17,WOOD,T(.25,-.15,.25));b.box(.17,.04,.012,WOOD,T(.25,-.15,.33));b.ball(.055,GLOW,T(.08,-.15,.74)@SC(1,.4,1),12)
    P=[(-.6,-.45),(-.2,-.45),(.2,-.45),(.6,-.45),(.6,0),(-.6,0)]
    for a,c in P:b.box(.035,.035,.3,WOOD,T(a,c,.02))
    for p,q in((P[0],P[3]),(P[3],P[4]),(P[0],P[5])):b.beam((*p,.3),(*q,.3),.03,WOODL);b.beam((*p,.17),(*q,.17),.018,WOODL)
    for q in(-.09,.09):b.rod((-.45+q,-.5,.03),(-.6+q,-.74,-.92),.014,THATCH,6)
    for k in range(8):t=(k+.6)/8.3;b.rod((-.45-.15*t-.1,-.5-.24*t,.03-.93*t),(-.45-.15*t+.1,-.5-.24*t,.03-.93*t),.016,WOODL,6)
    bunting(b,(-.6,-.46,.42),(.6,-.46,.42),.06,7,.075);b.obj('th',M,.006)
def arch(x,y,rot=0,s=1.0):
    """калитка с аркой из роз"""
    M=T(x,y,Z(x,y))@RZ(rot)@SC(s);b=B();KEEP.append((x,y,.35));rr=random.Random(2);W=.42
    f=lambda t:(-W,0,t/.32*.85) if t<.32 else ((W,0,(1-t)/.32*.85) if t>.68 else (-W*math.cos((t-.32)/.36*math.pi),0,.85+.42*math.sin((t-.32)/.36*math.pi)))
    for yy in(-.11,.11):
        p=[Vector(f(k/40))+Vector((0,yy,0)) for k in range(41)]
        for a,c in zip(p,p[1:]):b.rod(a,c,.022,WHITE,8)
    for k in range(17):q=Vector(f(k/16));b.rod(q+Vector((0,-.11,0)),q+Vector((0,.11,0)),.013,WHITE,6)
    for _ in range(330):q=f(rr.random());b.ball(rr.uniform(.03,.055),[L1,L2,L1,L3][rr.randrange(4)],T(q[0]+rr.gauss(0,.05),rr.uniform(-.15,.13),q[2]+rr.gauss(0,.05)+.01)@Euler((rr.random()*3,rr.random()*3,0)).to_matrix().to_4x4()@SC(1.4,.7,.3),7)
    for q in(-1,1):b.box(.05,.05,.5,WHITE,T(q*W,-.02,0));H=T(q*W,-.02,0)@RZ(-q*.95 if q>0 else .95);[b.box(.05,.02,.36+.06*math.sin(i*.9),WHITE,H@T(-q*(.05+i*.07),0,.06)) for i in range(5)];b.box(.34,.03,.03,WHITE,H@T(-q*.19,.015,.14));b.box(.34,.03,.03,WHITE,H@T(-q*.19,.015,.32))
    b.obj('arch',M,0)
    for i in range(34):
        q=f(rr.random());P=Petals();N=13;c=[('#8E0A24','#E0304A'),('#C4446F','#FFB3C8'),('#E8C9A8','#FFF4E2')][i%3]
        for k in range(N):
            t=k/(N-1);P.add(k*2.4,1.2-.4*t,(lambda v,t=t:(.02+(.1+.5*t)*v**1.2,(.55-.25*t)*math.sin(v*1.75))),lc(c[0]),lc(c[1]),nu=7,nv=6)
        P.obj('r',pmat('petal',.5,.18),M@T(q[0]+rr.gauss(0,.05),-.15+rr.uniform(-.03,.05),q[2]+rr.gauss(0,.045))@Euler((1.1+rr.uniform(-.3,.3),0,rr.uniform(-.5,.5))).to_matrix().to_4x4()@SC(.135))
def green(x,y,rot=.3,s=1.0):
    """теплица: стекло в белой раме, внутри зелень"""
    M=T(x,y,Z(x,y))@RZ(rot)@SC(s);b=B();KEEP.append((x,y,1.0*s));L,D,h,rh=1.5,1.0,.72,.45
    g=bpy.data.materials.get('glass')
    if not g:
        g=bpy.data.materials.new('glass');g.use_nodes=True;n=g.node_tree.nodes;l=g.node_tree.links;a=n.new('ShaderNodeBsdfTransparent');a.inputs[0].default_value=(.86,.97,.96,1);q=n.new('ShaderNodeBsdfGlossy');q.inputs['Roughness'].default_value=.05;mx=n.new('ShaderNodeMixShader');mx.inputs['Fac'].default_value=.13;l.new(a.outputs[0],mx.inputs[1]);l.new(q.outputs[0],mx.inputs[2]);l.new(mx.outputs[0],n['Material Output'].inputs['Surface'])
    b.box(L+.1,D+.1,.2,STONE,T(0,0,-.06));b.box(L-.05,D-.05,.02,SOIL,T(0,0,.14));z0=.14
    sec=lambda X:[(X,-D/2,z0),(X,-D/2,z0+h),(X,0,z0+h+rh),(X,D/2,z0+h),(X,D/2,z0)]
    for k in range(6):
        p=sec(-L/2+k*L/5)
        for a,c in zip(p,p[1:]):b.beam(a,c,.035,WHITE)
    for q in(0,1,2,3,4):b.beam(sec(-L/2)[q],sec(L/2)[q],.04,WHITE)
    for zz in(.4,):[b.beam((-L/2,sy*D/2,z0+zz),(L/2,sy*D/2,z0+zz),.022,WHITE) for sy in(-1,1)]
    for t in(.5,):[b.beam((-L/2,sy*D/4,z0+h+rh/2),(L/2,sy*D/4,z0+h+rh/2),.022,WHITE) for sy in(-1,1)]
    for X in(-L/2,L/2):[b.beam((X,yy,z0),(X,yy,z0+h+rh*(1-abs(yy)/(D/2))),.025,WHITE) for yy in(-.17,.17)]
    A=sec(-L/2);C=sec(L/2)
    for q in range(4):b.add([A[q],C[q],C[q+1],A[q+1]],[(0,1,2,3)],g)
    for E in(A,C):b.add(E,[(0,1,2,3,4)],g)
    rr=random.Random(9)
    for sy in(-1,1):
        b.box(L-.2,.28,.16,WOODL,T(0,sy*.3,z0))
        for i in range(9):
            X=-L/2+.2+i*.138
            if sy<0:
                b.rod((X,sy*.3,z0+.1),(X,sy*.3,z0+.52),.008,WOOD,5);[b.ball(.06,[L1,L2][q%2],T(X+rr.gauss(0,.025),sy*.3+rr.gauss(0,.04),z0+.2+q*.055),7) for q in range(6)];[b.ball(.034,[RED,ORG,YEL][i%3],T(X+rr.gauss(0,.04),sy*.3-.06,z0+.22+q*.1),8) for q in range(3)]
            else:[b.ball(.07,[L1,L2,L3][q%3],T(X+rr.gauss(0,.03),sy*.3+rr.gauss(0,.05),z0+.2+.05*q),7) for q in range(6)];b.ball(.045,[PINK,LIL,WHT][i%3],T(X,sy*.3-.03,z0+.5),8)
    b.obj('green',M,.004)
def fountain(x,y,s=1.0):
    M=T(x,y,Z(x,y))@SC(s);b=B();KEEP.append((x,y,.82*s));MB=mat('marble','#FBF1DE',.45,var=.05,scale=4);WT=mat('pool2','#3FB2C2',.08);FO=mat('foam','#FFFFFF',1,trans=.4)
    b.lathe([(.80,-.05),(.80,.08),(.70,.1),(.68,.22),(.76,.27),(.76,.31),(.66,.31),(.63,.12),(0,.12)],MB,n=40,cap=False);b.cyl(.65,.02,WT,T(0,0,.23),40)
    b.lathe([(.16,.12),(.1,.24),(.07,.42),(.1,.54),(.34,.64),(.38,.70),(.35,.70),(.3,.67),(0,.66)],MB,n=32,cap=False);b.cyl(.33,.012,WT,T(0,0,.675),32)
    b.lathe([(.07,.66),(.045,.78),(.05,.9),(.17,.97),(.2,1.02),(.17,1.02),(0,1.0)],MB,n=24,cap=False);b.cyl(.165,.01,WT,T(0,0,1.0),24)
    WM=mat('jet','#E8FBFF',.15,trans=.5);rr=random.Random(1)
    for n,r0,z0,r1,z1,h in((10,.19,1.02,.30,.69,.04),(16,.37,.70,.56,.25,.05)):
        for i in range(n):
            a=i*6.283/n;p=[]
            for k in range(9):t=k/8;q=r0+(r1-r0)*t;p.append((q*math.cos(a),q*math.sin(a),z0+(z1-z0)*t*t+h*4*t*(1-t)*.6))
            for u,w in zip(p,p[1:]):b.rod(u,w,.013,WM,6)
            b.ball(.03,FO,T(*p[-1]),7)
    for i in range(7):
        a=i*.9;p=[(.13*t*math.cos(a),.13*t*math.sin(a),1.02+.34*4*t*(1-t)*.62+.05*(1-t)) for t in np.linspace(0,1,9)]
        for u,w in zip(p,p[1:]):b.rod(u,w,.012,WM,6)
    b.obj('fountain',M,.004)
APL=((-.52,-.36,1.0),(-.22,-.5,1.24),(.12,-.62,.86),(.42,-.36,1.2),(.62,-.18,.92),(.06,-.44,1.52),(-.16,-.62,.82))
def golden(x,y,s=1.0,apples=APL,tr=True):
    """каждая достигнутая большая цель — золотое яблоко"""
    KEEP.append((x,y,.45*s));G=mat('gold','#F2A900',.22);p=G.node_tree.nodes['Principled BSDF'];p.inputs['Metallic'].default_value=.85;p.inputs['Emission Color'].default_value=rgb('#FFB41F');p.inputs['Emission Strength'].default_value=.55
    t=bpy.data.collections.get('goldtree') or tree('goldtree',[(0,0,1.15,.5),(.36,.1,.98,.35),(-.36,-.05,1.0,.36),(.05,-.34,.95,.34),(-.05,.33,1.05,.35),(.05,0,1.5,.33)],[L1,L2,L3],LD,3000,.12)
    M=T(x,y,Z(x,y)-.02)@SC(s*1.15);b=B()
    if tr:put(t,M)
    for q in apples:
        b.ball(.088,G,T(*q),16);b.rod((q[0],q[1],q[2]+.07),(q[0]+.02,q[1],q[2]+.14),.01,WOODD,5);b.ball(.035,L2,T(q[0]+.05,q[1],q[2]+.12)@SC(1.3,.7,.35),7)
    if apples:b.obj('ap',M,0)
def swan(x,y,z,rot,s=1.0):
    b=B();b.lathe([(.001,-.2),(.07,-.17),(.125,-.05),(.13,.04),(.09,.15),(.03,.21),(.001,.22)],WHT,T(0,0,.045)@RY(-math.pi/2)@SC(.72,1,1),16,cap=False)
    p=[(.15,0,.06),(.21,0,.12),(.215,0,.2),(.18,0,.27),(.175,0,.335),(.21,0,.375),(.25,0,.365)]
    q=[Vector(v) for v in p];q=[q[0]*2-q[1]]+q+[q[-1]*2-q[-2]];o=[]
    for i in range(1,len(q)-2):
        for k in range(6):t=k/6;A_,B_,C_,D_=q[i-1:i+3];o.append(.5*((2*B_)+(C_-A_)*t+(2*A_-5*B_+4*C_-D_)*t*t+(3*B_-A_-3*C_+D_)*t**3))
    for i,c in enumerate(o):b.ball(.042-.014*i/len(o),WHT,T(*c),12)
    b.ball(.04,WHT,T(.245,0,.37)@SC(1.2,.9,.9),12);b.lathe([(.02,0),(.004,.075)],ORG,T(.28,0,.365)@RY(1.75),8);b.ball(.011,IRON,T(.262,-.033,.38),6);b.ball(.011,IRON,T(.262,.033,.38),6)
    for q in(-1,1):b.ball(.1,WHT,T(-.05,q*.075,.1)@RY(.35)@SC(1.75,.42,.72),12)
    b.obj('swan',T(x,y,z)@RZ(rot)@SC(s),0)
def swing(x,y,rot=.25,s=1.0):
    M=T(x,y,Z(x,y))@RZ(rot)@SC(s);b=B();KEEP.append((x,y,.85*s))
    for q in(-1,1):
        for e in(-1,1):b.rod((q*.78,e*.36,-.03),(q*.66,0,1.36),.04,WOOD,10)
        b.rod((q*.74,-.2,.56),(q*.74,.2,.56),.025,WOOD)
    b.rod((-.76,0,1.36),(.76,0,1.36),.045,WOOD,12)
    for c,an in((-.3,.22),(.3,-.16)):
        H=T(c,0,1.34)@RX(an)
        for q in(-.15,.15):b.rod(tuple(H@Vector((q,0,0))),tuple(H@Vector((q,0,-.98))),.011,THATCH,6)
        b.box(.4,.18,.035,[REDL,BLUE][c>0],H@T(0,0,-1.0))
    rr=random.Random(3)
    for i in range(60):X=rr.uniform(-.72,.72);b.ball(rr.uniform(.03,.05),[L1,L2,PINK,L2,WHT][i%5],T(X,rr.gauss(0,.04),1.4+rr.gauss(0,.03)),7)
    b.obj('swing',M,.006)
def bird(x,y,s=1.0):
    M=T(x,y,Z(x,y))@RZ(-.2)@SC(s);b=B();KEEP.append((x,y,.25*s));b.cyl(.035,1.05,WOOD,T(0,0,-.03),10);b.box(.3,.26,.32,mat('mint','#8CCBB5',.7),T(0,0,1.02))
    for sy in(-1,1):b.add([(-.15,sy*.13,1.34),(.15,sy*.13,1.34),(0,sy*.13,1.5)],[(0,1,2) if sy<0 else (2,1,0)],MS['mint'])
    for sd in(-1,1):b.box(.27,.38,.03,RED,T(sd*.095,0,1.41)@RY(sd*.82))
    b.cyl(.058,.02,IRON,T(0,-.128,1.2)@RX(math.pi/2),16);b.rod((0,-.12,1.1),(0,-.22,1.1),.012,WOOD,6)
    for a,c,z,m,d in((.0,-.2,1.155,BLUE,-1),(.13,-.05,1.55,YEL,1)):b.ball(.05,m,T(a,c,z)@SC(1.25,.9,1),12);b.ball(.036,m,T(a+d*.045,c,z+.05),10);b.lathe([(.011,0),(.001,.03)],ORG,T(a+d*.078,c,z+.05)@RY(d*1.57),6);b.box(.075,.03,.01,m,T(a-d*.08,c,z)@RY(d*.4))
    for i in range(7):b.ball(.05,[L1,L2,PINK][i%3],T(.1*math.cos(i),.1*math.sin(i),.03),8)
    b.obj('bird',M,.008)
ITEMS={'hut':lambda:hut(.15,.95),'house':lambda:house(.15,.95),'garden':lambda:garden(-1.2,-2.55,-.12),'mill':lambda:mill(-2.7,1.6,-.2),'shop':lambda:shop(-2.45,-1.4),
'pier':lambda:(pier(-.35,-4.55,.0),boat(.95,-5.6,.55)),'balloon':lambda:balloon(-4.7*K,2.6*K,3.6),'well':lambda:well(-.95,-.75),'fire':lambda:fire(1.35,-2.15),'light':lambda:light(3.15,2.05),'manor':lambda:manor(.35,.95,-.3,.92),'falls':lambda:falls(1.05,3.05,1.0),'rose':lambda:big_flower(1.2,-.98,'rose',.92,.9),
'peony':lambda:big_flower(*((2.45,-2.8) if K>1 else (3.0,-2.0)),'peony',.8,.75),'grand':lambda:grand(3.75,.35,'oak',.95),'bridge':lambda:(bridge(-.5,-4.05,-1.02,4.3,.95),boat(1.0,-5.35,.55)),'bridge5':lambda:(bridge(-.5,-5.25,-1.02,4.3,.95),boat(1.3,-6.7,.55)),'gazebo':lambda:gazebo(3.95,-1.75,.2,.8),'table':lambda:table(-4.35,-2.1,.35),'bench':lambda:bench(-1.5,-4.05,.15),'sign':lambda:sign(.32,-1.55,5,.95),
'treehouse':lambda:treehouse(4.7,.95,1.05),'arch':lambda:arch(-.45,-4.42,0,1.05),'green':lambda:green(-4.2,-.55,.3,.95),'fountain':lambda:fountain(.95,-3.35,.85),'golden':lambda:golden(-1.35,.55,.85),
'swans':lambda:[swan(2.2,-.62,pz+.02,.5,.95),swan(2.75,-.35,pz+.02,2.8,.95),swan(2.8,-.95,pz+.02,2.2,.8)],'swing':lambda:swing(-2.75,-3.55,.2,.95),'bird':lambda:bird(-2.05,.1,.85)}
if MODE=='dio':
    exec(open('/tmp/m/dio.py').read());sys.exit()
if MODE=='spr':
    exec(open('/tmp/m/spr.py').read());sys.exit()
SETS={'0':[],'1':['hut','shop','well'],'2':['house','shop','pier','well','fire'],'4':['manor','falls','rose','peony','grand','garden','mill','shop','bridge','balloon','well','fire','light'],'5':['manor','falls','rose','peony','treehouse','garden','mill','shop','bridge5','balloon','well','fire','light','gazebo','table','bench','sign','arch','green','fountain','golden','swans','swing','bird'],'3':['house','garden','mill','shop','pier','balloon','well','fire','light']}
BASE=bool(A.get('base'))  # пустой остров на прозрачном фоне: море вырезает подводную часть
for k in ([] if BASE else A['items'].split(',') if A.get('items') else SETS[STAGE]):ITEMS[k]()
lvl=min(3,int(A.get('lvl',STAGE)));EV=STAGE in '45'
# растения: от этапа к этапу гуще (точки одни и те же)
TR=[(3.35,.75,OAK,1.05,1),(-3.65,.35,OAK,1.0,0),(-1.6,3.3,PINE,1.1,2),(1.5,2.9,PINE,1.15,0),(1.95,2.55,PINE,.9,1),(-1.35,1.6,BLO,.95,1),(1.75,.75,APP,.85,2),(1.35,1.75,APP,1,2),(-3.55,-.55,BLO,.9,2),(-3.9,1.15,PINE,1,2),(3.75,-.5,OAK2,.9,2),(2.45,3.15,PINE,.95,3),(-2.2,3.05,PINE,.95,3),(2.85,-1.95,BLO,.85,1),(-2.0,.1,OAK2,.85,3),(.95,3.45,PINE,1.0,2),(2.2,1.75,OAK2,.8,3),(-3.4,2.55,PINE,.9,3),(-.7,2.6,OAK,1.0,1)]
RR=random.Random(3)
for x,y,c,s,l in TR:
    if BASE:break
    if K>1 and ((x,y) in((-3.55,-.55),(-2.0,.1),(-1.35,1.6)) or x>3.3 and y<1):continue
    if EV and (c is not BLO and x>2.9 or y>2.4 and -.4<x<2.7 or c is APP):continue
    if l<=lvl and inside(x,y,.86) and free(x,y,.05,.18):put(c,T(x,y,Z(x,y)-.02)@RZ(RR.uniform(0,6.28))@SC(s,s,s*RR.uniform(.95,1.1)));KEEP.append((x,y,.12))
for _ in range([5,14,26,40][lvl]*3):
    a=RR.uniform(0,6.283);r=RR.uniform(.3,.84);x,y=r*float(rad(a))*math.cos(a),r*float(rad(a))*math.sin(a);s=RR.uniform(.7,1.3)
    if free(x,y,.12) and slope(x,y)<.7 and Z(x,y)>.6 and RR.random()<.34:put(BUSH,T(x,y,Z(x,y)-.02)@RZ(a*3)@SC(s))
# камни
b=B()
for i in range(3):
    v=[];n=9;q=B();q.ball(.2,STONE,n=8);q.v=[tuple(c*(1+.22*math.sin(j*2.3+i)) for c in p) for j,p in enumerate(q.v)];q.sm=[False]*len(q.f);q.obj('rk%d'%i,bev=0,col=HID)
RK=[bpy.data.objects['rk%d'%i] for i in range(3)]
for _ in range(int(70*K)):
    a=RR.uniform(0,6.283);r=RR.uniform(.9,1.07);x,y=r*float(rad(a))*math.cos(a),r*float(rad(a))*math.sin(a);s=RR.uniform(.35,1.5)*(1 if r<1.0 else .9)
    if math.hypot(x+.35,y+4.6*K)<.75 or (x+.35)**2<.35 and y<-3:continue
    inst(RK[_%3],T(x,y,max(Z(x,y),-.05))@Euler((RR.random()*6,RR.random()*6,RR.random()*6)).to_matrix().to_4x4()@SC(s,s,s*.8))
for i in range(26):
    a=i*6.283/26+RR.uniform(-.08,.08);x,y=POND[0]+1.25*(POND[2]+.03)*math.cos(a),POND[1]+(POND[2]+.03)*math.sin(a);s=RR.uniform(.3,.55);inst(RK[i%3],T(x,y,Z(x,y))@RZ(a)@SC(s,s,s*.8))
CR=mat('crag','#8C7258',.95,var=.22,scale=4,bump=.5)
CK=[]
for o in RK:
    k=bpy.data.objects.new('cr',o.data.copy());k.data.materials.clear();k.data.materials.append(CR);HID.objects.link(k);CK.append(k)
for i in range(330):
    a=RR.uniform(0,6.283);q=RR.uniform(.845,.90);x,y=q*float(rad(a))*math.cos(a),q*float(rad(a))*math.sin(a);zz=Z(x,y)
    if (abs(x+.42)<.45 and y<-2.8*K) or slope(x,y)<1.0 or PALL.shape[0] and math.sqrt(((PALL-np.array([x,y]))**2).sum(1).min())<.3:continue
    s=RR.uniform(.7,1.5);inst(CK[i%3],T(x*.985,y*.985,zz-.05)@Euler((RR.uniform(-.4,.4),RR.uniform(-.4,.4),RR.random()*6)).to_matrix().to_4x4()@SC(s,s,s*1.25))
# тропинка из плоских камней
sl=B();sl.lathe([(.075,0),(.085,.02),(.075,.035)],STONEL,n=9);sl=sl.obj('slab',bev=0,col=HID)
for d in PD:
    for p in d[::5]:
        for q in(-.07,.07):
            x,y=p[0]+q+RR.uniform(-.035,.035),p[1]+RR.uniform(-.05,.05)
            if Z(x,y)>.3 and not any(math.hypot(x-a,y-b)<c*.55 for a,b,c in KEEP):inst(sl,T(x,y,Z(x,y)-.012)@RZ(RR.random()*6)@SC(RR.uniform(.7,1.15),RR.uniform(.6,.95),1))
# трава
N=int(30000*K*K);a=NR.uniform(0,6.283,N);r=np.sqrt(NR.uniform(0,.765,N))*rad(a);X,Y=r*np.cos(a),r*np.sin(a);ZZ=hz(X,Y);sx=np.hypot(hz(X+.05,Y)-hz(X-.05,Y),hz(X,Y+.05)-hz(X,Y-.05))/.1;pd=pdist(X,Y)
ok=(ZZ>.5)&(sx<.8)&(pd>.2)&(np.hypot((X-POND[0])/1.25,Y-POND[1])>POND[2]+.06)
for q in KEEP:ok&=np.hypot(X-q[0],Y-q[1])>q[2]*.62
for x,y,z in zip(X[ok],Y[ok],ZZ[ok]):inst(R.choice(TF),T(x,y,z)@RZ(R.random()*6.28)@SC(R.uniform(.6,1.15)))
# цветы полянами
for k in range(12 if EV else [4,12,24,40][lvl]):
    for _t in range(30):
        a=RR.uniform(0,6.283);q=RR.uniform(.15,.8);cx,cy=q*float(rad(a))*math.cos(a),q*float(rad(a))*math.sin(a)
        if free(cx,cy,.05) and Z(cx,cy)>.6:break
    m=RR.sample(FL,2)
    for _ in range(RR.randint(12,24)):
        x,y=cx+RR.gauss(0,.2),cy+RR.gauss(0,.17)
        if free(x,y,0,.2) and Z(x,y)>.6 and slope(x,y)<.8:inst(RR.choice(m),T(x,y,Z(x,y))@Euler((RR.uniform(-.2,.2),RR.uniform(-.2,.2),RR.random()*6)).to_matrix().to_4x4()@SC(RR.uniform(.8,1.25)))
if K>1:pass
elif lvl>=2:duck(2.35,-.5,.4);duck(2.8,-.75,2.6,.85)
if lvl>=3 and K==1:duck(2.62,-.3,1.4,.6)
if lvl>=3:sheep(-3.0,.45,2.6);sheep(-2.55,.75,.5,.8)
# кувшинки
b=B()
for x,y,s in((2.0,-.85,.1),(2.15,-.98,.07),(3.05,-.25,.09)):b.lathe([(s,0),(s,.01)],GRN,T(x,y,pz+.006),14);b.ball(.035,PINK,T(x,y,pz+.03),8)
b.obj('lily',bev=0)
# ---------- свет и камера ----------
s=bpy.data.lights.new('sun','SUN');s.energy=4.6;s.angle=.035;s.color=(1,.86,.66);so=bpy.data.objects.new('sun',s);so.rotation_euler=Euler((math.radians(48),0,math.radians(-52)));ROOT.objects.link(so)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=(.62,.78,1,1);bg.inputs[1].default_value=.75
c=bpy.data.cameras.new('c');c.type='ORTHO';c.ortho_scale=float(A.get('os',13.6));co=bpy.data.objects.new('c',c);el=math.radians(38);tz=float(A.get('tz',.55));tx=float(A.get('tx',0));ty=float(A.get('ty',0))
co.location=(tx,ty-30*math.cos(el),tz+30*math.sin(el));co.rotation_euler=(math.pi/2-el,0,0);ROOT.objects.link(co);S.camera=co
S.render.resolution_x=W;S.render.resolution_y=H;S.render.filepath=OUT;S.render.image_settings.file_format='PNG'
S.cycles.samples=SPP;S.cycles.use_denoising=True;S.cycles.max_bounces=5;S.cycles.transparent_max_bounces=4;S.cycles.use_adaptive_sampling=True
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=.35

if BASE:
    S.render.film_transparent=True;S.render.image_settings.color_mode='RGBA'
    for o in ROOT.objects:
        if o.name.startswith('sea'):o.is_holdout=True
if A.get('fps'):S.render.film_transparent=False
if not A.get('shots'):bpy.ops.render.render(write_still=True)
else:
    for sh in A['shots'].split(';'):
        nm,x,y,z,o=sh.split(',');x,y,z=float(x),float(y),float(z);c.ortho_scale=float(o);co.location=(x,y-30*math.cos(el),z+30*math.sin(el));S.render.filepath='/tmp/m/s_'+nm+'.png';bpy.ops.render.render(write_still=True)
