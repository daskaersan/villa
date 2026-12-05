# letter-shape test: AUC of each ink patch's own label mask vs its own score image, against a null of the same mask on every other patch (incl. shams) and on flipped/rolled versions
import sys,os,json,numpy as np,tifffile,io
sys.path.insert(0,'code'); from vlib import *
from scipy.spatial import cKDTree
from scipy.ndimage import zoom
from sklearn.metrics import roc_auc_score
M,SC,SETF,KEYP=sys.argv[1:5]
k=json.load(open(KEYP)); masks=np.load(KEYP.replace('.json','_labs.npz'))
SEG=k['seg']; X,Y,Z=[tifffile.imread(f"{SEG}/{c}.tif").astype(np.float64) if os.path.isdir(SEG) else tifffile.imread(io.BytesIO(get(f"{B}/{SEG}/{c}.tif"))).astype(np.float64) for c in "xyz"]
r0,c0,W=k['window']; F=k['F']
P,Vu,N=surface(X,Y,Z,F,(slice(r0,r0+W+1),slice(c0,c0+W+1)))
d=os.environ.get('MAPDIR',f'/mnt/project-files/scale-up/{M}/injection/{SC}_{SETF}')
S=np.load(d+'/'+os.environ.get('SCOREF','score_E_uint8_ds2.npy')).astype(float)/255; XYZ=np.load(d+'/xyz_level0_ds2.npy'); V=np.load(d+'/valid_ds2.npy')>0
pts=XYZ.reshape(3,-1).T[V.ravel()]; sc=S.ravel()[V.ravel()]; tree=cKDTree(pts)
imgs=[];labs=[];kinds=[]
for i,p in enumerate(k['patches']):
    rr,cc=p['render_rc'][0]-r0*F,p['render_rc'][1]-c0*F; ph,pw=p['box_px']
    bx=P[rr:rr+ph,cc:cc+pw][...,::-1].reshape(-1,3); dd,ii=tree.query(bx,distance_upper_bound=6)
    im=np.full(ph*pw,np.nan); ok=np.isfinite(dd); im[ok]=sc[ii[ok]]; imgs.append(im.reshape(ph,pw))
    m=masks[f'p{i}']; m=zoom(m.astype(float),(ph/m.shape[0],pw/m.shape[1]),order=1)>0.5 if m.shape!=(ph,pw) else m>0.5
    labs.append(m); kinds.append(p['kind'])
def auc(m,im):
    ok=np.isfinite(im); y=m[ok]
    return roc_auc_score(y,im[ok]) if y.any() and (~y).any() else np.nan
real=[];null=[];pn=[]
for i,(m,kd) in enumerate(zip(labs,kinds)):
    if kd!='ink' or m.mean()<0.02: continue
    real.append(auc(m,imgs[i])); pn.append([])
    for j,im in enumerate(imgs):
        if j!=i: a=auc(m,im); null.append(a); pn[-1].append(a)
    for v in (m[::-1],m[:,::-1],np.roll(m,m.shape[0]//2,0),np.roll(m,m.shape[1]//2,1)): a=auc(v,imgs[i]); null.append(a); pn[-1].append(a)
    rg=np.random.default_rng(i)
    for _ in range(int(os.environ.get('ROLLS','0'))):
        dy=rg.integers(m.shape[0]//6,m.shape[0]-m.shape[0]//6); dx=rg.integers(m.shape[1]//6,m.shape[1]-m.shape[1]//6); v=np.roll(np.roll(m,dy,0),dx,1)
        if rg.random()<0.5: v=v[::-1]
        pn[-1].append(auc(v,imgs[i]))
real=np.array(real); null=np.array(null)[np.isfinite(null)]
print('real',np.round(real,3),'mean',real.mean().round(3))
print('null n',len(null),'mean',null.mean().round(3),'p95',np.percentile(null,95).round(3),'max',null.max().round(3))
print('real above null p95:',int((real>np.percentile(null,95)).sum()),'/',len(real))
from scipy.stats import mannwhitneyu; print('MWU p',mannwhitneyu(real,null,alternative='greater').pvalue)
# patch-level permutation: each ink patch's real AUC is exchangeable with its own null AUCs (other images + flips/rolls).
rng=np.random.default_rng(0); pn=[np.array([x for x in q if np.isfinite(x)]) for q in pn]
obs=real.mean(); NP=100000
# null draw: for each patch, pick uniformly among {real} U own-null (exchangeability), mean over patches
pools=[np.concatenate([[r],q]) for r,q in zip(real,pn)]
sims=np.array([np.mean([p[rng.integers(len(p))] for p in pools]) for _ in range(NP)])
pperm=(1+(sims>=obs).sum())/(NP+1)
# per-patch rank p-values, combined count
rk=[(1+(q>=r).sum())/(len(q)+1) for r,q in zip(real,pn)]
print('PERM mean-AUC p',round(pperm,5),'per-patch rank p',np.round(rk,3))
out=os.environ.get('OUTJSON')
if out: json.dump(dict(real=real.tolist(),per_patch_null=[q.tolist() for q in pn],perm_p=pperm,rank_p=rk,null_p95=float(np.percentile(null,95)),mwu_p=float(mannwhitneyu(real,null,alternative='greater').pvalue)),open(out,'w'))
