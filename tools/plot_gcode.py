import re, sys, collections
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fn=sys.argv[1]; out=sys.argv[2]
x=y=z=0; typ=None; segs=[]
for l in open(fn,encoding='utf-8',errors='replace'):
    if l.startswith(';TYPE:'): typ=l[6:].strip(); continue
    if l.startswith('; CONFIG_BLOCK_START'): break
    m=re.match(r'G[0-3]\b([^;]*)',l)
    if not m: continue
    w=dict((a[0],float(a[1:])) for a in m.group(1).split() if a[0] in 'XYZEF')
    nx,ny,nz=w.get('X',x),w.get('Y',y),w.get('Z',z)
    if w.get('E',0)>0 and (nx!=x or ny!=y) and typ: segs.append((typ,z,x,y,nx,ny))
    x,y,z=nx,ny,nz
cnt=collections.Counter((s[0],round(s[1],2)) for s in segs)
for k in sorted(cnt,key=lambda k:(k[1],k[0])):
    if 'Support' in k[0]: print(k,cnt[k])
parts=[s for s in segs if s[0] not in ('Skirt','Brim','Custom')]
xs=[s[2] for s in parts]; ys=[s[3] for s in parts]
print('part XY extents', min(xs),max(xs),min(ys),max(ys))
allf=[s for s in segs]; print('all extrusion XY', min(s[2] for s in allf),max(s[2] for s in allf),min(s[3] for s in allf),max(s[3] for s in allf))
col={'Outer wall':'tab:blue','Inner wall':'tab:cyan','Overhang wall':'tab:red','Support':'tab:orange','Support interface':'tab:green','Brim':'0.7','Skirt':'0.8'}
fig,ax=plt.subplots(1,2,figsize=(16,7))
for s in segs:
    ax[0].plot([s[2],s[4]],[s[3],s[5]],color=col.get(s[0],'k'),lw=0.4)
    if s[1]>0 and min(s[3],s[5])>=0:
        ax[1].plot([s[2],s[4]],[s[1],s[1]],color=col.get(s[0],'k'),lw=1.2)
ax[0].set_aspect('equal'); ax[0].set_xlim(min(xs)-6,max(xs)+6); ax[0].set_ylim(min(ys)-6,max(ys)+6); ax[0].set_title('plan, all layers')
ax[1].set_title('side view (X vs Z)'); ax[1].set_xlim(min(xs)-2,max(xs)+2)
plt.savefig(out,dpi=110,bbox_inches='tight')
