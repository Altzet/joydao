# каждый предмет острова — отдельный прозрачный кадр той же камерой; земля только ловит тень
s=bpy.data.lights.new('sun','SUN');s.energy=4.6;s.angle=.035;s.color=(1,.86,.66);so=bpy.data.objects.new('sun',s);so.rotation_euler=Euler((math.radians(48),0,math.radians(-52)));ROOT.objects.link(so)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=(.62,.78,1,1);bg.inputs[1].default_value=.75
c=bpy.data.cameras.new('c');c.type='ORTHO';c.ortho_scale=float(A['os']);co=bpy.data.objects.new('c',c);el=math.radians(38);tz=float(A['tz'])
co.location=(0,-30*math.cos(el),tz+30*math.sin(el));co.rotation_euler=(math.pi/2-el,0,0);ROOT.objects.link(co);S.camera=co
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGBA';S.render.film_transparent=True
S.cycles.samples=SPP;S.cycles.use_denoising=True;S.cycles.max_bounces=5;S.cycles.transparent_max_bounces=4;S.cycles.use_adaptive_sampling=True
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=.35
for o in ROOT.objects:
    if o.type=='MESH':
        if o.name.startswith('land'):o.is_shadow_catcher=True
        elif o.name.startswith('sea'):o.hide_render=True
        else:o.hide_render=True
keepo=set(ROOT.objects)
CR=mat('crag','#8C7258',.95,var=.22,scale=4,bump=.5);ST=mat('boul','#9A9488',.92,var=.2,scale=4,bump=.5)
RQ=[]
for i in range(3):
    q=B();q.ball(.2,ST,n=8);q.v=[tuple(v*(1+.22*math.sin(j*2.3+i)) for v in p) for j,p in enumerate(q.v)];q.sm=[False]*len(q.f);RQ.append(q.obj('rq%d'%i,bev=0,col=HID))
def rock(x,y,i,fl=False):
    for dx,dy,sc,k in((0,0,1.7,i),(.33,-.08,1.0,i+1),(-.27,-.12,.8,i+2)):inst(RQ[k%3],T(x+dx,y+dy,Z(x+dx,y+dy)+.06*sc)@RZ(i*1.9+k)@SC(sc,sc,sc*1.05))
    if fl:
        for k in range(5):inst(FL[k%5],T(x-.3+.14*k,y-.26-.03*(k%2),Z(x,y-.26))@RZ(k)@SC(1.5))
def posy(x,y,i,op):
    """маленький кустик цветов: op — распустился (сделано в жизни), иначе бутоны"""
    b=B();rr=random.Random(i*7+2);z=Z(x,y);C=[PINK,LIL,YEL,RED,WHT][i%5]
    for k in range(16):a=k*2.4;q=.05*math.sqrt(k);b.ball(rr.uniform(.06,.09),[L1,L2,L3][k%3],T(q*math.cos(a),q*math.sin(a),.05+.04*(k%3))@SC(1.2,1.0,.8),7)
    for k in range(5 if op else 4):
        a=k*1.257+i;q=.17 if k<5 else 0;h=.34+.08*(k%2);p=(q*math.cos(a),q*math.sin(a),h);b.rod((p[0]*.3,p[1]*.3,.05),p,.014,GRN,5)
        if op:
            for m in range(6):t=m*1.047;b.ball(.052,C,T(p[0]+.066*math.cos(t),p[1]+.066*math.sin(t)-.01,p[2]+.012)@SC(1,1,.55),8)
            b.ball(.042,YEL if C is not YEL else ORG,T(p[0],p[1]-.01,p[2]+.035),8)
        else:b.ball(.045,C,T(*p)@SC(.8,.8,1.35),8)
    b.obj('posy',T(x,y,z)@SC(1.15),0)
OK2=OAK2
SP=dict(ITEMS)
SP['pier']=lambda:(pier(-.35,-5.55,.0),boat(1.3,-6.6,.55));SP['house']=lambda:house(.25,.95,-.35,1.05);SP['hut']=lambda:hut(.25,.95)
for n in range(1,6):SP['sign%d'%n]=lambda n=n:sign(.32,-1.55,n,.95)
SP['golden']=lambda:golden(-1.35,.55,.85,());SP['apple']=lambda:golden(-1.35,.55,.85,APL[:1],False)
SW=((2.2,-.62,.5,.95),(2.75,-.35,2.8,.95),(2.8,-.95,2.2,.8))
for n in range(3):SP['swan%d'%(n+1)]=lambda n=n:swan(SW[n][0],SW[n][1],pz+.02,*SW[n][2:])
Q=(0.0,-1.2)   # ровное место: отсюда штампы переносятся куда угодно (камера без перспективы)
for i in range(5):
    for op in(0,1):SP['f%d%d'%(op,i)]=lambda i=i,op=op:posy(*Q,i,op)
for i,(cl,sc) in enumerate(((OAK,.8),(PINE,.85),(BLO,.8),(OAK2,.8))):SP['t0%d'%i]=lambda cl=cl,sc=sc:put(cl,T(*Q,Z(*Q)-.02)@SC(sc))
SP['t1']=lambda:put(APP,T(*Q,Z(*Q)-.02)@SC(.85))
for i in range(3):
    for op in(0,1):SP['r%d%d'%(op,i)]=lambda i=i,op=op:rock(*Q,i,op)
for k,n in(('rose','rose'),('peony','peony'),('mum','mum'),('sunf','sun')):SP['b_'+k]=lambda n=n:big_flower(*Q,n,.8 if n!='sun' else .85,.8)
for k in('oak','sak'):SP['b_'+k]=lambda k=k:grand(*Q,k,.8)
import time,json
def spot(x,y):  # куда на кадре попадает точка земли
    p=W/c.ortho_scale;return [round(W/2+x*p,1),round(H/2-((y*math.sin(el))+(Z(x,y)-tz)*math.cos(el))*p,1)]
if A.get('spots'):
    print('SPOT',json.dumps({k:spot(*v) for k,v in eval(open('/tmp/m/spots.txt').read()).items()}));sys.exit()
def border():  # считаем только прямоугольник вокруг предмета и его тени
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();u=[];v=[];p=W/c.ortho_scale;kn={o.name for o in keepo}
    for i in dg.object_instances:
        o=i.object
        if o.type!='MESH' or (not i.is_instance and o.name in kn):continue
        for q in o.bound_box:
            g=i.matrix_world@Vector(q)
            for h in(g,Vector((g.x+1.42*max(0,g.z-.9),g.y+.0+1.11*max(0,g.z-.9)*.62,.9)) if g.z>.9 else g):u.append(W/2+h.x*p);v.append(H/2+(h.y*math.sin(el)+(h.z-tz)*math.cos(el))*p)
    S.render.use_border=True;S.render.use_crop_to_border=False
    S.render.border_min_x=max(0,(min(u)-14)/W);S.render.border_max_x=min(1,(max(u)+14)/W);S.render.border_min_y=max(0,(min(v)-14)/H);S.render.border_max_y=min(1,(max(v)+14)/H)
names=A['items'].split(',') if A.get('items') else [k for k in SP if k not in('grand','bridge','rose','peony','sign','swans')]
P,N_=map(int,A.get('part','0/1').split('/'))
for k in names[P::N_]:
    for o in list(ROOT.objects):
        if o not in keepo:bpy.data.objects.remove(o)
    KEEP.clear();t0=time.time();SP[k]();border();S.render.filepath='/tmp/m/spr/'+k+'.png';bpy.ops.render.render(write_still=True);print('DONE',k,round(time.time()-t0,1),flush=True)
