import math,json,os,subprocess,sys,random,glob
import numpy as np
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,DUR=480,270,30,66.0
GY=205  # ground y
random.seed(4)
def FONT(s):
    for f in (r"C:\Windows\Fonts\segoeuib.ttf","/System/Library/Fonts/Supplemental/Arial Bold.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try: return ImageFont.truetype(f,s)
        except OSError: pass
    return ImageFont.load_default()
F_BIG,F_MID,F_SM=FONT(54),FONT(26),FONT(19)
HERE=os.path.dirname(os.path.abspath(__file__))
AUD=os.environ.get("SCENE_AUDIO",os.path.join(HERE,"scene_audio"))
# ---------------------------------------------------------------- sound + event timeline
# (time, sfx event, who/visual tag)
EV=[(6.0,"arrow_shot"),(9.0,"jump"),(9.55,"land"),(10.0,"dash"),(10.45,"sword_swing"),(10.65,"sword_slash_hit"),(11.55,"sword_slash_hit"),(11.7,"monster_death"),
(13.5,"fireball_cast"),(14.3,"fireball_impact"),(14.45,"monster_death"),(17.0,"frostbolt_cast"),(17.75,"frostbolt_impact"),(18.7,"frostbolt_impact"),(18.85,"monster_death"),
(20.5,"slime_attack"),(22.0,"potion_drink"),(25.0,"heal_cast"),(28.0,"buff_apply"),(31.0,"teleport"),(34.0,"summon"),
(37.0,"fireball_cast"),(37.8,"fireball_impact"),(39.0,"frostbolt_cast"),(39.75,"frostbolt_impact"),(41.0,"sword_clash"),(42.2,"heavy_weapon_hit"),
(43.5,"heavy_weapon_hit"),(44.2,"monster_death"),(44.3,"explosion_big"),(46.0,"coin_pickup"),(46.4,"coin_pickup"),(46.8,"coin_pickup"),(48.0,"chest_open"),
(50.0,"level_up"),(50.2,"heal_cast"),(53.5,"quest_complete"),(55.0,"ui_confirm")]
HURT=[(6.5,"A"),(10.7,"B"),(11.55,"A"),(14.4,"B"),(17.8,"C"),(18.7,"C")]  # monster_hurt sounds added below
EV+=[(6.5,"monster_hurt"),(10.75,"monster_hurt"),(14.4,"monster_hurt"),(17.85,"monster_hurt"),(41.1,"monster_hurt"),(42.3,"monster_hurt"),(43.6,"monster_hurt")]
EV.sort()
PAN={"arrow_shot":-0.5,"fireball_cast":-0.7,"frostbolt_cast":-0.7,"heal_cast":-0.4,"teleport":0.0,"summon":0.6,"monster_death":0.6,"monster_hurt":0.6}
LAYERS={}
for p in glob.glob(os.path.join(AUD,"_layers","*.json")):
    m=json.load(open(p,encoding="utf8")); LAYERS[m["event"]]=[l["role"] for l in m["variations"][0]["layers"]]
def label_for(e): return "%s  =  %s"%(e," + ".join(LAYERS.get(e,["ready-made"])))
# ---------------------------------------------------------------- helpers
def clamp(x,a=0,b=1): return max(a,min(b,x))
def ease(x): x=clamp(x); return x*x*(3-2*x)
def since(t,t0,d=1e9): return t-t0 if t0<=t<t0+d else None
def rect(d,x,y,w,h,c): d.rectangle([x,y,x+w-1,y+h-1],fill=c)
def glow(ov,x,y,r,col,a=120):
    d=ImageDraw.Draw(ov,"RGBA")
    for i in range(5,0,-1): d.ellipse([x-r*i/2.5,y-r*i/2.5,x+r*i/2.5,y+r*i/2.5],fill=col+(int(a/ (i*1.3)),))
# background (static) -----------------------------------------------
def make_bg():
    im=Image.new("RGB",(W,H)); d=ImageDraw.Draw(im)
    for y in range(H):
        t=y/GY; c=(int(20+60*t),int(24+50*t),int(60+70*t)) if y<GY else (30,48,34)
        d.line([0,y,W,y],fill=c)
    rnd=random.Random(1)
    for _ in range(40): d.point((rnd.randrange(W),rnd.randrange(110)),fill=(230,230,255))
    d.ellipse([380,24,404,48],fill=(238,236,214))
    for k,(base,col) in enumerate([(150,(30,38,64)),(172,(26,44,50))]):
        pts=[(0,GY)]+[(x,base+int(18*math.sin(x/37+k*2)+10*math.sin(x/13+k)))for x in range(0,W+20,20)]+[(W,GY)]; d.polygon(pts,fill=col)
    for x in range(10,W,38):
        h=rnd.randrange(50,80); d.polygon([(x,GY-4),(x+14,GY-4-h),(x+28,GY-4)],fill=(18,46,34)); rect(d,x+12,GY-6,5,8,(50,34,24))
    d.rectangle([0,GY,W,H],fill=(40,62,38)); d.rectangle([0,GY,W,GY+3],fill=(70,100,54))
    for _ in range(90):
        x=rnd.randrange(W); y=rnd.randrange(GY+4,H); d.point((x,y),fill=(52,78,46))
    return im
BG=make_bg()
# characters --------------------------------------------------------
def person(d,x,y,body,hair,t,flash=0,weapon=None,bob=0,face=1,glowc=None):
    c=lambda col:tuple(min(255,int(v+flash*180)) for v in col)
    y+=bob
    rect(d,x-5,y-26,10,16,c(body)); rect(d,x-4,y-10,4,10,c((50,50,70))); rect(d,x+1,y-10,4,10,c((50,50,70)))
    rect(d,x-4,y-36,9,9,c((236,200,168))); rect(d,x-5,y-38,11,4,c(hair))
    d.point((x+face*2,y-33),fill=(20,20,20))
    if weapon=="sword": rect(d,x+face*6,y-30,2,16,(220,224,235)); rect(d,x+face*5,y-16,5,2,(150,110,50))
    if weapon=="bow": d.arc([x+face*4-6,y-34,x+face*4+6,y-12],-70+(0 if face>0 else 180),70+(0 if face>0 else 180),fill=(160,110,60))
    if weapon=="staff": rect(d,x+face*7,y-40,2,34,(120,80,40)); d.ellipse([x+face*7-3,y-46,x+face*7+4,y-39],fill=(180,120,255))
def skeleton(d,x,y,t,flash=0,dead=None,bob=0):
    c=lambda col:tuple(min(255,int(v+flash*200)) for v in col)
    if dead is not None:
        k=ease(dead/0.5); y+=int(10*k); 
        if dead>0.5: return
    y+=bob
    rect(d,x-4,y-24,8,14,c((220,220,210))); rect(d,x-3,y-34,8,9,c((232,232,222))); rect(d,x-2,y-31,2,2,(20,20,20)); rect(d,x+2,y-31,2,2,(20,20,20))
    rect(d,x-3,y-10,3,10,c((210,210,200))); rect(d,x+1,y-10,3,10,c((210,210,200))); rect(d,x-9,y-22,5,2,c((200,200,190)))
def slime(d,x,y,t,flash=0,dead=None,frozen=0):
    col=(80,190,110) if not frozen else (150,210,255)
    if dead is not None:
        if dead>0.4: return
        s=1-dead/0.4; col=(120,230,160)
    else: s=1; 
    sq=1+0.12*math.sin(t*5)
    w=int(22*sq*s); h=int(16/sq*s)
    d.ellipse([x-w//2,y-h,x+w//2,y],fill=tuple(min(255,int(v+flash*180)) for v in col))
    if s>0.5: d.point((x-3,y-h//2-2),fill=(20,40,20)); d.point((x+3,y-h//2-2),fill=(20,40,20))
def ogre(d,x,y,t,flash=0,dead=None,appear=1):
    if dead is not None and dead>0.8: return
    c=lambda col:tuple(min(255,int(v+flash*180)) for v in col)
    sc=appear; 
    if dead is not None: sc*=1-0.3*ease(dead/0.8)
    def R(dx,dy,w,h,col): rect(d,int(x+dx*sc),int(y+dy*sc),max(1,int(w*sc)),max(1,int(h*sc)),c(col))
    R(-16,-62,32,36,(96,120,70)); R(-12,-86,24,22,(112,140,82)); R(-8,-80,4,4,(240,60,40)); R(2,-80,4,4,(240,60,40)); R(-14,-26,12,26,(70,86,52)); R(2,-26,12,26,(70,86,52))
    R(-34,-58,16,8,(96,120,70)); R(-40,-76,10,40,(110,80,48)); R(-46,-84,22,14,(130,130,140))
# effects ----------------------------------------------------------
def arrow(d,x0,x1,t,t0,dur):
    s=since(t,t0,dur)
    if s is None: return
    x=x0+(x1-x0)*s/dur; y=GY-26-8*math.sin(math.pi*s/dur)
    d.line([x-12,y,x,y],fill=(230,220,190),width=2); d.polygon([(x,y-2),(x+4,y),(x,y+2)],fill=(220,220,230))
def charge(ov,t,t0,kind):
    s=since(t,t0-0.5,0.5)
    if s is None: return
    k=s/0.5; col=(255,150,40) if kind=="fire" else (130,210,255)
    glow(ov,32,GY-46,6+16*k,col,230)
    d=ImageDraw.Draw(ov,"RGBA")
    for i in range(8):
        a=i*0.785+t*9; r=22*(1-k)+4; d.ellipse([32+math.cos(a)*r-1.5,GY-46+math.sin(a)*r-1.5,32+math.cos(a)*r+1.5,GY-46+math.sin(a)*r+1.5],fill=col+(230,))
def bolt(ov,x0,y0,x1,y1,t,t0,dur,kind):
    s=since(t,t0,dur)
    if s is None: return
    k=s/dur; x=x0+(x1-x0)*k; y=y0+(y1-y0)*k-10*math.sin(math.pi*k)
    col=(255,140,30) if kind=="fire" else (120,205,255)
    glow(ov,x,y,17,col,235)
    d=ImageDraw.Draw(ov,"RGBA"); rnd=random.Random(int(t*30))
    for i in range(1,16):
        px=x-i*4.5; py=y-(y1-y0)*0.0+rnd.uniform(-2.5,2.5)*(i/6)
        r=max(1.2,6.5-i*0.4)
        if kind=="fire": d.ellipse([px-r,py-r,px+r,py+r],fill=(255,int(190-i*8),40,max(0,230-i*14)))
        else: d.polygon([(px,py-r),(px+r*0.7,py),(px,py+r),(px-r*0.7,py)],fill=(190,235,255,max(0,230-i*14)))
    core=(255,245,205,255) if kind=="fire" else (235,252,255,255)
    d.ellipse([x-7,y-7,x+7,y+7],fill=col+(255,)); d.ellipse([x-4,y-4,x+4,y+4],fill=core)
def burst(ov,x,y,t,t0,kind,dur=0.7,r=28):
    s=since(t,t0,dur)
    if s is None: return
    k=s/dur; col=(255,150,40) if kind=="fire" else (150,220,255)
    d=ImageDraw.Draw(ov,"RGBA"); glow(ov,x,y,r*(0.6+k),col,170*(1-k))
    rnd=random.Random(int(t0*10))
    for i in range(14):
        a=rnd.uniform(0,6.28); v=rnd.uniform(15,r*1.6); px=x+math.cos(a)*v*k; py=y+math.sin(a)*v*k+8*k*k
        if kind=="ice": d.polygon([(px,py-4),(px+2,py),(px,py+4),(px-2,py)],fill=(220,245,255,int(255*(1-k))))
        else: d.ellipse([px-2,py-2,px+2,py+2],fill=(255,int(200-100*k),60,int(255*(1-k))))
def heal(ov,x,y,t,t0,dur=2.2):
    s=since(t,t0,dur)
    if s is None: return
    d=ImageDraw.Draw(ov,"RGBA"); k=s/dur
    for i in range(3):
        kk=(k*1.3-i*0.18)
        if 0<kk<1: r=10+30*kk; d.ellipse([x-r,y-14-r*0.35,x+r,y-14+r*0.35],outline=(120,255,160,int(220*(1-kk))),width=2)
    rnd=random.Random(7)
    for i in range(12):
        ph=(k*1.4+rnd.random())%1; px=x+rnd.uniform(-16,16); py=y-8-ph*46
        d.rectangle([px-1,py-3,px+1,py+3],fill=(150,255,180,int(230*(1-ph)))); d.rectangle([px-3,py-1,px+3,py+1],fill=(150,255,180,int(230*(1-ph))))
    glow(ov,x,y-16,22,(120,255,170),90*(1-k))
def aura(ov,x,y,t,t0,dur,col):
    s=since(t,t0,dur)
    if s is None: return
    k=s/dur; d=ImageDraw.Draw(ov,"RGBA")
    glow(ov,x,y-18,24+4*math.sin(t*8),col,120*(1-0.5*k))
def sparks(ov,x,y,t,t0,dur=0.4,n=18,col=(255,235,150)):
    s=since(t,t0,dur)
    if s is None: return
    k=s/dur; d=ImageDraw.Draw(ov,"RGBA"); rnd=random.Random(int(t0*7))
    for i in range(n):
        a=rnd.uniform(0,6.28); v=rnd.uniform(18,55); x1=x+math.cos(a)*v*k; y1=y+math.sin(a)*v*k+10*k*k
        x0=x+math.cos(a)*v*max(0,k-0.25); y0=y+math.sin(a)*v*max(0,k-0.25)
        d.line([x0,y0,x1,y1],fill=col+(int(255*(1-k)),),width=3)
    glow(ov,x,y,14*(1-k)+2,(255,250,220),240*(1-k))
def ring(ov,x,y,t,t0,dur=0.4,r=40,col=(255,255,255)):
    s=since(t,t0,dur)
    if s is None: return
    k=s/dur; d=ImageDraw.Draw(ov,"RGBA"); rr=r*ease(k)
    d.ellipse([x-rr,y-rr*0.45,x+rr,y+rr*0.45],outline=col+(int(230*(1-k)),),width=3)
def explosion(ov,t,t0,x=400,y=GY-38):
    s=since(t,t0,1.8)
    if s is None: return
    k=s/1.8; d=ImageDraw.Draw(ov,"RGBA"); rnd=random.Random(11)
    if s<0.12: d.rectangle([0,0,W,H],fill=(255,240,200,int(210*(1-s/0.12))))
    for j,(r0,col) in enumerate([(95,(255,90,20)),(70,(255,160,40)),(40,(255,230,140))]):
        rr=r0*ease(min(1,k*2.2))*(1-0.25*k); a=int(235*(1-k)**0.8)
        d.ellipse([x-rr,y-rr,x+rr,y+rr],fill=col+(a,))
    ring(ov,x,GY,t,t0,0.9,130,(255,200,120)); ring(ov,x,GY,t,t0+0.1,1.1,170,(255,160,80))
    for i in range(34):
        a=rnd.uniform(-3.0,-0.15); v=rnd.uniform(60,210); px=x+math.cos(a)*v*s; py=y+math.sin(a)*v*s+330*s*s
        if py<GY: d.rectangle([px-2,py-2,px+2,py+2],fill=(255,int(rnd.uniform(110,220)),50,int(255*(1-k))))
    for i in range(10):
        px=x+rnd.uniform(-40,40)+rnd.uniform(-20,20)*s; py=y-s*rnd.uniform(15,50); r=10+14*k
        d.ellipse([px-r,py-r,px+r,py+r],fill=(40,36,40,int(170*max(0,1-k*1.2)*min(1,s*3))))
def swing(ov,x,y,t,t0,dur=0.22,col=(255,255,255)):
    s=since(t,t0,dur)
    if s is None: return
    k=s/dur; d=ImageDraw.Draw(ov,"RGBA"); a0=-110+k*150
    d.arc([x-6,y-60,x+56,y+2],a0,a0+70,fill=col+(int(230*(1-k*0.6)),),width=4)
def coin(d,x,y,t0,t):
    s=since(t,t0,1.4)
    if s is None: return
    vy=-120+300*s; yy=y+vy*s*0.6-20; xx=x+30*s
    if yy>GY-3 : yy=GY-3+(0)
    w=abs(math.cos(s*14))*4+1; d.ellipse([xx-w,yy-4,xx+w,yy+4],fill=(255,210,60),outline=(190,140,20))
def bar(d,x,y,w,v,col):
    rect(d,x,y,w,4,(20,20,30)); rect(d,x+1,y+1,int((w-2)*clamp(v)),2,col)
# state ------------------------------------------------------------
def hero_x(t):
    if t<5.5: return -20+ (130+20)*ease(t/5.5)
    if 9.95<=t<10.9: return 130+70*ease((t-9.95)/0.35) if t<10.4 else 200-70*ease((t-10.4)/0.5)
    if 40.6<=t<45.6:
        if t<41.0: return 130+215*ease((t-40.6)/0.4)
        if t<44.5: return 345-5*max(0,1-(t-42.2)/0.2)*(t>=42.2) -5*max(0,1-(t-43.5)/0.2)*(t>=43.5)
        return 345-215*ease((t-44.5)/1.1)
    return 130
def hero_hp(t):
    if t<20.5: return 1
    if t<22: return 0.4
    if t<25: return 0.4+0.2*ease((t-22)/1.0)
    if t<27.5: return 0.6+0.4*ease((t-25.3)/1.4)
    return 1
def frame(i):
    t=i/FPS
    im=BG.copy(); d=ImageDraw.Draw(im); ov=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov,"RGBA")
    walking=t<5.5
    bob=int(2*abs(math.sin(t*9))) if walking else 0
    # enemies
    A_dead=since(t,11.7); B_dead=since(t,14.45); C_dead=since(t,18.85); boss_dead=since(t,44.2)
    fl=lambda t0:max(0,1-(t-t0)/0.18) if t0<=t<t0+0.18 else 0
    if t>=3 and (A_dead is None or A_dead<0.5): skeleton(d,330,GY,t,flash=max(fl(6.5),fl(11.55)),dead=A_dead,bob=int(math.sin(t*3)))
    if t>=3 and (B_dead is None or B_dead<0.5): skeleton(d,385,GY,t,flash=max(fl(10.75),fl(14.4)),dead=B_dead,bob=int(math.sin(t*3+1)))
    if 16<=t and (C_dead is None or C_dead<0.4): slime(d,300,GY,t,flash=max(fl(17.8),fl(18.7)),dead=C_dead,frozen=1 if 17.75<=t<18.8 else 0)
    if 34<=t and (boss_dead is None or boss_dead<0.8): ogre(d,400+int(7*max(0,1-(t-42.2)/0.25)*(42.2<=t<42.45)+9*max(0,1-(t-43.5)/0.25)*(43.5<=t<43.75)),GY,t,flash=max(fl(37.85),fl(39.8),fl(42.25),fl(43.55)),dead=boss_dead,appear=ease((t-34)/0.9))
    # allies
    if t>=4: person(d,70,GY,(60,150,80),(90,60,30),t,weapon="bow",face=1,flash=0,bob=0)
    mx=25
    if 31<=t<31.5: mx=25
    mage_x=25 if t<31 else (25 if t<31.3 else (60 if t<32 else 60))
    if 31.0<=t<31.35: pass
    else: person(d,mage_x if t<31 else 150-100 if False else (45 if t>=31.35 else mage_x),GY,(130,70,190),(40,30,60),t,weapon="staff",face=1)
    hx=hero_x(t); hflash=fl(20.5)
    person(d,int(hx),GY,(60,110,210),(140,90,40),t,flash=hflash,weapon="sword",bob=(bob if t<5.5 else 0)+(-int(14*math.sin(math.pi*(t-9)/0.55)) if 9<=t<9.55 else 0))
    # effects
    arrow(d,78,326,t,6.0,0.5)
    charge(ov,t,13.5,"fire"); bolt(ov,32,GY-46,385,GY-24,t,13.5,0.8,"fire"); burst(ov,385,GY-24,t,14.3,"fire")
    charge(ov,t,17.0,"ice"); bolt(ov,32,GY-46,300,GY-12,t,17.0,0.75,"ice"); burst(ov,300,GY-14,t,17.75,"ice"); burst(ov,300,GY-14,t,18.7,"ice")
    charge(ov,t,37.0,"fire"); bolt(ov,32,GY-46,392,GY-44,t,37.0,0.8,"fire"); burst(ov,392,GY-44,t,37.8,"fire",0.7,38)
    charge(ov,t,39.0,"ice"); bolt(ov,32,GY-46,392,GY-44,t,39.0,0.75,"ice"); burst(ov,392,GY-44,t,39.75,"ice",0.8,38)
    sparks(ov,372,GY-44,t,41.0,0.5,32); ring(ov,372,GY-30,t,41.0,0.35,36)
    for th in (42.2,43.5):
        swing(ov,int(hx),GY,t,th-0.2); sparks(ov,386,GY-40,t,th,0.4,16,(255,200,120)); ring(ov,392,GY-20,t,th,0.45,50+10*(th>43))
    swing(ov,int(hx),GY,t,40.8,0.2)
    if 10.45<=t<10.65: od.arc([hx+2,GY-52,hx+44,GY-4],-80+ (t-10.45)*500,-10+(t-10.45)*500,fill=(255,255,255,200),width=3)
    if 20.4<=t<20.75: burst(ov,int(hx),GY-20,t,20.4,"fire",0.35,12)
    heal(ov,int(hx),GY,t,25.0); heal(ov,int(hx),GY,t,50.2,1.6)
    if 22<=t<23: od.rectangle([int(hx)-3,GY-60,int(hx)+3,GY-52],fill=(230,60,90,int(255*(1-(t-22)))))
    aura(ov,int(hx),GY,t,28.0,3.0,(255,200,80))
    # teleport
    if 31.0<=t<32.0: 
        k=(t-31)/1.0; glow(ov,25,GY-20,26*(1-abs(k-0.5)*1.4),(190,120,255),200); glow(ov,45+15*k,GY-20,22*(0.3+k*0.5),(190,120,255),150*k)
    # summon
    if 34<=t<35.2:
        k=(t-34)/1.2; od.ellipse([400-46*k,GY-8,400+46*k,GY+6],outline=(200,60,200,int(255*(1-k*0.5))),width=2); glow(ov,400,GY-30,36*(1-k*0.4),(180,40,200),140*(1-k))
    # explosion
    explosion(ov,t,44.3)
    # coins
    for j,t0 in enumerate([46.0,46.4,46.8]): coin(d,400,GY-10,t0,t)
    # chest
    if t>=47.2:
        op=clamp((t-48)/0.5); rect(d,420,GY-16,26,16,(130,86,40)); rect(d,420,GY-19-int(8*op),26,5,(150,100,48)); rect(d,431,GY-10,4,4,(240,210,60))
        if op>0: glow(ov,433,GY-14,24*op,(255,230,120),200*(1-0.4*op))
    # level up
    if 50<=t<53.5:
        k=clamp((t-50)/0.5); beam=ease(k); a=int(190*(1-clamp((t-52.5)/1)))
        od.rectangle([hx-16*beam,0,hx+16*beam,GY],fill=(255,222,110,a//2)); glow(ov,hx,GY-20,34,(255,230,120),a)
        rnd=random.Random(2)
        for n in range(26):
            ph=((t-50)*0.7+rnd.random())%1; px=hx+rnd.uniform(-22,22); py=GY-ph*180
            od.rectangle([px-1,py-1,px+1,py+1],fill=(255,240,160,int(a*(1-ph))))
    im=Image.alpha_composite(im.convert("RGBA"),ov).convert("RGB")
    # HP bars
    d=ImageDraw.Draw(im)
    if t>=4:
        bar(d,int(hx)-12,GY-48,24,hero_hp(t),(220,60,70))
    big=im.resize((W*2,H*2),Image.NEAREST); bd=ImageDraw.Draw(big)
    # HUD text
    cur=None
    for tt,e in EV:
        if tt<=t<tt+1.6 and e not in ("monster_hurt","land","dash","sword_swing"): cur=(tt,e)
    if cur:
        tt,e=cur; a=int(255*clamp(1-(t-tt-1.0)/0.6))
        bd.rectangle([0,H*2-44,W*2,H*2],fill=(8,10,20)); 
        bd.text((18,H*2-38),"SFX   "+label_for(e),font=F_SM,fill=(255,235,170))
    for th,txt in ((41.1,"BLOCK"),(42.25,"-87"),(43.55,"-142 CRIT!")):
        if th<=t<th+0.9:
            k=(t-th)/0.9; bd.text((776,230-int(70*ease(k))),txt,font=F_MID,fill=(255,int(230-60*(txt!="BLOCK")),90,int(255*(1-k))) if False else (255,235,120) if txt!="BLOCK" else (230,235,255),anchor="mm",stroke_width=2,stroke_fill=(60,30,10))
    amp=sum(a*max(0,1-(t-t0)/du) for t0,a,du in ((41.0,5,0.3),(42.2,6,0.3),(43.5,8,0.35),(44.3,13,0.8)) if t0<=t<t0+du)
    if amp>0.5:
        from PIL import ImageChops
        rr=random.Random(i); big=ImageChops.offset(big,int(rr.uniform(-amp,amp)),int(rr.uniform(-amp,amp))); bd=ImageDraw.Draw(big)
    if 50<=t<53.5:
        k=clamp((t-50)/0.4); a=clamp(1-(t-52.6)/0.9)
        bd.text((W,150),"LEVEL UP!",font=F_BIG,fill=(255,225,110),anchor="mm",stroke_width=3,stroke_fill=(120,70,10))
    if 53.5<=t<56:
        bd.text((W,150),"QUEST COMPLETE",font=F_MID,fill=(255,255,255),anchor="mm",stroke_width=2,stroke_fill=(30,30,60))
    if t>=56:
        k=clamp((t-56)/0.8); shade=Image.new("RGBA",big.size,(10,12,24,int(255*min(1,k*1.2)))); big=Image.alpha_composite(big.convert("RGBA"),shade).convert("RGB"); bd=ImageDraw.Draw(big)
        a=clamp((t-57)/0.8)
        if a>0:
            c=lambda col:tuple(int(v*a) for v in col)
            bd.text((W,H-92),"Composed Sound Effects",font=F_BIG,fill=c((255,235,170)),anchor="mm")
            bd.text((W,H-34),"every sound in this scene was layered from the LegroSFX packs",font=F_SM,fill=c((190,195,220)),anchor="mm")
            bd.text((W,H+30),"26 sounds  -  bow draw + whoosh + release  -  heal + whoosh + shimmer  -  ...",font=F_SM,fill=c((200,205,230)),anchor="mm")
            bd.text((W,H+64),"each one has 3 variations, played at random",font=F_SM,fill=c((200,205,230)),anchor="mm")
    return big
if __name__=="__main__":
    out=sys.argv[1]; only=int(sys.argv[2]) if len(sys.argv)>2 else None
    if only is not None:
        for t in (4.0,6.2,10.5,14.3,17.9,25.5,31.5,34.5,44.6,50.8,54.5,58):
            frame(int(t*FPS)).save(os.path.join(out,"chk_%05.1f.png"%t))
        sys.exit()
    p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","%dx%d"%(W*2,H*2),"-r",str(FPS),"-i","-","-c:v","libx264","-preset","medium","-crf","19","-pix_fmt","yuv420p",out],stdin=subprocess.PIPE)
    for i in range(int(DUR*FPS)):
        p.stdin.write(frame(i).tobytes())
    p.stdin.close(); p.wait()
