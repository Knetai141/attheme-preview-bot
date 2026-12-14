import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2048
RED, AMB, VIO, BLU, GRN = (232,71,61), (242,162,62), (142,110,214), (84,156,221), (118,200,77)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def lerp(a,b,t): return tuple(int(a[i]*(1-t)+b[i]*t) for i in range(3))

def gradient(w,h,c1,c2,diag=True):
    y,x=np.mgrid[0:h,0:w]; t=((x/w+y/h)/2) if diag else y/h
    arr=np.zeros((h,w,3),np.float32)
    for i in range(3): arr[...,i]=c1[i]*(1-t)+c2[i]*t
    return Image.fromarray(arr.astype(np.uint8),'RGB')

def rrmask(w,h,r):
    m=Image.new('L',(w,h),0); ImageDraw.Draw(m).rounded_rectangle([0,0,w-1,h-1],r,fill=255); return m

# ---- фон ----
bg=gradient(S,S,(26,26,32),(38,20,22),diag=False)
y,x=np.mgrid[0:S,0:S]
glow=np.clip(1-np.hypot(x-S*0.78,y-S*0.18)/(S*0.7),0,1)**2*0.55
a=np.array(bg).astype(np.float32)
for i,c in enumerate(RED): a[...,i]=a[...,i]*(1-glow)+c*glow
img=Image.fromarray(a.astype(np.uint8),'RGB').convert('RGBA')

def place(layer,cx,cy,angle,shadow=True):
    global img
    layer=layer.rotate(angle,resample=Image.BICUBIC,expand=True)
    if shadow:
        sh=Image.new('RGBA',layer.size,(0,0,0,0)); sh.putalpha(layer.getchannel('A').point(lambda v:int(v*0.55)))
        sh=sh.filter(ImageFilter.GaussianBlur(38))
        img.alpha_composite(sh,(int(cx-layer.width/2)+10,int(cy-layer.height/2)+34))
    img.alpha_composite(layer,(int(cx-layer.width/2),int(cy-layer.height/2)))

# ---- задний телефон: список чатов ----
W,H=600,1120
ph=Image.new('RGBA',(W,H),(0,0,0,0))
body=Image.new('RGBA',(W,H),(62,62,72,255)); ph.paste(body,(0,0),rrmask(W,H,112))
scr=Image.new('RGBA',(W-28,H-28),(24,24,30,255)); ph.paste(scr,(14,14),rrmask(W-28,H-28,100))
d=ImageDraw.Draw(ph)
d.rounded_rectangle([14,14,W-14,150],100,fill=(36,36,44,255)); d.rectangle([14,100,W-14,150],fill=(36,36,44,255))
d.rounded_rectangle([60,60,300,80],10,fill=(235,235,240,255))
for i,c in enumerate((RED,AMB,VIO,BLU,GRN)):
    cy=240+i*165
    d.ellipse([60,cy-58,176,cy+58],fill=c)
    d.rounded_rectangle([206,cy-34,200+260,cy-12],11,fill=(238,238,242,255))
    d.rounded_rectangle([206,cy+10,200+190,cy+28],9,fill=(120,120,132,255))
place(ph,1370,1020,10)

# ---- передний телефон: чат с обоями-градиентом ----
W,H=660,1230
ph=Image.new('RGBA',(W,H),(0,0,0,0))
body=Image.new('RGBA',(W,H),(250,250,252,255)); ph.paste(body,(0,0),rrmask(W,H,120))
g=gradient(W-30,H-30,RED,AMB).convert('RGBA'); ph.paste(g,(15,15),rrmask(W-30,H-30,108))
d=ImageDraw.Draw(ph)
d.rounded_rectangle([15,15,W-15,165],108,fill=(40,22,24,235)); d.rectangle([15,110,W-15,165],fill=(40,22,24,235))
d.ellipse([58,58,128,128],fill=(255,255,255,255)); d.rounded_rectangle([156,80,380,104],12,fill=(255,255,255,255))
def bubble(x0,y0,x1,y1,col,lines):
    d.rounded_rectangle([x0,y0,x1,y1],46,fill=col)
    for (a,b,yy,c) in lines: d.rounded_rectangle([a,yy,b,yy+22],11,fill=c)
bubble(60,230,470,390,(255,255,255,240),[(96,380,272,(60,60,70,255)),(96,300,318,(150,150,160,255))])
bubble(190,430,600,600,(110,24,28,235),[(226,540,478,(255,255,255,255)),(226,460,526,(255,190,185,255))])
bubble(60,640,430,790,(255,255,255,240),[(96,340,690,(60,60,70,255)),(96,280,736,(150,150,160,255))])
bubble(240,830,600,960,(110,24,28,235),[(276,500,880,(255,255,255,255))])
d.rounded_rectangle([60,1090,W-60,1170],40,fill=(40,22,24,235)); d.rounded_rectangle([100,1122,400,1138],8,fill=(190,190,200,255))
d.ellipse([W-150,1100,W-76,1174],fill=AMB)
place(ph,880,1040,-8)

# ---- значок QQ ----
bs=420
b=Image.new('RGBA',(bs,bs),(0,0,0,0)); bd=ImageDraw.Draw(b)
bd.ellipse([0,0,bs-1,bs-1],fill=(255,255,255,255)); bd.ellipse([18,18,bs-19,bs-19],fill=RED+(255,))
f=ImageFont.truetype(FONT,190); bd.text((bs/2,bs/2+6),"QQ",font=f,fill=(255,255,255,255),anchor="mm")
place(b,1480,1500,0)

out=img.convert('RGB')
out.resize((1024,1024),Image.LANCZOS).save('bot_avatar_1024.png')
av=out.resize((640,640),Image.LANCZOS); av.save('bot_avatar_640.png')
# превью круглой обрезки
mask=Image.new('L',(640,640),0); ImageDraw.Draw(mask).ellipse([0,0,639,639],fill=255)
c=Image.new('RGB',(900,340),(18,18,22))
big=av.resize((300,300),Image.LANCZOS); c.paste(big,(20,20),mask.resize((300,300)))
for k,sz in enumerate((120,64,40)):
    sm=av.resize((sz,sz),Image.LANCZOS); c.paste(sm,(360+k*170+(120-sz)//2,20+(120-sz)//2),mask.resize((sz,sz)))
c.save('circle_preview.png')
