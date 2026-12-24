"""Build the window, origami swift animation and native application icons."""
from math import exp, sin, cos, pi
from pathlib import Path
from random import Random
from PIL import Image, ImageDraw

OUT=Path(__file__).resolve().parent/'assets'
W,H,S=700,568,4
BASE='#101019'
SCALES=(75,87,100,112,125,137,150,175,200,225,250,300)


def field(w,h,fn):
    im=Image.new('RGB',(w,h))
    im.putdata([tuple(map(int,fn(x/w,y/h))) for y in range(h) for x in range(w)])
    return im


def swift(d,x,y,size,phase=0):
    """Screen-space wing joints. The beak and tail stay aligned during the upstroke."""
    def poly(col,*points):
        d.polygon([(round(x+a*size/100),round(y+b*size/100)) for a,b in points],col)
    tip=(14+phase*7,13+phase*35)
    back=(54+phase*6,8+phase*28)
    poly('#aea3ff',(42,50),back,(63,47))
    poly('#7260ee',(42,50),back,(52,44))
    poly('#80f1ff',(13,88),(42,50),(56,59))
    poly('#42acfe',(13,88),(52,54),(36,77))
    poly('#d9edff',(21,73),(47,53),(60,52))
    poly('#ffffff',tip,(56,41),(65,55),(42,54))
    poly('#cad5ff',tip,(42,54),(32,49+phase*12))
    poly('#9e94ff',(32,49+phase*12),(65,55),(52,66))
    poly('#effcff',(42,54),(70,34),(80,36),(91,34),(77,42),(62,60),(52,66))
    poly('#72e4ff',(52,66),(77,42),(64,62))
    poly('#bccaff',(70,34),(80,36),(91,34),(75,39))


def tile(n):
    f=field(256,256,lambda x,y:(56+97*(1-x)*(1-y)+25*y,40+52*(1-y)+40*x,192+56*(1-y)))
    f=f.resize((n,n),Image.Resampling.BICUBIC).convert('RGBA')
    mask=Image.new('L',(n,n))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,n-1,n-1),int(n*.245),255)
    f.putalpha(mask)
    return f,mask


def flight():
    n=384
    strip=Image.new('RGBA',(192*36,192))
    base,mask=tile(n)
    for frame in range(36):
        t=min(frame/24,1)
        f=base.copy()
        swift(ImageDraw.Draw(f),-n*(1-t)**3,n*.54*(1-t)**3,n,
              sin(4*pi*t)**2*(1-t)**.5)
        f.putalpha(mask)
        strip.paste(f.resize((192,192),Image.Resampling.LANCZOS),(192*frame,0))
    strip.save(OUT/'flight.png')
    icon,_=tile(1024)
    swift(ImageDraw.Draw(icon),0,0,1024)
    icon.save(OUT/'logo.png')
    icon.save(OUT/'app.ico',sizes=[(n,n) for n in (16,24,32,48,64,128,256)])


def landscape():
    im=Image.new('RGB',(W*S,H*S),BASE)
    def sky(x,y):
        a=exp(-((x-.80)/.32)**2-((y-.69)/.63)**2)
        b=exp(-((x-.84)/.18)**2-((y-.76)/.22)**2)
        return 30+115*a+120*b,28+74*a+66*b,58+165*a-25*b
    skybox=field(650,190,sky).resize((650*S,190*S),Image.Resampling.BICUBIC)
    d=ImageDraw.Draw(skybox,'RGBA')
    def ring(x,y,r,c):
        d.ellipse(tuple(round(v*S) for v in (x-r,y-r,x+r,y+r)),c)
    rng=Random(78)
    for _ in range(100):
        ring(rng.uniform(300,650),rng.uniform(0,132),rng.uniform(.3,1),(230,222,255,rng.randrange(50,210)))
    for i in range(60,24,-1):
        ring(555,115,i,(255,184,192,4))
    ring(555,115,26,'#ffe3cf')
    for idx,col in enumerate(('#7564c9','#5146a0','#353071','#211f49')):
        points=[]
        noise=0
        for x in range(650):
            noise=noise*.94+rng.uniform(-1.35,1.35)
            h=116+idx*17+16*sin(.027*x+idx*1.5)+7*sin(.071*x+idx)+noise
            h-=max(0,x-581)*.64
            points.append((x*S,round(h*S)))
        d.polygon(points+[(650*S,190*S),(0,190*S)],col)
    for i in range(125):
        t=i/124
        x=315+170*t+19*sin(2*pi*t)
        y=153-60*t+14*sin(2*pi*t)-18*sin(pi*t)
        if i%5<3:ring(x,y,.85,(228,227,255,round(210*t)))
    for x,y,r in [(433,48,4),(568,44,3),(602,79,5),(491,23,2)]:
        d.polygon([((x+cos(i*pi/4)*r*(.26 if i%2 else 1))*S,(y+sin(i*pi/4)*r*(.26 if i%2 else 1.3))*S) for i in range(8)],'#fffaff')
    swift(d,460*S,22*S,102*S)
    fade=Image.new('L',(650,1))
    fade.putdata([round(255*max(0,min(1,(x-220)/242))) for x in range(650)])
    skybox=Image.composite(skybox,Image.new('RGB',skybox.size,'#1e1c3a'),fade.resize(skybox.size))
    mask=Image.new('L',skybox.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,650*S-1,190*S-1),19*S,255)
    im.paste(skybox,(25*S,79*S),mask)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((25*S,79*S,675*S,269*S),19*S,outline='#393659',width=S)
    d.rounded_rectangle((25*S,287*S,675*S,480*S),16*S,'#191925','#2e2e40',S)
    for x in (242,450):
        d.line((x*S,354*S,x*S,390*S),'#353549',S)
    d.line((46*S,409*S,654*S,409*S),'#303041',S)
    return im


def render():
    OUT.mkdir(exist_ok=True)
    flight()
    im=landscape()
    cup=Image.open(OUT/'kofi.png')
    logo=Image.open(OUT/'logo.png')
    for pct in SCALES:
        size=(round(W*pct/100),round(H*pct/100))
        cup.resize((round(21*pct/100),round(17*pct/100)),Image.Resampling.LANCZOS).save(OUT/f'cup{pct}.png')
        side=round(42*pct/100)
        logo.resize((side,side),Image.Resampling.LANCZOS).save(OUT/f'badge{pct}.png')
        im.resize(size,Image.Resampling.LANCZOS).save(OUT/f'panel{pct}.png')


if __name__=='__main__':
    render()
