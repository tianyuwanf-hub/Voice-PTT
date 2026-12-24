"""PTT60, sketch revision. X goes from the microphone to USB; Y is across the grip.
Dimensions in mm. Mechanical envelopes, not verified manufacturing drawings.
Run from Python with CadQuery 2.7 and the companion view.tpl and gestures.wasm."""
from pathlib import Path
import itertools,json,math,base64
import cadquery as cq
here=Path(__file__).resolve().parent
L,W,H=65.,38.,20.
axis=W/2
target=(L,W,H)
wall=1.45
cap_info=[('A',21.5,6.5,20.,'#347fa8'),('B',40.5,5.75,19.55,'#db8654')]
design=cq.Assembly(name='PTT60_sketch_v2')
objects={};colors={};layers={}
def add(name,shape,color,layer=0):
    solid=shape.val() if isinstance(shape,cq.Workplane) else shape
    assert solid.isValid() and solid.Volume()>0 and len(solid.Solids())==1,name
    design.add(solid,name=name,color=cq.Color(color))
    objects[name]=solid;colors[name]=color;layers[name]=layer
def block(x,y,z,l,w,h,r=0):
    body=cq.Workplane('XY',origin=(x,y,z)).box(l,w,h,centered=(False,False,False))
    if r>0:body=body.edges('|Z').fillet(r)
    return body
def outline(d,z,height,fr):
    # More rounded at the microphone, shorter corner arcs around the flat USB end.
    top,bottom=17.5,11.5
    a,b=top-d,bottom-d
    t=math.sqrt(.5)
    f=(cq.Workplane('XY',origin=(0,0,z))
        .moveTo(top,d).lineTo(L-bottom,d)
        .threePointArc((L-bottom+b*t,bottom-b*t),(L-d,bottom))
        .lineTo(L-d,W-bottom)
        .threePointArc((L-bottom+b*t,W-bottom+b*t),(L-bottom,W-d))
        .lineTo(top,W-d)
        .threePointArc((top-a*t,W-top+a*t),(d,W-top))
        .lineTo(d,top)
        .threePointArc((top-a*t,top-a*t),(top,d))
        .close().extrude(height))
    return f.edges('not |Z').fillet(fr)
case_top=19.
cavity=outline(wall,wall,case_top-2*wall,1.35)
case=outline(0,0,case_top,2.8).cut(cavity)
# A 2.4 mm acoustic port in the upper end, and a recessed opening for the plug.
case=case.cut(cq.Workplane('YZ',origin=(-1,axis,9.5)).circle(1.2).extrude(5))
case=case.cut(block(61.8,axis-6.3,2.55,5,12.6,6.5).edges('|X').fillet(1.7))
for key,cx,r,h,col in cap_info:
    case=case.cut(cq.Workplane('XY',origin=(cx,axis,16.8)).circle(r+.35).extrude(5))
seam=9.5
front=case.intersect(block(-1,-1,seam,L+2,W+2,20))
back=case.intersect(block(-1,-1,-1,L+2,W+2,seam+1))
for y in (wall, W-3.9):
    back=back.union(block(18,y,9.05,28,3.9-wall,1.75,.15))
add('rear_shell',back,'#43545c',-1)
add('face_shell',front,'#d2dada',3)

# Reserve finished pack, including protection, but excluding wire bend.
add('battery_26x32.5x6.3',block(12,2.75,2.25,26,32.5,6.3,1.6),'#abbcc8')
# Components face the back cover. Through holes are illustrative, not a footprint.
pcb=block(39.45,axis-9,7.5,23.5,18,1.6,1.1)
holes=cq.Workplane('XY',origin=(0,0,7.1)).pushPoints(
    [(51.20+i*2.54,y) for i in range(-4,5) for y in [axis-7.95,axis+7.95]]).circle(.5).extrude(3)
add('S3_PCB',pcb.cut(holes),'#195e50')
add('S3_module_envelope',block(44.95,axis-6.5,4.5,10.6,13,3,.65),'#404d58')
add('S3_antenna',block(39.85,axis-4.5,5.1,3.7,9,2.4,.45),'#ded4c1')
socket=block(56.45,axis-4.6,4.1,7.8,9.2,3.4).edges('|X').fillet(1.25)
plug=block(57.95,axis-4.12,4.53,7.5,8.24,2.54).edges('|X').fillet(1.15)
tab=block(57.75,axis-3.1,5.54,5.55,6.2,.52).edges('|X').fillet(.14)
add('USB_C',socket.cut(plug).union(tab),'#9bacb6')
add('mic_14mm',cq.Workplane('YZ',origin=(3.2,axis,9.5)).circle(7).circle(.7).extrude(3),'#1a615c')
foam=cq.Workplane('YZ',origin=(1,axis,9.5)).circle(4).circle(1.25).extrude(2.2)
add('mic_foam',foam.intersect(cavity),'#47535c')
# Insulating bridge rests on the side ledges of the lower housing.
add('switch_support',block(14,2.1,10.8,34,33.8,1.4,2.0),'#869e9e',1)
for key,cx,r,h,color in cap_info:
    add('switch_'+key,block(cx-3,axis-3,12.2,6,6,4.3,.45),'#374454',1)
    cap=cq.Workplane('XY',origin=(cx,axis,16.5)).circle(r).extrude(h-16.5).edges('>Z').fillet(.8)
    skirt=cq.Workplane('XY',origin=(cx,axis,16.5)).circle(r+.95).extrude(.75)
    glyph=(cq.Workplane('XY').text(key,6.1,.6,font='Arial',kind='bold',combine=False)
           .rotate((0,0,0),(0,0,1),90).translate((cx,axis,h-.36)))
    add('cap_'+key,cap.union(skirt).cut(glyph),color,2)
def bounds(s):
    b=s.BoundingBox()
    return [round(v,4) for v in [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]]
pairs=0;worst=0
for a,b in itertools.combinations(objects,2):
    pairs+=1
    cross=objects[a].intersect(objects[b]).Volume()
    worst=max(worst,cross)
    assert cross<1e-5,(a,b,cross)
for name,shape in objects.items():
    bb=bounds(shape)
    assert min(bb[:3])>=-.0001 and all(v<=t+.0001 for v,t in zip(bb[3:],target)),(name,bb)
data={'target_mm':list(target),'checked_pairs':pairs,'max_overlap_mm3':round(worst,6),
      'cap_centres_from_mic_mm':{k:[cx,axis] for k,cx,r,h,c in cap_info},
      'cap_diameter_mm':{k:r*2 for k,cx,r,h,c in cap_info},
      'envelopes_xyz_minmax_mm':{k:bounds(v) for k,v in objects.items()},
      'clearance_mm':{}}
bat='battery_26x32.5x6.3'
for a,b in [(bat,'switch_support'),(bat,'S3_PCB'),(bat,'rear_shell'),(bat,'mic_14mm'),
            ('switch_support','S3_PCB'),('S3_antenna','switch_B'),('cap_A','cap_B'),
            ('cap_B','face_shell'),('cap_A','face_shell')]:
    data['clearance_mm'][a+' to '+b]=round(objects[a].distance(objects[b]),3)
dest=here/'PTT60-layout.step'
design.export(str(dest))
again=cq.importers.importStep(str(dest))
assert len(again.solids().vals())==len(objects),'STEP round trip failed'
data['roundtrip_solids']=len(again.solids().vals())
(here/'fit.json').write_text(json.dumps(data,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in data.items() if k!='envelopes_xyz_minmax_mm'}))
scene=[]
for name,part in objects.items():
    v,t=part.tessellate(.08,.27)
    verts=[[round(x,4) for x in point.toTuple()] for point in v]
    scene.append([name,colors[name],layers[name],verts,t,bounds(part)])
template=(here/'view.tpl').read_text(encoding='utf8')
script=base64.b64encode((here/'gestures.wasm').read_bytes()).decode('ascii')
(here/'内件预览.html').write_text(template.replace('/*SCENE*/',json.dumps(scene,separators=(',',':')))
                            .replace('WASM_PAYLOAD',script),encoding='utf8')
