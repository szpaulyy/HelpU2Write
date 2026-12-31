"""Independent mechanics, optics and electricity checks for physics exam items."""
import math
import re
import unicodedata
from fractions import Fraction

import cv2
import numpy as np

from geometry_n import checked


NUMBER = r"[0-9]+(?:\.[0-9]+)?"


def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).replace("−", "-")


def has(text, *concepts):
    return all(concept in text for concept in concepts)


def stem_of(question):
    text = normalize(question.get("text", ""))
    return text.split("()", 1)[0] if question.get("kind") == "choice" else text


def select(question, predicate, method, detail, false=False):
    options = question.get("options") or printed_options(question)
    if question.get("multiple") or len(options) != 4 or {key for key, _ in options} != set("ABCD"):
        return
    options = [(key, normalize(option)) for key, option in options]
    if len({option for _, option in options}) != 4:
        return
    verdicts = [(key, predicate(option)) for key, option in options]
    if any(verdict is None for _, verdict in verdicts):
        return
    candidates = [key for key, verdict in verdicts if verdict is (not false)]
    if len(candidates) == 1:
        return checked(candidates[0], method, detail)


def printed_options(question):
    if question.get("kind") != "choice":
        return []
    sections=normalize(question.get("text","")).split("()",1)
    if len(sections)!=2:
        return []
    choice_text=re.sub(r"(?<![A-Za-z])([A-D])、",r"\1.",sections[1])
    raw=re.split(r"([A-D])\.",choice_text)
    if len(raw)==7 and raw[1::2]==list("ACD"):
        second=re.split(r"(?<=[\u4e00-\u9fff])(B)(?=[\u4e00-\u9fff])",raw[2])
        if len(second)==3:
            raw[2:3]=second
    if raw[0] or len(raw)!=9:
        return []
    return list(zip(raw[1::2],raw[2::2]))


def meanings(*rules):
    def assess(option):
        matches = [verdict for pattern, verdict in rules if re.fullmatch(pattern, option.rstrip("。."))]
        if len(matches) == 1:
            return matches[0]
    return assess


def text_choice(q, stem):
    if has(stem, "封闭空气", "猛推", "压缩", "点燃", "在压缩过程中"):
        return select(q, meanings(
            ("压强(变小|减小)", False), ("压强(变大|增大)", True),
            ("对外界不做功", False), ("内能保持不变", False), ("内能增大", True),
            ("分子平均动能增大", True), ("分子平均动能(减小|不变)", False)),
            "快速压缩与分子动能", "快速压缩中外界对气体做正功，近似绝热，气体升温，分子平均动能增大。内能增大。压缩时气体也对推杆做负功。")
    if has(stem, "属于光的衍射"):
        return select(q, meanings(
            ("雨后天空出现彩虹", False), ("通过一条狭缝看日光灯观察到彩色条纹", True),
            ("肥皂膜在日光照射下呈现彩色", False), ("水中的气泡看上去特别明亮", False)),
            "光学现象分类", "有限宽度的单缝使光发生衍射。彩虹来自折射、色散和内反射，薄膜彩色来自干涉，明亮气泡与全反射有关。")
    if has(stem, "金属圆环", "不能", "产生感应电流"):
        return select(q, meanings(
            (r"图\([a-d]\)中,圆环在匀强磁场中向[左右]平移", False),
            (r"图\([a-d]\)中,圆环在匀强磁场中绕轴转动", True),
            (r"图\([a-d]\)中,圆环在通有恒定电流的长直导线旁向右平移", True),
            (r"图\([a-d]\)中,圆环向条形磁铁[NS]极平移", True)),
            "磁通量变化率", "圆环整体在匀强场中平移时 B、面积和夹角均不变，磁通量恒定。图中其余运动分别改变夹角或穿环磁感应强度。",
            false=True)
    if has(stem, "圆形轨道", "椭圆轨道", "B为远月点", "在A点变轨"):
        trajectories = re.search(r"圆形轨道(\d+).*?椭圆轨道(\d+)", stem)
        if not trajectories:
            return
        circle, ellipse = trajectories.groups()
        outward = rf"在轨道{ellipse}上从A向B运动过程中"
        return select(q, meanings(
            (outward + "动能逐渐减小", True), (outward + "动能逐渐增大", False),
            (outward + "加速度逐渐变大", False), (outward + "加速度逐渐变小", True),
            (rf"在轨道{ellipse}上机械能与在轨道{circle}上相等", False),
            (rf"利用引力常量和轨道{circle}的周期,可求出月球的质量", False)),
            "引力做功与轨道能量", "飞向远月点时月心距增加，引力做负功，动能下降，GM/r² 也随之减小。变轨改变半长轴与轨道能量。周期和引力常量之外，还需轨道半径。")
    if has(stem, "闭合铜线圈", "磁铁", "弹簧原长位置由静止释放", "振动最终也停止"):
        return select(q, meanings(
            ("有无线圈,磁铁经过相同的时间停止运动", False),
            ("磁铁靠近线圈时,线圈有扩张趋势", False),
            ("磁铁离线圈最近时,线圈受到的安培力最大", False),
            ("有无线圈,磁铁和弹簧组成的系统损失的机械能相同", True)),
            "初末状态的机械能差", "两次均从弹簧原长静止释放，末态均为同一重力与弹力平衡位置且静止。末态感应电流已消失。初末机械能差相同。")
    if has(stem, "反氢原子由正电子和反质子组成", "质量相等", "电荷等量异种", "动量守恒"):
        return select(q, meanings(
            (rf"已知氢原子的基态能量为(-{NUMBER})eV,则反氢原子的基态能量也为\1eV", True),
            (rf"已知氢原子的基态能量为-{NUMBER}eV,则反氢原子的基态能量也为{NUMBER}eV", False),
            ("一个中子可以转化为一个质子和一个正电子", False),
            ("一对正负电子等速率对撞,湮灭为一个光子", False),
            ("反氘核和反氘核的核聚变反应吸收能量", False)),
            "反氢束缚能和守恒律", "正反变换保留约化质量和电荷乘积，氢与反氢有相同的基态能量。另两种过程分别违反电荷守恒和动量守恒。反氘聚变的质量亏损与对应的氘聚变相同。")

def cropped(image, part):
    height = len(image)
    return image[round(part["top"] * height):round(part["bottom"] * height)]


def color(image, kind):
    b, g, r = cv2.split(image.astype(np.int16))
    if kind == "magenta":
        return (r-g > 65) & (b-g > 25) & (r < 235)
    return (b-r > 55) & (g-r > 25)


def components(mask, kernel=(1, 1)):
    enlarged = cv2.dilate(mask.astype("uint8"), np.ones(kernel, np.uint8))
    return cv2.connectedComponentsWithStats(enlarged)[2][1:]


def ridge(mask):
    boxes = [(x, y, w, h) for x, y, w, h, n in components(mask, (4, 4))
             if w > .14*mask.shape[1] and h > .045*mask.shape[0] and n > w*2]
    if len(boxes) != 1:
        return
    x, y, width, height = boxes[0]
    region = mask[y:y+height, x:x+width]
    xs, ys = [], []
    for col in range(width):
        points = np.flatnonzero(region[:, col])
        if len(points):
            if np.ptp(points) > .17*height:
                return
            xs.append(x+col)
            ys.append(y+float(np.median(points)))
    if len(xs) > .94*width:
        return np.array(xs), np.array(ys)


def plot(q, n, kind, series, unit):
    q["plot"] = dict(page=n, kind=kind, series=series, unit=unit)


def wave(q, n, image, page, part):
    region = cropped(image, part)
    curve = ridge(color(region, "magenta"))
    if curve is None:
        return
    xs, ys = curve
    blue_rows = color(region, "cyan").sum(1)
    baseline = int(np.argmax(blue_rows))
    if blue_rows[baseline] < len(xs)*.37:
        return
    amplitude = np.max(abs(ys-baseline))
    if amplitude < 15:
        return
    crossings = np.flatnonzero(np.diff(np.sign(np.where(ys-baseline>1, 1, -1))))
    front = len(ys)-1
    while front > 0 and abs(ys[front]-baseline) < .08*amplitude:
        front -= 1
    if front not in range(round(.65*len(ys)), round(.91*len(ys))):
        return
    step = max(5, len(ys)//45)
    behind = float(np.median(ys[front-2*step:front-step]))
    if abs(baseline-behind) < .2*amplitude or abs(ys[0]-baseline) > .13*amplitude:
        return
    # Confirm the rightward propagation arrow from its triangular head on a long horizontal dark run.
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    x0, x1 = int(xs[0]), int(xs[-1])
    top = max(0, round(ys.min()-.18*len(region)))
    ink = gray[top:round(ys.min())-4, x0:x1] < 100
    if not ink.size:
        return
    arrows = []
    for x, y, w, h, count in components(ink):
        if .16*len(xs) < w < .48*len(xs) and 4 < h < .06*len(region):
            trace = ink[y:y+h, x:x+w]
            half = max(3, w//8)
            left, right = trace[:, :half].sum(), trace[:, -half:].sum()
            if max(left, right) > 1.5*min(left, right):
                arrows.append(right > left)
    if arrows != [True]:
        return
    upward = bool(behind < baseline)
    in_phase = bool((behind < baseline) != (np.median(ys[step:2*step]) < baseline))
    plot(q, n, "横波的波前与平衡位置", {
        "波前距起点像素": [int(xs[front]-xs[0])],
        "波前后方相对平衡位置像素": [round(float(baseline-behind), 1)],
        "传播箭头方向": ["右"], "曲线水平交点": [int(xs[i]-xs[0]) for i in crossings],
    }, "纵坐标向上表示正位移。质点的初始运动方向由波前后方的位移判定。")
    return select(q, meanings(
        ("该波为纵波", False), ("该波为横波", True),
        ("质点S开始振动时向上运动", upward), ("质点S开始振动时向下运动", not upward),
        ("SP、两质点振动步调完全一致", in_phase),
        ("S、P两质点振动步调完全一致", in_phase),
        ("经过一个周期,质点S向右运动一个波长距离", False)),
        "传播方向、波前局部斜率和相位", "绳上质点竖直振动，波向右传播。波前后侧位移符号给出各质点起振方向。质点在平衡位置附近振动。")


def resistance_graph(q, n, image, page, part):
    region = cropped(image, part)
    curve = ridge(color(region, "magenta"))
    if curve is None:
        return
    xs, ys = curve
    end = (float(ys[0])+float(ys[-1]))/2
    if abs(ys[0]-ys[-1]) > .06*np.ptp(ys):
        return
    scales = []
    for x, y, width, height, _ in components(color(region, "cyan"), (8, 1)):
        if height > .13*np.ptp(ys) and width < .025*len(xs):
            scales.append((x+width//2, y, y+height))
    columns = sorted(set(x for x, _, _ in scales))
    if len(columns) != 2:
        return
    peak_indices = int(np.argmax(ys)), int(np.argmin(ys))
    negative, positive = peak_indices
    if any(abs(int(xs[i])-column) > .04*len(xs) for i, column in zip(peak_indices, columns)):
        return
    if not ys[negative] > end > ys[positive] or not negative < positive:
        return
    center = [i for i in range(negative, positive) if abs(ys[i]-end) < 1.2]
    if not center or len(center) > .16*len(xs):
        return
    middle = center[len(center)//2]
    if not negative+10 < middle < positive-10:
        return
    phase = [0, negative, middle, positive, len(xs)-1]
    plot(q, n, "有向阻力与飞行阶段", {
        "五个事件的横坐标像素": [int(xs[i]-xs[0]) for i in phase],
        "五个事件的阻力相对高度像素": [round(float(end-ys[i]), 1) for i in phase],
    }, "按图中两个虚线极值及零线交点依时间标注。向上为阻力正方向。")
    return select(q, meanings(
        ("从1t到3t,实验舱处于电磁弹射过程", False),
        ("从2t到3t,实验舱加速度大小减小", True),
        ("从3t到5t,实验舱内物体处于失重状态", False),
        ("4t时刻,实验舱达到最高点(?:的)?", False),
        ("3t时刻,实验舱达到最高点", True)),
        "有向阻力的零点与极值", "图中先为向下的阻力，越过第一个极值后其大小减小，到中间过零处时速率为零。上升减速段 a=g+|f|/m 随 |f| 减小。末段有电磁制动。")


def flowmeter(q, n, image, page, part):
    region = cropped(image, part)
    arrows = [(x,y,w,h) for x,y,w,h,count in components(color(region,"magenta"), (4,4))
              if .025*region.shape[1] < w < .075*region.shape[1] and w > 2*h]
    crosses = [(x+w/2,y+h/2) for x,y,w,h,count in components(color(region,"cyan"),(4,4))
              if .009*region.shape[1] < w < .024*region.shape[1] and .73 < w/h < 1.35]
    if len(arrows) != 1 or len(crosses)<12:
        return
    x,y,w,h = arrows[0]
    arrow = color(region,"magenta")[y:y+h,x:x+w]
    half=w//4
    left = arrow[:,:half].sum()
    right = arrow[:,-half:].sum()
    if max(left,right) < 1.5*min(left,right):
        return
    # Verify cross direction from both diagonals through the center of a magnetic symbol.
    marks = color(region,"cyan")
    good=0
    for a,b in crosses:
        a,b=round(a),round(b)
        if all(any(marks[b+j+k,a+i] for k in (-1,0,1)) for i,j in ((-4,-4),(4,4),(-4,4),(4,-4))):
            good += 1
    if good < 8:
        return
    items = item_positions(page,part,region.shape[1],len(image))
    m=[(a,b) for t,a,b,_,_ in items if re.fullmatch(r"[×BX ]*M[×X ]*",t)]
    nn=[(a,b) for t,a,b,_,_ in items if re.fullmatch(r"[×X ]*N[×X ]*",t)]
    if len(m)!=1 or len(nn)!=1 or abs(m[0][0]-nn[0][0])>.06*region.shape[1]:
        return
    if not min(m[0][1],nn[0][1]) < y+part["top"]*len(image) < max(m[0][1],nn[0][1]):
        return
    n_higher = bool((left>right) == (m[0][1]<nn[0][1]))
    plot(q,n,"流速箭头和磁场叉号",{
        "速度箭头":["向左" if left>right else "向右"], "磁场":["入纸面"],
        "电势较高的一端":["N" if n_higher else "M"],
    },"正电荷沿 v×B 偏转，电场与之反向。")
    return select(q, meanings(
        ("N点电势比M点高", n_higher), ("M点电势比N点高", not n_higher),
        ("U0正比于流量Q", True),
        ("在流量Q一定时,管道半径越小,U0越小",False),
        ("在流量Q一定时,管道半径越小,U0越大",True),
        ("若直径MN与磁场方向不垂直,测得的流量Q偏小",True)),
        "洛伦兹力平衡与流量关系","U₀=2rBv，Q=πr²v，故 U₀=2BQ/(πr)。定流量时缩小半径，电势差增大。直径与磁场夹角偏离直角时，读数乘以该夹角的正弦。",
        false=True)


def item_positions(page, part, width, height):
    return [(normalize(item["text"]), (item["x0"]+item["x1"])*width/2, item["y"]*height,
             item["x0"]*width, item["x1"]*width)
            for row in page.get("lines", []) for item in row.get("items", [])
            if part["top"] < item["y"] < part["bottom"]]


def scan(q, pages, files):
    if q.get("hold"):
        return
    stem=stem_of(q)
    result=text_choice(q,stem)
    if result:
        return result
    readers=(
        (("质点S", "做简谐运动", "在绳上形成波"),wave),
        (("电磁弹射", "电磁制动", "阻力f", "向上为正"),resistance_graph),
        (("等高线", "同一等高线", "直滑道", "不考虑阻力"),contours),
        (("线圈自感系数", "电容器电容", "三个相同的小灯泡", "忽略线圈电阻和电源内阻"),lamp_branches),
        (("电磁流量计", "势差为U0", "说法错误"),flowmeter),
        (("打点计时器", "圆盘半径", "这部分纸带"),ticker),
        (("双缝干涉", "手轮上的示数", "欧姆挡"),micrometer),
    )
    reader=next((fn for terms,fn in readers if has(stem,*terms)),None)
    if reader:
        tape_geometry=None
        for part in q.get("parts",[]):
            n=part["page"]
            if n not in files or n not in pages:
                continue
            try:
                image=cv2.imdecode(np.fromfile(files[n],dtype="uint8"),1)
            except OSError:
                continue
            if image is not None:
                if reader is ticker:
                    tape_geometry=tape_geometry or short_tape(n,image,pages[n],part)
                result=reader(q,n,image,pages[n],part)
                if result is not None or q.get("plot"):
                    if tape_geometry:
                        q["plot"]["series"].update(tape_geometry)
                    return result
def groups(indices):
    return [group for group in np.split(indices, np.flatnonzero(np.diff(indices)>1)+1) if len(group)]

def short_tape(n,image,page,part):
    h,w=image.shape[:2]
    tokens=item_positions(page,part,w,h)
    # The short tape is adjacent to the setup image. Require both captions and
    # both distance labels, plus the three printed dots and corresponding guides.
    anchors=[(x,y) for label,x,y,_,_ in tokens if label in ("图2","2") and
             any(t=="图1" and abs(v-y)<.006*h and u<x-.15*w for t,u,v,_,_ in tokens)]
    for x,y in anchors:
        labels=[[u for label,u,v,_,_ in tokens if label in variants and
                  x-.07*w<u<x and y-distance[1]*h<v<y-distance[0]*h]
                for variants,distance in ((("x1","X1","X"),(.03,.05)),(("x2","xz$"),(.018,.031)))]
        if any(len(a)!=1 for a in labels):
            continue
        l,r=round(x-.12*w),round(x+.07*w)
        t,b=round(y-.076*h),round(y-.055*h)
        gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
        dots=sorted((l+u+dx/2,t+v+dy/2) for u,v,dx,dy,count in components(gray[t:b,l:r]<80)
                    if .003*w<dx<.007*w and .75<dx/dy<1.4 and count>.55*dx*dy)
        if len(dots)!=3 or np.ptp([v for _,v in dots])>.002*h:
            continue
        a,c,e=[u for u,_ in dots]
        if not a<labels[0][0]<c<labels[1][0]<e:
            continue
        guide_top=round(max(v for _,v in dots)+.004*h)
        guide_end=round(y-.025*h)
        lengths=[max((len(group) for group in groups(np.flatnonzero((gray[guide_top:guide_end,
                   round(u)-2:round(u)+2]<110).any(axis=1)))),default=0) for u in (a,c,e)]
        if not lengths[1]>.021*h or not min(lengths[0],lengths[2])>lengths[1]+.004*h:
            continue
        return {"三点纸带原图页":[n],"三点纸带计数点横坐标":[round(float(u),1) for u in (a,c,e)]}


def ticker_differences(positions,interval):
    if len(positions)!=5 or interval<=0:
        return
    positions=np.asarray(positions,dtype=float)
    accelerations=np.diff(positions,n=2)/interval**2
    grouped=((positions[4]-positions[2])-(positions[2]-positions[0]))/(4*interval**2)
    mean=float(np.mean(accelerations))
    if not np.isfinite(accelerations).all() or not math.isfinite(grouped) or mean<=0:
        return
    if np.ptp(accelerations)>.07*mean or abs(grouped-mean)>.02*mean:
        return
    return accelerations,mean,grouped


def ticker(q,n,image,page,part):
    text=normalize(q["text"])
    setting=re.search(rf"时间间隔为({NUMBER})s,圆盘半径R=({NUMBER})m",text)
    if not setting:
        return
    interval,radius=map(float,setting.groups())
    if min(interval,radius)<=0:
        return
    h,w=image.shape[:2]
    items=item_positions(page,part,w,h)
    captures=[(x,y) for label,x,y,_,_ in items if label=="图4"]
    unit=[(x,y) for label,x,y,_,_ in items if label.endswith("cm")]
    if len(captures)!=1 or len(unit)!=1:
        return
    cx,cy=captures[0]
    ux,uy=unit[0]
    labels=sorted((y,x,t) for t,x,y,_,_ in items
                  if cx-.20*w<x<ux and uy-.065*h<y<cy and re.fullmatch(r"\d{1,3}\.\d{2}|\d{4,5}",t))
    if len(labels)!=4 or any(b[0]-a[0]<3 for a,b in zip(labels,labels[1:])):
        return
    # Read OCR decimal points independently of the dot geometry. A lost point can
    # only be recovered if the inferred reading agrees with the other distances.
    observed=[float(t) if "." in t else float(t)/100 for _,_,t in labels]
    if sum("." not in t for _,_,t in labels)>1 or not all(a<b for a,b in zip(observed,observed[1:])):
        return
    left=max(0,round(cx-.18*w))
    right=min(w,round(ux+.01*w))
    top=round(labels[0][0]-.034*h)
    bottom=round(labels[0][0]-.008*h)
    ink=cv2.cvtColor(image[top:bottom,left:right],cv2.COLOR_BGR2GRAY)<115
    dots=[(x+dx/2,y+dy/2) for x,y,dx,dy,count in components(ink)
          if .004*w<dx<.011*w and .72<dx/dy<1.35 and .6<count/(dx*dy)<.92]
    fits=[]
    for ref in dots:
        line=sorted(x for x,y in dots if abs(y-ref[1])<.002*h)
        if len(line)!=5 or min(np.diff(line))<.03*w:
            continue
        offsets=np.array(line[1:])-line[0]
        scale=float(np.dot(offsets,observed)/np.dot(offsets,offsets))
        if max(abs(offsets*scale-observed))<.012*max(observed):
            fits.append(tuple(line))
    if len(set(fits))!=1:
        return
    positions=np.array([0, *observed])*.01
    differences=ticker_differences(positions,interval)
    if differences is None:
        return
    accelerations,acc,grouped=differences
    speed=float(positions[2]/(2*interval))
    centripetal=speed**2/radius
    plot(q,n,"圆盘纸带的累计位移",{
        "计数点累计距离 cm":[0,*observed],
        "等时间二阶差分加速度 m/s²":[round(float(x),4) for x in accelerations],
        "两段逐差加速度 m/s²":[round(float(grouped),4)],
        "计数点时间间隔 s":[interval],
        "打B点速度 m/s":[speed], "纸带加速度 m/s²":[acc],
        "圆盘M点向心加速度 m/s²":[centripetal],
    },"累计距离由标签转录，与五个印刷计数点的像素间距交叉校验。")


def micrometer(q,n,image,page,part):
    h,w=image.shape[:2]
    items=item_positions(page,part,w,h)
    zeros=[(x,y) for label,x,y,_,_ in items if label=="0"]
    scale=[(int(label),x,y,x0) for label,x,y,x0,_ in items if re.fullmatch(r"\d{1,2}",label) and label!="0"]
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    for zx,zy in zeros:
        pair=[(number,x,y,x0) for number,x,y,x0 in scale
              if .05*w<x-zx<.13*w and abs(y-zy)<.045*h]
        if len(pair)!=2 or abs(pair[0][1]-pair[1][1])>.008*w:
            continue
        a,b=sorted(pair,key=lambda mark:mark[2])
        if a[0]-b[0]!=5 or not .013*h<b[2]-a[2]<.04*h:
            continue
        bounds=(round(a[2]-.025*h),round(b[2]+.015*h))
        right=round(min(a[3],b[3])-.003*w)
        scan=gray[bounds[0]:bounds[1],round(zx-.016*w):right]<105
        origin=round(zx-.016*w)
        vertical=groups(np.flatnonzero(scan.sum(0)>.60*len(scan)))
        if len(vertical)!=2:
            continue
        sleeve,edge=[int(np.median(g)) for g in vertical]
        if not sleeve+ .04*w<edge<sleeve+.09*w:
            continue
        ruled=groups(np.flatnonzero(scan[:,sleeve+3:edge-2].mean(1)>.94))
        every=groups(np.flatnonzero(scan[:,edge+4:].mean(1)>.54))
        inside=[round(float(np.mean(g))) for g in ruled]
        ticks=np.array([float(np.mean(g))+bounds[0] for g in every])
        if len(inside)!=3 or len(ticks)<8:
            continue
        dy=float(np.median(np.diff(ticks)))
        if not 5<dy<.011*h or np.ptp(np.diff(ticks))>.24*dy:
            continue
        a_idx,b_idx=[int(np.argmin(abs(ticks-mark[2]))) for mark in (a,b)]
        if b_idx-a_idx!=5 or any(abs(ticks[i]-m[2])>.33*dy for i,m in ((a_idx,a),(b_idx,b))):
            continue
        y0=inside[1]
        depth=round(1.8*dy)
        ticks_x=groups(np.flatnonzero(scan[y0-depth:y0+depth+1,sleeve+4:edge-2].sum(0)>1.2*dy))
        fixed=[float(np.mean(g))+sleeve+4 for g in ticks_x]
        if len(fixed)<4 or abs(fixed[0]+origin-zx)>.0035*w or np.ptp(np.diff(fixed))>.22*np.median(np.diff(fixed)):
            continue
        tick_slope=float(np.median(np.diff(fixed)))
        if edge-fixed[-1]>.96*tick_slope:
            continue
        signs=[scan[y0+3:y0+depth,round(f)].sum()>scan[y0-depth:y0-2,round(f)].sum() for f in fixed]
        if not signs[0] or any(c==d for c,d in zip(signs,signs[1:])):
            continue
        divisions=a[0]-(y0+bounds[0]-ticks[a_idx])/dy
        division_estimate=round(2*divisions)/2
        if abs(divisions-division_estimate)>.19:
            continue
        base=.5*(len(fixed)-1)
        value=base+division_estimate*.01
        plot(q,n,"测量头主尺和转动尺",{
            "主尺已过格数":[len(fixed)-1], "主尺 mm":[base],
            "转动尺标号":[a[0],b[0]],"转动尺估读格数":[division_estimate],
            "测量头读数 mm":[value],
        },"主尺每格 0.5 mm，转动尺每格 0.01 mm。以主尺基准线在相邻动尺刻线之间的位置估读。")
        return


def verify_formula(answer, part, text, label, target, draft, aliases=None):
    from work_checks import expression
    aliases=aliases or {}
    text=unicodedata.normalize("NFKC",text).replace("−","-")
    def mapped(raw):
        raw=raw.replace(r"\pi","π").replace(r"\theta","θ")
        for source,dest in aliases.items():
            raw=re.sub(source,dest,raw)
        return expression(raw)
    target_formula=mapped(target)
    values=[]
    prefix=rf"(?<![A-Za-z0-9_])(?:{label})\s*=\s*"
    texts=re.findall(prefix+r"([^\n，。；;]{1,95})",text)
    if not texts and re.fullmatch(r"[a-zA-Z0-9πθ\s*/().{}^+\\-]+",text.strip()):
        texts=[text.strip()]
    for raw in texts:
        raw=raw.strip().strip("$").rsplit("=",1)[-1].strip().rstrip(" 。.")
        proposed=mapped(raw)
        if proposed is not None and target_formula is not None:
            try:
                values.append((raw, proposed.equals(target_formula)))
            except ValueError:
                pass
    return dict(part=part,expected=target,claimed=[raw for raw,_ in values],
                status="conflict" if any(not okay for _,okay in values) else
                "match" if values else "unreadable" if answer else "missing",
                evidence=draft,sectionDraft=draft)


def projectile(stem,answer,parts):
    if not has(stem,"竖直向上抛出","到达最高点","最高点该物体炸裂","沿水平方向飞出",
               "重力加速度为g","不计空气阻力","落地点之间的距离"):
        return
    params=re.search(r"经过时间([a-z])到达最高点.*?质量分别为(\d*)m和(\d*)m,其中A以速度([a-z])沿",stem)
    if not params:
        return
    t,a,b,v=params.groups()
    a,b=int(a or 1),int(b or 1)
    if min(a,b)<=0 or max(a,b)>1000 or len({t,v,"g"})!=3:
        return
    ratio=Fraction(a,b)
    aliases={rf"(?<![A-Za-z]){t}(?![A-Za-z])":"s",rf"(?<![A-Za-z]){v}(?![A-Za-z])":"v"}
    # Also accept conventional juxtaposition of single-character variables.
    aliases={t:"s",v:"v"} if t not in "gv" and v not in "gs" else aliases
    def coefficient(value):
        return str(value) if value.denominator==1 else f"({value})"
    templates=[
        ("1",rf"{v}[_^]?\{{?0\}}?|0\s*{v}",f"g*{t}",f"最高点速度为零。由 {v}₀−g{t}=0，求得 {v}₀=g{t}。"),
        ("2",rf"{v}_?\{{?B\}}?|B\s*{v}",f"({ratio})*{v}",f"最高点爆炸前动量为零。B 与 A 反向，由动量大小相等得速率 {v}_B={coefficient(ratio)}·{v}。"),
        ("3","d",f"({1+ratio})*{v}*{t}",f"两块从相同高度以零竖直分速度下落，下落时间均为 {t}。水平位移方向相反，落地点相距 d={coefficient(1+ratio)}·{v}·{t}。"),
    ]
    return "最高点动量守恒与自由落体",[
        verify_formula(answer,key,parts.get(int(key),""),label,expected,draft,aliases)
        for key,label,expected,draft in templates]


def magnetic_motion(stem,answer,parts):
    if not has(stem,"磁感应强度为B的匀强磁场","不计粒子间相互作用","运动周期T与质量m",
               "两个粒子质量相等、电荷量均为q","粒子1的速度方向与磁场方向垂直",
               "粒子2的速度方向与磁场方向平行","在相同的时间内","半径为R","距离为d"):
        return
    claim1=parts.get(1,"")
    claim2=parts.get(2,"")
    ratio=re.search(r"v_?\{?1\}?\s*[:：/]\s*v_?\{?2\}?\s*=\s*([^，。；;\n]+)",claim2)
    ratio_claim=""
    if ratio:
        raw=ratio[1].strip()
        if ":" in raw or "：" in raw:
            lhs,rhs=re.split("[:：]",raw,maxsplit=1)
            raw=f"({lhs})/({rhs})"
        ratio_claim="ratio="+raw
    aliases={r"\|q_?\{?0\}?\|":"q",r"q_?\{?0\}?":"q","R":"r","θ":"s","π":"l"}
    return "洛伦兹力、弧长和同一运动时间",[
        verify_formula(answer,"1",claim1,"T","2*π*m/(q0*B)",
                       "洛伦兹力提供向心力。|q₀|vB=mv²/r，T=2πr/v=2πm/(|q₀|B)。",aliases),
        verify_formula(answer,"2a",ratio_claim,"ratio","R*θ/d",
                       "同一时间内粒子1通过弧长 Rθ，粒子2通过距离 d，速度大小之比为 Rθ:d。",aliases),
        verify_formula(answer,"2b",claim2,r"p_?\{?2\}?","q*B*d/θ",
                       "粒子1的角速度为 |q|B/m，所用时间为 mθ/(|q|B)。粒子2的动量大小为 |q|Bd/θ。",{**aliases,r"\|q\|":"q"}),
    ]


def runway(stem,answer,parts):
    if not has(stem,"质量为m的飞机在水平跑道上由静止","位移为x时速度为v","平均阻力为f",
               "跑道长度为L","加速度大小为a1","最大加速度大小为a2",
               "气流掠过飞机机翼","沿机翼向后下方运动","确定α的值"):
        return
    aliases={r"a_?\{?1\}?":"r",r"a_?\{?2\}?":"s","L":"l","x":"d","f":"q"}
    return "动能定理、停止距离和气流动量通量",[
        verify_formula(answer,"1",parts.get(1,""),"W","m*v^2/2+f*x",
                       "由 W−fx=mv²/2 得牵引力功 W=mv²/2+fx。",aliases),
        verify_formula(answer,"2",parts.get(2,""),"d","L*a2/(a1+a2)",
                       "到临界点速度满足 v²=2a₁d，随后以最大减速度制动，v²=2a₂(L−d)。消去 v 得 d=La₂/(a₁+a₂)。",aliases),
        verify_formula(answer,"3",parts.get(3,""),r"α|\\alpha","2",
                       "取固定的有效气流截面和固定的偏转角，密度近似恒定。单位时间掠过的气流质量与 u 成正比，气流竖直速度变化量也与 u 成正比。竖直动量每秒变化量与 u² 成正比，由第三定律得 α=2。"),
    ]


def cylinder(stem,answer,parts):
    if not has(stem,"金属圆筒A接高压电源的正极","金属线B接负极","电荷量为Q的负电荷到达A极",
               "电场强度大小2Ekrλ=","电荷量为q、质量为m","若3221rrrr-=-"):
        return
    from work_checks import comparison
    first=verify_formula(answer,"1",parts.get(1,""),"W","Q*U",
                         "负电荷从低电势 B 到高电势 A，电势能变化为 −QU，因此电场做功 QU。",{"Q":"q","U":"E"})
    second=parts.get(2,"")
    claims=re.findall(r"E[_\{]*3\}?\s*-\s*E[_\{]*2\}?\s*([<>=＜＞])\s*E[_\{]*2\}?\s*-\s*E[_\{]*1\}?",second)
    values=[{"<":"1","＜":"1",">":"0","＞":"0","=":"0"}[claim] for claim in claims]
    draft="圆周运动需向心力，mv²/r=2k|λq|/r，所以动能不随半径变化。电场力向内，电势能向外增加，增量为相应半径区间中对 2k|λq|/r 的积分。相等径向宽度内，外层场更弱，故 E₃−E₂<E₂−E₁。"
    item=comparison(answer,"2","1",values,draft)
    item["expected"]="E3−E2<E2−E1"
    item["claimed"]=claims
    item["sectionDraft"]=draft
    return "电场力功与同轴场中的圆轨道", [first,item]


def evaluate(stem,answer,parts,plot):
    stem=normalize(stem)
    if plot and plot.get("kind") in {"圆盘纸带的累计位移","测量头主尺和转动尺"}:
        from work_checks import comparison
        series=plot["series"]
        if plot["kind"]=="圆盘纸带的累计位移" and has(stem,"圆盘半径","这部分纸带"):
            targets=[float(f"{series[k][0]:.2g}") for k in (
                "纸带加速度 m/s²","圆盘M点向心加速度 m/s²")]
            block=normalize(parts.get(4,"")).rstrip("。.；;")
            acceleration=r"m/s(?:\^?2|²)"
            ordered=re.fullmatch(rf"([+-]?{NUMBER})(?:{acceleration})?[;,、]([+-]?{NUMBER})(?:{acceleration})?",block)
            if ordered:
                candidates=list(ordered.groups())
            else:
                by_label=[re.findall(rf"{label}(?:约为|为|=)({NUMBER}){acceleration}(?![A-Za-z0-9/])",block)
                          for label in ("纸带加速度","向心加速度")]
                candidates=[claims[0] for claims in by_label] if all(len(claims)==1 for claims in by_label) else []
            draft=(f"相邻累计位移二阶差除以 T²，纸带加速度约为 {targets[0]} m/s²。"
                   f"B 点瞬时速度由 AC/(2T) 求得，再用 aₙ=v²/R，向心加速度为 {targets[1]} m/s²。")
            items=[comparison(answer,"4",target,candidates[i:i+1],draft) for i,target in enumerate(targets)]
            # Both values belong to one grader section. Preserve a complete replacement draft.
            first=items[0]
            first["expected"]="、".join(map(str,targets))
            first["claimed"]=candidates
            if any(item["status"]=="conflict" for item in items):
                first["status"]="conflict"
            first["sectionDraft"]=draft
            distances=series.get("计数点累计距离 cm",[])
            grouped=series.get("两段逐差加速度 m/s²",[])
            intervals=series.get("计数点时间间隔 s",[])
            if len(distances)==5 and len(grouped)==len(intervals)==1:
                _,_,ac,_,ae=distances
                first["evidence"]+=(
                    f" 分两段复算，CE−AC=AE−2AC。"
                    f"以米计，a=({ae:g}−2×{ac:g})×0.01/[4×{intervals[0]:g}²]"
                    f"={grouped[0]:g} m/s²，与二阶差分均值相符。")
            items=[first]
            if (len(series.get("三点纸带计数点横坐标",[]))==3
                    and has(stem,"匀变速直线运动","相邻计数点间的时间间隔为T","打B点时小车的速度")):
                draft3="图2中 x1 标为 AB，x2 标为 AC。B 是时间中点，匀变速运动中间时刻速度等于 AC 段平均速度，v=x2/(2T)。"
                item=verify_formula(answer,"3",parts.get(3,""),"v","x2/(2T)",draft3,
                                    {r"x[_^]?\{?1\}?":"d",r"x[_^]?\{?2\}?":"r","T":"s"})
                items.insert(0,item)
            return "纸带二阶差分和向心加速度",items
        if plot["kind"]=="测量头主尺和转动尺" and has(stem,"双缝干涉","手轮上的示数"):
            value=round(series["测量头读数 mm"][0],3)
            block=normalize(parts.get(2,"")).rstrip("。.；;")
            ordered=re.fullmatch(rf"([AB])[;,、]([+-]?{NUMBER})(?:mm)?",block)
            alone=re.fullmatch(rf"([+-]?{NUMBER})(?:mm)?",block)
            raw=([ordered[2]] if ordered else [alone[1]] if alone else
                 re.findall(rf"总读数(?:为|=)?\s*({NUMBER})mm(?![A-Za-z0-9/])",block))
            draft=(f"主尺已露出 {series['主尺 mm'][0]:g} mm，转动尺为 "
                   f"{series['转动尺估读格数'][0]:g} 格，总读数 {value:.3f} mm。")
            item=comparison(answer,"2b",value,raw[-1:] if len(raw)==1 else [],draft)
            # A section replacement must preserve the separate slit-position answer.
            if ordered:
                item["sectionDraft"]=f"{ordered[1]}; {draft}"
            return "测量头主尺和转动尺",[item]
    for rule in (projectile,magnetic_motion,runway,cylinder):
        result=rule(stem,answer,parts)
        if result is not None:
            return result


def contours(q,n,image,page,part):
    region=cropped(image,part)
    gray=cv2.cvtColor(region,cv2.COLOR_BGR2GRAY)
    w=region.shape[1]
    y,x=np.where(color(region,"cyan"))
    if len(x)<100 or np.ptp(x)<.11*w:
        return
    span=np.ptp(x)
    left=x<np.min(x)+.75*span
    right=x>np.min(x)+.89*span
    if min(left.sum(),right.sum())<30:
        return
    a,b=np.polyfit(x[left],y[left],1)
    c,d=np.polyfit(x[right],y[right],1)
    if not .1<a<.6 or not c>a+.35:
        return
    tip=(b-d)/(c-a)
    if not np.min(x)+.73*span<tip<np.min(x)+.94*span:
        return
    guide_lengths=[(tip-np.min(x))*math.hypot(1,a),(np.max(x)-tip)*math.hypot(1,c)]
    if min(guide_lengths)<9 or guide_lengths[0]<1.5*guide_lengths[1]:
        return
    contours=sorted((int(u),int(u+dx)) for u,v,dx,dy,count in components(gray<85)
                    if .08*w<dx<.29*w and .57<dy/dx<1.15 and u<x.max()<u+dx+5)
    if len(contours)<4:
        return
    left_steps=np.diff([u for u,_ in contours])
    right_steps=-np.diff([u for _,u in contours])
    if min(right_steps)<=0 or min(left_steps)<1.5*max(right_steps):
        return
    plot(q,n,"两侧滑道和等高线间距",{
        "左、右滑道导线长度像素":[round(float(v),1) for v in guide_lengths],
        "等高线左缘间距像素":[int(v) for v in left_steps],
        "等高线右缘间距像素":[int(v) for v in right_steps],
    },"两段彩色导引的交点定位山顶，黑色轮廓外缘用于比较等高线疏密。")
    return select(q,meanings(
        ("小球沿MA运动的加速度比沿MB的大",False),
        ("小球沿MA运动的加速度比沿MB的小",True),
        ("小球分别运动到AB、点时速度大小不同",False),
        ("小球分别运动到A、B点时速度大小不同",False),
        ("若把等高线看成某静电场的等势线,则A点电场强度比B点大",False),
        ("若把等高线看成某静电场的等势线,则右侧电势比左侧降落得快",True)),
        "等高线的疏密与同一高度差",
        "A、B 同高，相同下降高度给出相同末速度。图上右侧滑道水平投影更短，斜率与沿坡加速度更大。相等电势间隔对应较小的图上距离，右侧电势下降更快。")


def lamp_branches(q,n,image,page,part):
    region=cropped(image,part)
    gray=cv2.cvtColor(region,cv2.COLOR_BGR2GRAY)
    b,g,r=cv2.split(region.astype(np.int16))
    lamp_mask=(r-b>38)&(g-b>35)&(g>180)
    w=region.shape[1]
    lamps=sorted((x+dx/2,y+dy/2) for x,y,dx,dy,count in components(lamp_mask,(4,4))
                 if .013*w<dx<.033*w and .79<dx/dy<1.23)
    if len(lamps)!=3:
        return
    x,y=map(np.array,zip(*lamps))
    gap=float(np.median(np.diff(x)))
    if gap<.04*w or np.ptp(np.diff(x))>.16*gap or np.ptp(y)>.12*gap:
        return
    cut_top=round(max(y)+.21*gap)
    cut_bottom=min(len(gray),round(np.median(y)+1.65*gap))
    left=round(x[0]-.21*gap)
    right=round(x[2]+.21*gap)
    mask=gray[cut_top:cut_bottom,left:right]<112
    if not mask.size:
        return
    bars=cv2.morphologyEx(mask.astype('uint8'),cv2.MORPH_OPEN,np.ones((1,round(.115*gap)),np.uint8))
    labels={}
    for i,column in enumerate(x):
        lines=sorted((row+dy/2,dx) for u,row,dx,dy,count in components(bars)
                     if dy<.07*gap and abs(left+u+dx/2-column)<.08*gap and dx<.5*gap)
        if len(lines)==2 and .055*gap<lines[1][0]-lines[0][0]<.2*gap:
            labels[i]=[size for _,size in lines]
    if set(labels)!={0,1}:
        return
    if not labels[0][0]>1.45*labels[0][1] or abs(labels[1][0]-labels[1][1])>.12*gap:
        return
    top=gray[max(0,round(min(y)-.68*gap)):round(min(y)-.20*gap),round(x[0]+.05*gap):round(x[2]-.05*gap)]<112
    lower=gray[round(max(y)+1.30*gap):cut_bottom,round(x[0]+.05*gap):round(x[2]-.05*gap)]<112
    if not top.size or not lower.size or max(top.mean(1))<.84 or max(lower.mean(1))<.84:
        return
    coil=gray[cut_top:cut_bottom,round(x[2]+.03*gap):round(x[2]+.12*gap)]<112
    if not coil.size or max(len(groups(np.flatnonzero(column))) for column in coil.T)<4:
        return
    plot(q,n,"三条并接支路及电容极板",{
        "三只灯泡中心横坐标像素":[round(float(v),1) for v in x],
        "第一支路两条电源极板像素":[int(v) for v in labels[0]],
        "第二支路两条电容极板像素":[int(v) for v in labels[1]],
    },"上下母线贯通，右支路有线圈弧，中心支路有等长电容极板。")
    return select(q,meanings(
        ("闭合瞬间,A1与A3同时亮起",False),
        ("闭合后,A2亮起后亮度不变",False),
        ("稳定后,A1与A3亮度一样",True),("稳定后,A1与A3亮度不同",False),
        ("稳定后,电容器的电荷量是CE",False),
        ("稳定后,电容器的电荷量是CE/2",True)),
        "直流稳态下的电容开路与线圈短路",
        "刚闭合时电感支路电流不能突变。稳态下电容支路断流，A₁、A₃ 构成同一回路，流过相同电流。两只相同灯泡均分电源电压，电容器电荷量为 CE/2。")




