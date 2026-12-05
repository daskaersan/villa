import numpy as np, urllib.request, io, tifffile, concurrent.futures as cf
from scipy.ndimage import zoom, gaussian_filter, distance_transform_edt
B="https://vesuvius-challenge-open-data.s3.amazonaws.com"
def get(u):
    for t in range(5):
        try: return urllib.request.urlopen(u,timeout=60).read()
        except Exception as e:
            if '404' in str(e): return None
    raise RuntimeError(u)
class Vol:
    def __init__(s,path): s.path=path; s.c={}
    def chunk(s,k):
        if k not in s.c:
            d=get(f"{B}/{s.path}/0/{k[0]}/{k[1]}/{k[2]}")
            s.c[k]=np.frombuffer(d,np.uint8).reshape(128,128,128).copy() if d and len(d)==128**3 else None
        return s.c[k]
    def prefetch(s,keys):
        keys=[k for k in set(keys) if k not in s.c]
        with cf.ThreadPoolExecutor(32) as ex: list(ex.map(s.chunk,keys))
    def lookup(s,I):
        K=I//128; L=I%128; res=np.full(len(I),np.nan,np.float32)
        key=(K[:,0]*100000+K[:,1])*1000+K[:,2]; o=np.argsort(key,kind='stable'); ks=key[o]
        b=np.flatnonzero(np.diff(ks))+1
        for a,e in zip(np.r_[0,b],np.r_[b,len(ks)]):
            ii=o[a:e]; c=s.chunk(tuple(K[ii[0]]))
            if c is not None: l=L[ii]; res[ii]=c[l[:,0],l[:,1],l[:,2]]
        return res
    def tri(s,Q):
        q0=np.floor(Q).astype(np.int64); f=Q-q0; val=0
        for dz in (0,1):
            for dy in (0,1):
                for dx in (0,1):
                    w=(f[:,0] if dz else 1-f[:,0])*(f[:,1] if dy else 1-f[:,1])*(f[:,2] if dx else 1-f[:,2])
                    val=val+w*s.lookup(q0+np.array([dz,dy,dx]))
        return val
def surface(X,Y,Z,factor,sl=None):
    """grid -> upsampled points (z,y,x) and unit normals oriented away from scroll axis"""
    valid=(X>0)&(Z>0)
    if sl is not None: X,Y,Z,valid=X[sl],Y[sl],Z[sl],valid[sl]
    P=np.stack([Z,Y,X],-1).astype(np.float64)
    idx=distance_transform_edt(~valid,return_distances=False,return_indices=True); P=P[idx[0],idx[1]]
    Pu=np.stack([zoom(P[...,i],factor,order=1) for i in range(3)],-1)
    Vu=zoom(valid.astype(np.uint8),factor,order=0)>0
    du=np.gradient(Pu,axis=0); dv=np.gradient(Pu,axis=1)
    N=np.cross(du,dv); N/=np.linalg.norm(N,axis=-1,keepdims=True)+1e-9
    return Pu,Vu,N
def orient_out(P,N,axis_yx):
    r=P[...,1:]-np.array(axis_yx); s=np.sign((r*N[...,1:]).sum(-1,keepdims=True)); s[s==0]=1
    return N*s
def recentre(vol,P,N,M,ts=np.arange(-5,5.01,0.5),smooth=10):
    m=M.ravel(); Q=P.reshape(-1,3)[m]; Nn=N.reshape(-1,3)[m]
    img=np.full((len(ts),)+M.shape,np.nan,np.float32)
    for i,t in enumerate(ts):
        a=img[i].ravel(); a[m]=vol.tri(Q+t*Nn); img[i]=a.reshape(M.shape)
    imgs=np.stack([gaussian_filter(np.nan_to_num(x,nan=np.nanmean(x)),6) for x in img])
    cen=gaussian_filter(ts[np.argmax(imgs,0)].astype(float),smooth)
    return cen
