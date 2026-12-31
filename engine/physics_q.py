"""Verify ray diagrams against the printed trajectories."""
import re
import cv2
import numpy as np
from physics_p import cropped, has, meanings, plot, select, stem_of


def ray_curvature(mask):
    height, width = mask.shape
    if min(height,width)<120:
        return
    horizontal = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, round(.24 * width)), np.uint8))
    ground_rows = np.flatnonzero(horizontal.sum(axis=1))
    if not 1 <= len(ground_rows) <= 5:
        return
    ground = int(ground_rows[0])
    ground_x = np.flatnonzero(horizontal[ground])
    if len(ground_x) != int(ground_x[-1]-ground_x[0])+1:
        return
    center = (int(ground_x[0])+int(ground_x[-1])) // 2
    span = int(ground_x[-1]-ground_x[0])
    if ground < .25 * height:
        return
    strip = mask[:ground, center-round(span*.08):center+round(span*.08)]
    vertical = cv2.morphologyEx(strip, cv2.MORPH_OPEN, np.ones((max(3,round(span*.17)),1),np.uint8))
    candidates = np.flatnonzero(vertical.sum(axis=0) >= .22*span)
    if not 1 <= len(candidates) <= 5:
        return
    axis = center-round(span*.08)+round(float(np.median(candidates)))
    # The ray fan starts at the row with uninterrupted ink on both sides.
    support = mask[max(0,ground-round(.21*span)):ground-6,axis-12:axis+13].sum(axis=1)
    peaks = np.flatnonzero(support >= 19)
    if not 1 <= len(peaks) <= 8 or np.ptp(peaks)>6:
        return
    origin = max(0,ground-round(.21*span))+round(float(np.median(peaks)))
    rise = ground-origin
    if not .08*span <= rise <= .20*span:
        return
    samples = []
    for side in (-1,1):
        values = []
        for depth in (.20,.42,.68,.88):
            row = mask[origin+round(rise*depth),axis-span//2:axis+span//2+1]
            offsets = (np.flatnonzero(row)-span//2)*side
            clusters = np.sort(offsets[offsets>span*.026])
            if len(clusters)<3:
                return
            groups = np.split(clusters,np.flatnonzero(np.diff(clusters)>2)+1)
            if len(groups)<2 or len(groups[0])>12:
                return
            values.append(round(float(np.median(groups[0])),2))
        samples.append(values)
    if max(abs(x-y) for x,y in zip(*samples))>.035*span:
        return
    rates = [((v[1]-v[0])/.22,(v[3]-v[2])/.20) for v in samples]
    if any(min(first,last)<0 or first-last<.035*span for first,last in rates):
        return
    return axis,origin,ground,samples


def sound_ray(q,pages,files):
    stem=stem_of(q)
    required=('声线','S处有一个声源','不考虑地面的反射','气温越高的地方','声波传播速度越大','下列说法正确')
    if q.get('hold') or not has(stem,*required):
        return
    for part in q['parts']:
        n=part['page']
        if n not in files:
            continue
        try:
            image=cv2.imdecode(np.fromfile(files[n],dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
        except OSError:
            continue
        if image is None:
            continue
        region=cropped(image,part)
        evidence=ray_curvature((region<110).astype(np.uint8))
        if evidence is None:
            continue
        axis,origin,ground,values=evidence
        result=select(q,meanings(
            (r'从M点到N点声波波长变长',False),
            (r'S点气温低于地面',False),
            (r'忽略传播过程中空气对声波的吸收,则从M点到N点声音不减弱',False),
            (r'若将同一声源移至N点,发出的声波传播到S点一定沿图中声线NMS',True)),
            '声线曲率与传播路径可逆',
            '左右近轴下行声线均逐渐转向竖直，声线向低声速一侧弯曲。高度降低时声速降低，频率不变，波长减小。无吸收也可能因波扩散而减弱。同一静止介质中，NMS 是原 SMN 路径的反向。')
        if result:
            plot(q,n,'下行声线曲率',{'左侧距轴像素':values[0],'右侧距轴像素':values[1],
                 '距声源深度比例':[.20,.42,.68,.88],'原图高度差像素':[ground-origin]},
                 '由两侧近轴声线的水平位移增量变小判定它们向竖直方向弯折。')
            return result


def incline_geometry(mask):
    height,width=mask.shape
    if min(height,width)<120:
        return
    lines=cv2.HoughLinesP(mask,1,np.pi/180,25,minLineLength=round(.014*width),maxLineGap=4)
    if lines is None:
        return
    horizontal=[]
    incline=[]
    segments=[]
    for x0,y0,x1,y1 in lines.reshape(-1,4):
        if x0>x1:
            x0,y0,x1,y1=x1,y1,x0,y0
        span=int(x1-x0)
        if span<1:
            continue
        slope=(int(y1)-int(y0))/span
        if span>.16*width and abs(slope)<.01:
            horizontal.append((int(x0),int(y0)))
        if -.85<slope<-.22:
            segments.append((int(x0),int(y0),span,slope))
            if span>.14*width:
                incline.append(segments[-1])
    if len(horizontal)!=1 or len(incline)!=1:
        return
    base,plane_y,run,angle=incline[0]
    gx,gy=horizontal[0]
    if abs(gx-base)>.017*run or abs(gy-plane_y)>.017*run:
        return
    arrows=[]
    for x,y,length,slope in segments:
        dy=plane_y+(x-base)*angle-y
        if not (.10*run<x-base<.33*run and .11*run<length<.26*run and
                .031*run<dy<.105*run and abs(slope-angle)<.045):
            continue
        # The arrowhead widens behind the free lower tip and narrows along
        # the shaft. Check both the ink before the tip and the tip profile.
        radius=round(.026*run)
        probe=[]
        for delta in range(-3,round(.12*run)):
            yy=round(y+delta*slope)
            probe.append(int(mask[yy-radius:yy+radius+1,x+delta].sum()))
        if max(probe[3:14])>=5 and np.median(probe[15:])<=3 and min(probe[:3])==0:
            arrows.append((x,y,length,slope))
    if not arrows or max(a[0] for a in arrows)-min(a[0]for a in arrows)>6:
        return
    return run,angle,min(arrows)


def incline_forces(q,pages,files):
    stem=stem_of(q)
    if q.get('hold') or not has(stem,'长方体物块','叠放在斜面上','B受到一个沿斜面方向的拉力F',
            '两物块保持静止','B受力的个数'):
        return
    for part in q['parts']:
        n=part['page']
        if n not in files:
            continue
        try:
            image=cv2.imdecode(np.fromfile(files[n],dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
        except OSError:
            continue
        if image is None:
            continue
        evidence=incline_geometry((cropped(image,part)<110).astype(np.uint8))
        if evidence is None:
            continue
        run,slope,arrow=evidence
        def decide(value):
            match=re.fullmatch(r'(\d{1,2})的?',value.rstrip('。'))
            return int(match[1])==6 if match else None
        result=select(q,decide,'斜面受力与静力平衡',
             '原图 F 的箭头沿斜面指向下方。上块保持静止，其沿斜面向下的重力分量由下块施加的静摩擦抵消。下块受上块的压力与向下摩擦、斜面的支持力与向上摩擦、自身重力及向下拉力，共六个力。')
        if result:
            plot(q,n,'斜面与向下拉力',{'斜面水平投影像素':[run],
                 '斜面斜率':[round(slope,3)],'箭杆斜率':[round(arrow[-1],3)]},
                 '箭头为斜面平行线段较低处的加宽端，并沿斜面向下。')
            return result


def scan(q,pages,files):
    return sound_ray(q,pages,files) or incline_forces(q,pages,files)
