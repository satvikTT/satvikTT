"""Generate the profile as self-contained SVGs, with no web fonts or remote images."""
from __future__ import annotations

import argparse
import base64
import json
import math
import random
import textwrap
from collections import defaultdict
from datetime import date, timedelta
from html import escape
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets"
PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
ICONS = json.loads((ROOT / "icons.json").read_text(encoding="utf-8"))
BG, WHITE, INK, MUTED, LINE = "#060506", "#faf8f7", "#e6e3e3", "#a19a9f", "#2d2428"
RED, PINK = "#ff302f", "#ff635c"
HEAT = ["#251e21", "#63151c", "#b21620", "#f43332", "#ff9581"]
LANG = ["#ee272a", "#f7e5dd", "#9b2931", "#fc7564", "#967885"]
DAY = timedelta(days=1)

DEFS = """
<defs>
  <radialGradient id="glow">
    <stop stop-color="#c30015" stop-opacity=".38"/>
    <stop offset=".62" stop-color="#8f000e" stop-opacity=".14"/>
    <stop offset="1" stop-color="#56000a" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="bars" x1="0" y1="1" x2="0" y2="0">
    <stop stop-color="#860b17"/><stop offset=".78" stop-color="#ef2527"/>
    <stop offset="1" stop-color="#ff6458"/>
  </linearGradient>
  <linearGradient id="led" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="#ff5142"/><stop offset=".55" stop-color="#f81821"/>
    <stop offset="1" stop-color="#d70b1b"/>
  </linearGradient>
  <linearGradient id="wire" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="#ff5547"/><stop offset="1" stop-color="#790e20"/>
  </linearGradient>
  <filter id="bloom" x="-30%" y="-70%" width="160%" height="240%">
    <feGaussianBlur stdDeviation="7"/>
  </filter>
</defs>
<style>
text{font-family: "SFMono-Regular",Consolas,"Liberation Mono","DejaVu Sans Mono",monospace}
@media (prefers-reduced-motion:no-preference){
  .spark{animation:twinkle 5s ease-in-out infinite alternate}
  .spark.b{animation-delay:-3s}
  .cursor{animation:twinkle 2.6s ease-in-out infinite alternate}
  @keyframes twinkle{from{opacity:.42}to{opacity:1}}
}
</style>"""

def f(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")


class Canvas:
    def __init__(self, mobile=False, width=None):
        self.mobile = mobile
        self.w = width or (460 if mobile else 1000)
        self.m = 22 if mobile else 38
        self.right = self.w - self.m
        self.parts = []

    def put(self, item):
        self.parts.append(item)

    def rect(self, x, y, w, h, fill, radius=0, extra=""):
        self.put(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{f(radius)}" fill="{fill}"{extra}/>')

    def text(self, x, y, value, size=20, color=INK, weight=400, align="start", limit=None):
        s = str(value)
        fit = ""
        # Keep long labels inside their column even when the platform swaps monospace fonts.
        if limit and len(s)*size*.615 > limit:
            fit = f' textLength="{f(limit)}" lengthAdjust="spacingAndGlyphs"'
        self.put(f'<text x="{f(x)}" y="{f(y)}" fill="{color}" font-size="{f(size)}" font-weight="{weight}" text-anchor="{align}"{fit}>{escape(s)}</text>')

    def rule(self, y):
        self.rect(self.m, y, self.right-self.m, 1.2, LINE)

    def section(self, x, y, label, hint=""):
        size = 21 if self.mobile else 24
        self.rect(x, y-14, 12, 12, RED, 1.6)
        self.text(x+24, y, label, size, WHITE, 700)
        if hint:
            self.text(x+24+size*.6*len(label)+18, y-1, hint, 14 if self.mobile else 16, MUTED)

    def svg(self, height, title, desc="", simple=False):
        bits = "" if simple else DEFS
        if simple:
            bits = '<style>text{font-family:Consolas,"Liberation Mono","DejaVu Sans Mono",monospace}</style>'
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{self.w}" height="{height}" viewBox="0 0 {self.w} {height}" role="img" aria-labelledby="t d">'
                f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>{bits}'
                f'<rect width="100%" height="100%" fill="{BG}"/>')
        result = head + "\n".join(self.parts) + "</svg>\n"
        ElementTree.fromstring(result)
        return result


# Each letter is a 5 × 7 LED matrix. The thinner I has three columns.
GLYPHS = {
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "V": ["10001","10001","10001","10001","10001","01010","00100"],
    "I": ["111","010","010","010","010","010","111"],
    "K": ["10001","10010","10100","11000","10100","10010","10001"],
}


def wordmark(c, x, y, width):
    step = width/33
    side = step*.874
    tiles = []
    offset = 0
    for glyph in GLYPHS.values():
        for row, line in enumerate(glyph):
            for col, value in enumerate(line):
                if value == "1":
                    a, b = x + (offset+col)*step, y+row*step
                    tiles.append(f'M{f(a+1)} {f(b)}h{f(side-2)}q1 0 1 1v{f(side-2)}q0 1 -1 1h-{f(side-2)}q-1 0 -1 -1v-{f(side-2)}q0 -1 1 -1z')
        offset += len(glyph[0])+1
    c.put(f'<path id="name" d="{"".join(tiles)}" fill="url(#led)" stroke="#ff7160" stroke-width=".5"/>')
    c.put('<use xlink:href="#name" filter="url(#bloom)" opacity=".34"/>')
    c.put('<use xlink:href="#name"/>')


def planet(c, mx, my, scale):
    """Pixel ring system. Rotate into ring coordinates, then depth-test against the globe."""
    c.put(f'<g transform="translate({mx} {my}) scale({scale})">')
    c.put('<circle r="176" fill="url(#glow)"/>')
    rng = random.Random(27)
    for i in range(83):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(92, 151)
        xx, yy = r*math.cos(a), r*math.sin(a)*.84
        sz = rng.choice([1.5, 2, 2.5, 3])
        c.rect(xx, yy, sz, sz, rng.choice(["#65212a","#903338","#541820","#d63332"]))
    for i,(x,y,s) in enumerate([(-115,-70,3.7),(-75,-105,2),(103,68,3.6),(129,24,2),(-44,110,2.3),(68,-95,3)]):
        c.put(f'<path class="spark {"b" if i%2 else "a"}" fill="#ff6a60" transform="translate({x} {y}) scale({s})" d="M-0.5 -2.5h1v2h2v1h-2v2h-1v-2h-2v-1h2z"/>')
    portrait = ROOT / "portrait.png"
    if portrait.exists():
        data = base64.b64encode(portrait.read_bytes()).decode("ascii")
        c.put(f'<image x="-132" y="-132" width="264" height="264" preserveAspectRatio="xMidYMid meet" xlink:href="data:image/png;base64,{data}"/>')
        c.put('</g>')
        return
    palette = ["#170609","#28080e","#440a12","#610a14","#850b19","#aa0e1b",
               "#c61520","#e41a21","#ff2a28","#ff4739","#ff6856","#ff8e74","#ffb699","#ffddc9"]
    groups = defaultdict(list)
    a = math.radians(25)
    for j in range(-34, 35):
        for i in range(-42, 43):
            x,y = i*3.8, j*3.8
            u = x*math.cos(a)-y*math.sin(a)
            v = y*math.cos(a)+x*math.sin(a)
            r = math.hypot(x,y)/91
            rr = math.hypot(u,v/.223)
            shade = None
            if r<=1:
                z = math.sqrt(1-r*r)
                # Bands curve toward the visible pole. A soft shadow runs under the rings.
                lat = (v/91)*.97 - z*.223
                light = (-.58*x-.78*y)/91+.24*z
                stripe = .69*math.sin(26*lat)+.57*math.sin(lat*56)+.34*math.sin(lat*13+.7)
                shade = 2.2+7.35*light+stripe+rng.uniform(-.98,.98)
                shade += (1 if (i+j)%2 else -1)*.42
                if 0 < lat < .18: shade -= 2.2
                if lat<-.60: shade+=.8
                if r>.958: shade=max(4+4*(1-light),shade)
                if r>.986: shade+=1.2
            if (r>1 or v>0) and 105<rr<161:
                ring = 0
                if rr<117: ring = 4
                elif rr<122: ring = 9
                elif rr<126: ring = 1
                elif rr<144: ring = 11 if rr<139 else 8
                elif rr<150: ring = 0
                elif rr<155: ring = 6
                elif rr<158: ring = 2
                if ring:
                    shade=ring+(1 if u<0 else -1)+rng.uniform(-1.1,1.1)
                    if v<0 and u>0: shade-=2
            if shade is not None:
                ind = max(0,min(len(palette)-1,round(shade)))
                groups[ind].append(f'M{f(x-1.78)} {f(y-1.78)}h3.56v3.56h-3.56z')
    for idx, parts in groups.items():
        c.put(f'<path fill="{palette[idx]}" d="{"".join(parts)}"/>')
    c.put("</g>")


def header(c):
    if c.mobile:
        planet(c,230,118,.845)
        wordmark(c,37,248,388)
        c.text(230,371,PROFILE['name'],24,WHITE,700,"middle",411)
        c.text(230,400,PROFILE['subtitle'],16,INK,400,"middle",416)
        return 431
    planet(c,177,157,1)
    wordmark(c,358,61,592)
    c.text(358,242,PROFILE["name"],27,WHITE,700,limit=345)
    c.text(606,241,"/ ",22,"#7f696e")
    c.text(637,241,"@"+PROFILE['username'],22,PINK,limit=290)
    c.rect(360,263,9.5,9.5,RED,1.2, ' class="cursor"')
    c.text(383,275,PROFILE["subtitle"],19,INK,limit=560)
    return 316


def about(c, y):
    c.rule(y)
    c.section(c.m,y+45,"about","git log --graph")
    mobile=c.mobile
    x=c.m+6
    nodes=[]
    top=y+87
    for branch, line in PROFILE["about"]:
        lines=textwrap.wrap(line, width=39 if mobile else 62)
        if mobile and len(lines)==2:
            # Balance the two lines to avoid leaving one word on its own.
            for n in range((len(line)+1)//2,40):
                candidate=textwrap.wrap(line, width=n)
                if len(candidate)==2:
                    lines=candidate
                    break
        nodes.append((branch,lines,top))
        top+= (34+len(lines)*21 if mobile else 42+(len(lines)-1)*25)
    c.rect(x-1.5,nodes[0][2],3,nodes[-1][2]-nodes[0][2],"url(#wire)")
    for i,(branch,lines,yy) in enumerate(nodes):
        col=[PINK, RED, "#ef2529","#d81d24","#ae1720"][min(i,4)]
        if i==0:
            c.rect(x-7.5,yy-7.5,15,15,BG,2.4,f' stroke="{PINK}" stroke-width="2.6"')
            c.rect(x-3,yy-3,6,6,RED,1)
        else:
            c.rect(x-6,yy-6,12,12,col,1.5)
        c.text(x+26,yy+6,branch,15 if mobile else 17,PINK if not i else MUTED,700 if not i else 400,limit=145)
        for j,part in enumerate(lines):
            c.text(x+26 if mobile else 224,yy+(29+j*21 if mobile else 6+j*25),
                   part,15.8 if mobile else 19,WHITE if not i else INK,400,limit=c.right-(x+26 if mobile else 224))
    return top+(4 if mobile else -2)


def icon(c, name, x,y, size, color):
    c.put(f'<g transform="translate({f(x-size/2)} {f(y-size/2)}) scale({f(size/24)})">')
    if name=="pytorch":
        c.put(f'<path d="M12.3 1.1 5.2 8.2a9.3 9.3 0 1 0 13.2 0" fill="none" stroke="{color}" stroke-width="3"/><circle cx="15.95" cy="4.39" r="1.93" fill="{color}"/>')
    elif name=="python":
        c.put(f'<path fill="{color}" d="{ICONS[name]}"/>')
        first=ICONS[name].split('zm13.09')[0]+'z'
        c.put(f'<path fill="#4896d0" d="{first}"/>')
    else:
        c.put(f'<path fill="{color}" d="{ICONS[name]}"/>')
    c.put('</g>')


def stack(c, y):
    c.rule(y)
    items=PROFILE["stack"]
    c.section(c.m,y+43,"stack","ls ~/tools")
    columns=4 if c.mobile else 8
    width=(c.w-2*c.m)/columns
    for i,(key,label,col) in enumerate(items):
        x=c.m+width*(.5+i%columns)
        top=y+100+i//columns*94
        icon(c,key,x,top,40 if c.mobile else 44,col)
        c.text(x,top+46,label,15 if c.mobile else 17,INK,400,'middle',width-4)
    return y+181+94*((len(items)-1)//columns)


def summary(data):
    ordered=sorted(date.fromisoformat(k) for k, value in data["days"].items() if value[0]>0)
    active_weeks=set()
    last=None
    best=current=0
    for day in ordered:
        active_weeks.add(day-timedelta(days=(day.weekday()+1)%7))
        current=current+1 if last and last+DAY==day else 1
        best=max(best,current)
        last=day
    return [('repos',data['repos']),('commits',data['commits']),('days',len(ordered)),
            ('weeks',len(active_weeks)),('streak',best)]


def bars(c,y,data):
    c.section(c.m,y+46,"stats")
    pairs=summary(data)
    width=416 if c.mobile else 446
    baseline=y+234
    top=max(max(n for _,n in pairs),1)
    for i,(label,value) in enumerate(pairs):
        cx=c.m+width*(i+.5)/len(pairs)
        high=138*value/top
        if value: high=max(3,high)
        bar=50 if c.mobile else 54
        c.rect(cx-bar/2,baseline-high,bar,high,"url(#bars)",1.6)
        for j in range(7,int(high)-1,7):
            c.rect(cx-bar/2,baseline-j,bar,1.6,BG,0,' opacity=".57"')
        if high>2:
            c.rect(cx-bar/2,baseline-high,bar,1.55,"#ff8775",.6)
        c.text(cx,baseline-high-10,f"{value:,}",19 if c.mobile else 20,WHITE,700,"middle",width/5-4)
        c.text(cx,baseline+29,label,15.5 if c.mobile else 16.5,INK,400,"middle")
    c.text(c.m,y+302,"Active days & weeks · best streak in days",14 if c.mobile else 15,MUTED,limit=width)
    return y+332


def language_rows(counts):
    rows=sorted(((k,n) for k,n in counts.items() if n>0),key=lambda pair:(-pair[1],pair[0]))
    if len(rows)>5:
        rows=rows[:4]+[('Other',sum(v for k,v in rows[4:]))]
    total=sum(v for _,v in rows)
    if not total: return []
    shares=[100*v/total for _,v in rows]
    cells=[int(s) for s in shares]
    missing=100-sum(cells)
    for i in sorted(range(len(rows)),key=lambda i:shares[i]-cells[i],reverse=True)[:missing]:
        cells[i]+=1
    return [(name,p,share,LANG[i]) for i,((name,n),p,share) in enumerate(zip(rows,cells,shares))]


def languages(c,y,data):
    x=c.m if c.mobile else 536
    c.section(x,y+46,"languages")
    rows=language_rows(data["languages"])
    if rows:
        colors=[col for _,n,_,col in rows for i in range(n)]
        for i,col in enumerate(colors):
            c.rect(x+16.8*(i%10),y+88+16.8*(i//10),14.35,14.35,col,1.45)
        start=x+189
        spacing=36 if len(rows)<5 else 34
        for i,(label,rounded,share,col) in enumerate(rows):
            base=y+177+spacing*(i-(len(rows)-1)/2)
            c.rect(start,base-12,12,12,col,1.5)
            c.text(start+24,base,label,16.5 if c.mobile else 17.5,INK,400,limit=c.right-start-85)
            value=f"{rounded}%" if rounded else "<1%"
            c.text(c.right,base,value,17,WHITE,700,"end")
        n=sum(data["languages"].values())
        c.text(x,y+302,f"Primary language across {n} public repos",14 if c.mobile else 15,MUTED)
    else:
        c.text(x,y+170,"No primary languages reported yet.",16,MUTED)
    return y+332


def calendar(c,y,data):
    c.rule(y)
    c.section(c.m,y+45,"activity")
    total=sum(n for n,l in data['days'].values())
    mobile=c.mobile
    c.text(c.right,y+45,f"{total:,} contributions",16 if mobile else 19,PINK,700,"end",210 if mobile else 460)
    end=date.fromisoformat(data['as_of'])
    first=end-timedelta(days=364)
    first-=timedelta(days=(first.weekday()+1)%7)
    columns=(end-first).days//7+1
    left=c.m if mobile else c.m+48
    step=(c.right-left)/columns
    size=step*(.84 if mobile else .84)
    top=y+(91 if mobile else 102)
    for idx,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        if not mobile:
            c.text(c.m,top+step*idx+size-1,label,15,MUTED)
    last_label=-999
    for i in range(columns):
        start=first+timedelta(weeks=i)
        x=left+i*step
        if start.day<=7 and i<columns-1 and x-last_label>(53 if mobile else 38):
            c.text(min(x,c.right-29),top-12,start.strftime("%b"),13 if mobile else 15,MUTED)
            last_label=x
        for j in range(7):
            current=start+timedelta(days=j)
            if current>end: break
            _,level=data["days"].get(current.isoformat(),(0,0))
            c.rect(x,top+j*step,size,size,HEAT[level],1 if mobile else 2)
    y2=round(top+step*7+31)
    c.text(c.m,y2,"Last year  /  "+end.strftime('%d %b %Y'),13.5 if mobile else 15.5,MUTED)
    span=14 if mobile else 18
    for i,col in enumerate(HEAT):
        c.rect(c.right-(5-i)*span-47,y2-span+4,span-3,span-3,col,1.3)
    c.text(c.right-5*span-57,y2,"less",13 if mobile else 15,MUTED,400,'end')
    c.text(c.right,y2,'more',13 if mobile else 15,MUTED,400,'end')
    c.rule(y2+29)
    return y2+30


def profile(data, mobile):
    c=Canvas(mobile)
    y=stack(c,about(c,header(c)))
    c.rule(y)
    if mobile:
        y=bars(c,y,data)
        c.rule(y)
        y=languages(c,y,data)
    else:
        bars(c,y,data)
        c.rect(509,y+32,1,269,LINE)
        y=languages(c,y,data)
    height=calendar(c,y,data)
    desc = " ".join(item[1] for item in PROFILE["about"])+" Tools: "+", ".join(row[1] for row in PROFILE["stack"])+". "
    desc += ", ".join(f"{k} {v}" for k,v in summary(data))+"."
    return c.svg(height,PROFILE["name"]+" | @"+PROFILE["username"],desc)


def link_image(label,mobile):
    wide=label.startswith("Ollama")
    c=Canvas(mobile,(156 if wide else 152) if mobile else (340 if wide else 330))
    h=59 if mobile else 76
    size=15 if mobile else 19
    arrow=14 if mobile else 18
    x=c.w/2+(len(label)*size*.60+arrow+12)/2-arrow
    y=h/2-arrow/2
    c.text(c.w/2-arrow/2-5,h/2+size*.34,label,size,WHITE,700,'middle')
    c.put(f'<path d="M1 15 15 1 M2 1H15V14" transform="translate({f(x)} {f(y)}) scale({f(arrow/16)})" fill="none" stroke="{PINK}" stroke-width="2.15"/>')
    return c.svg(h,label,simple=True)


def build(data):
    OUT.mkdir(exist_ok=True)
    files={}
    for mobile in [False,True]:
        suffix="-mobile" if mobile else ""
        files["profile"+suffix]=profile(data,mobile)
        for key,label in [('ids','AI-IDS'),('ollama','Ollama' if mobile else 'Ollama security'),('contact','LinkedIn')]:
            files[key+suffix]=link_image(label,mobile)
    for name,svg in files.items():
        (OUT/(name+'.svg')).write_text(svg,encoding='utf-8')


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--refresh",action="store_true",help="Read public activity with GitHub's API")
    args=parser.parse_args()
    snap=ROOT/"snapshot.json"
    if args.refresh:
        from update import fetch
        data=fetch(PROFILE["username"])
    else:
        data=json.loads(snap.read_text(encoding="utf-8"))
    build(data)
    if args.refresh:
        snap.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n",encoding="utf-8")
