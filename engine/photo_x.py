"""Correct camera geometry and lighting in the same coordinates used for ink."""
from dataclasses import dataclass
import cv2
import numpy as np
from PIL import Image

from deskew_v import correct as roll


@dataclass(frozen=True)
class Result:
    page: Image.Image
    perspective: bool
    illumination: bool
    glare: bool
    deskew: float
    matrix: tuple = ()

    def metadata(self):
        return {key:getattr(self,key) for key in ('perspective','illumination','glare','deskew','matrix')}


def _ordered(points):
    """Order convex corners clockwise from top left."""
    centroid=points.mean(axis=0)
    angles=np.arctan2(points[:,1]-centroid[1],points[:,0]-centroid[0])
    points=points[np.argsort(angles)]
    return np.roll(points,-int(np.argmin(points.sum(axis=1))),axis=0)


def _valid_boundary(gray, points):
    h,w=gray.shape
    area=cv2.contourArea(points)
    if not .49 <= area/(w*h) <= .963:
        return False
    if points[:,0].min()>.25*w or points[:,0].max()<.75*w:
        return False
    if points[:,1].min()>.25*h or points[:,1].max()<.75*h:
        return False
    # A paper edge separates a bright interior from a darker background.
    # Require a long stretch of evidence on every side to avoid printed frames.
    for a,b in zip(points,np.roll(points,-1,axis=0)):
        edge=b-a
        length=np.linalg.norm(edge)
        if length<.38*min(h,w):
            return False
        inward=np.array([-edge[1],edge[0]])/length
        steps=np.linspace(.12,.88,25,dtype=np.float32)[:,None]
        samples=a+steps*edge
        # Compare beyond the thickness of a printed border. A border has
        # similar paper tone on both sides a few millimeters from the line.
        delta=max(8,.027*min(h,w))
        inside=np.rint(samples+delta*inward).astype(int)
        outside=np.rint(samples-delta*inward).astype(int)
        ok=(outside[:,0]>=0)&(outside[:,0]<w)&(outside[:,1]>=0)&(outside[:,1]<h)
        if np.count_nonzero(ok)<15:
            return False
        inside=inside[ok].clip([0,0],[w-1,h-1])
        outside=outside[ok]
        contrast=gray[inside[:,1],inside[:,0]].astype(np.int16)-gray[outside[:,1],outside[:,0]]
        if np.quantile(contrast,.36)<17 or np.median(gray[inside[:,1],inside[:,0]])<115:
            return False
    return True


def quadrilateral(gray):
    """Find four evidenced paper edges. Return None for a tight or uncertain crop."""
    h,w=gray.shape
    if min(h,w)<120:
        return None
    scale=min(1,840/max(h,w))
    small=cv2.resize(gray,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
    smooth=cv2.GaussianBlur(small,(5,5),0)
    _,binary=cv2.threshold(smooth,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    # Connect the bright page across small dark type and shadow breaks.
    sizes=(5,11)
    masks=[cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((s,s),np.uint8)) for s in sizes]
    edges=cv2.Canny(smooth,35,95)
    masks.append(cv2.morphologyEx(edges,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8)))
    candidates=[]
    for mask in masks:
        contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours,key=cv2.contourArea,reverse=True)[:5]:
            perimeter=cv2.arcLength(contour,True)
            for epsilon in (.016,.024,.032):
                poly=cv2.approxPolyDP(contour,epsilon*perimeter,True)
                if len(poly)!=4 or not cv2.isContourConvex(poly):
                    continue
                quad=_ordered(poly.reshape(4,2).astype(np.float32))
                if _valid_boundary(smooth,quad):
                    candidates.append(quad)
                    break
    if not candidates:
        return None
    points=max(candidates,key=cv2.contourArea).copy()
    points[:,0]*=w/small.shape[1]
    points[:,1]*=h/small.shape[0]
    return points


def rectify(rgb, points, return_matrix=False):
    top,right,bottom,left=np.linalg.norm(np.roll(points,-1,axis=0)-points,axis=1)
    width,height=max(top,bottom),max(left,right)
    scale=min(1,2800/max(width,height))
    width,height=max(80,round(width*scale)),max(80,round(height*scale))
    dest=np.float32([[0,0],[width-1,0],[width-1,height-1],[0,height-1]])
    matrix=cv2.getPerspectiveTransform(points,dest)
    flat=cv2.warpPerspective(rgb,matrix,(width,height),flags=cv2.INTER_CUBIC,
                             borderMode=cv2.BORDER_REPLICATE)
    return (flat,matrix) if return_matrix else flat


def lighting(rgb):
    """Reduce smooth shadows and flag large clipped reflection hotspots."""
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    h,w=gray.shape
    if min(h,w)<80:
        return rgb,False,False
    scale=min(1,520/max(h,w))
    small=cv2.resize(gray,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
    span=max(5,round(min(small.shape)*.07)) | 1
    paper=cv2.morphologyEx(small,cv2.MORPH_CLOSE,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(span,span)))
    smooth=cv2.GaussianBlur(paper,(0,0),max(2,span*.33))
    # Uniform white paper may be at 255. A hotspot is appreciably brighter
    # than its surrounding paper and contains a contiguous clipped patch.
    diameter=max(13,round(min(small.shape)*.42)) | 1
    ambient=cv2.morphologyEx(smooth,cv2.MORPH_OPEN,
                              cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(diameter,diameter)))
    halo=cv2.subtract(smooth,ambient)
    clip=((small>=252)&(smooth>=249)&(halo>=18)).astype(np.uint8)
    count,_,stats,_=cv2.connectedComponentsWithStats(clip)
    glare=bool(count>1 and np.max(stats[1:,cv2.CC_STAT_AREA])>=.002*clip.size)
    low,high=np.quantile(smooth,[.07,.93])
    if not glare and (high-low<27 or high<128 or low>219):
        return rgb,False,glare
    smooth=cv2.resize(smooth,(w,h),interpolation=cv2.INTER_LINEAR)
    surface=smooth.astype(np.float32)
    gain=np.clip(247/np.maximum(surface,1),.97,2.05)
    if glare:
        # Preserve the white page while increasing surviving stroke contrast
        # around clipped highlights. Clipped pixels remain unrecoverable.
        halo=cv2.resize(halo,(w,h),interpolation=cv2.INTER_LINEAR).astype(np.float32)
        shoulder=np.clip((halo-9)*.045,0,1)
        contrast=np.clip(247/np.maximum(surface-halo,1),1,1.78)
    result=np.empty_like(rgb)
    for i in range(3):
        channel=rgb[:,:,i]
        normalized=channel*gain
        if glare:
            normalized+=shoulder*(247+(channel-surface)*contrast-normalized)
        np.clip(normalized,0,255,out=normalized)
        result[:,:,i]=np.rint(normalized).astype(np.uint8)
    return result,True,glare


def correct(page):
    rgb=np.asarray(page)
    points=quadrilateral(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY))
    matrix=np.eye(3)
    if points is not None:
        rgb,matrix=rectify(rgb,points,True)
    rgb,illumination,glare=lighting(rgb)
    if points is not None or illumination:
        page=Image.fromarray(rgb)
    w,h=page.size
    page,angle=roll(page)
    if angle:
        # PIL expands around the centre of the rotated sheet. Track pixel
        # centres so the browser can sample the ink on the original photo.
        rotation=cv2.getRotationMatrix2D(((w-1)/2,(h-1)/2),angle,1.)
        rotation[:,2]+=[(page.width-w)/2,(page.height-h)/2]
        matrix=np.vstack((rotation,[0,0,1])) @ matrix
    return Result(page,points is not None,illumination,glare,angle,tuple(map(float,matrix.ravel())))
