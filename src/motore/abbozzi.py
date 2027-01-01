"""Uso: abbozzi.py USCITA.jar MOTORE.jar...

Ricava dai file dex del motore classi vuote (solo firme): bastano a compilare le correzioni contro di esse."""
import struct,sys,zipfile,io
def uleb(b,p):
    r=s=0
    while True:
        x=b[p];p+=1;r|=(x&127)<<s;s+=7
        if x<128:return r,p
class Dex:
    def __init__(s,b):
        s.b=b;u=lambda o:struct.unpack_from('<I',b,o)[0]
        ns,os_,nt,ot,np,op,nf,of,nm,om,nc,oc=[u(0x38+4*i) for i in range(12)]
        s.S=[]
        for i in range(ns):
            o=u(os_+4*i);_,o=uleb(b,o);e=b.index(0,o);s.S.append(b[o:e].decode('utf-8','replace'))
        s.T=[s.S[u(ot+4*i)] for i in range(nt)]
        def tl(o):return [] if not o else [s.T[x] for x in struct.unpack_from('<%dH'%u(o),b,o+4)]
        s.tl=tl
        s.P=['('+''.join(tl(u(op+12*i+8)))+')'+s.T[u(op+12*i+4)] for i in range(np)]
        s.F=[struct.unpack_from('<HHI',b,of+8*i) for i in range(nf)];s.M=[struct.unpack_from('<HHI',b,om+8*i) for i in range(nm)]
        s.C=[struct.unpack_from('<8I',b,oc+32*i) for i in range(nc)]
    def classi(s):
        for c,f,sup,ifc,_,ann,cd,_ in s.C:
            fs,ms=[],[]
            if cd:
                p=cd;n=[]
                for _ in range(4):x,p=uleb(s.b,p);n.append(x)
                for k in n[:2]:
                    i=0
                    for _ in range(k):
                        d,p=uleb(s.b,p);a,p=uleb(s.b,p);i+=d;fs.append((a,s.S[s.F[i][2]],s.T[s.F[i][1]]))
                for k in n[2:]:
                    i=0
                    for _ in range(k):
                        d,p=uleb(s.b,p);a,p=uleb(s.b,p);_,p=uleb(s.b,p);i+=d;ms.append((a,s.S[s.M[i][2]],s.P[s.M[i][1]]))
            yield s.T[c][1:-1],f,(s.T[sup][1:-1] if sup!=0xffffffff else None),[x[1:-1] for x in s.tl(ifc)],fs,ms
def classe(nome,f,sup,ifc,fs,ms,tutte):
    cp=[];ix={}
    def u(x):
        k=('u',x)
        if k not in ix:e=x.encode();cp.append(b'\1'+struct.pack('>H',len(e))+e);ix[k]=len(cp)
        return ix[k]
    def c(x):
        k=('c',x)
        if k not in ix:n=u(x);cp.append(b'\7'+struct.pack('>H',n));ix[k]=len(cp)
        return ix[k]
    o=struct.pack('>HHH',(f&0x7611)|0x20,c(nome),c(sup) if sup else 0)+struct.pack('>H',len(ifc))+b''.join(struct.pack('>H',c(i)) for i in ifc)
    fs=[x for x in fs if not x[0]&0x1002];o+=struct.pack('>H',len(fs))+b''.join(struct.pack('>HHHH',a&0x40df,u(n),u(t),0) for a,n,t in fs)
    ms=[x for x in ms if x[1]!='<clinit>' and not x[0]&0x1002];o+=struct.pack('>H',len(ms))
    for a,n,t in ms:
        a&=0xffff
        if a&0x400 or a&0x100:o+=struct.pack('>HHHH',a&0x5ff,u(n),u(t),0)
        else:o+=struct.pack('>HHHH',a&0xff,u(n),u(t),1)+struct.pack('>HIHHIHHH',u('Code'),14,2,64,2,0x01bf,0,0)
    # classi interne
    inn=[x for x in tutte if x.startswith(nome+'$') or nome==x or nome.startswith(x+'$')];inn=[x for x in inn if '$' in x and not x.rsplit('$',1)[1][:1].isdigit()]
    at=b''
    if inn:
        r=b''.join(struct.pack('>HHHH',c(x),c(x.rsplit('$',1)[0]),u(x.rsplit('$',1)[1]),(tutte[x]&0x7617)|(8)) for x in inn);at=struct.pack('>HIH',u('InnerClasses'),len(r)+2,len(inn))+r
    o+=struct.pack('>H',1 if inn else 0)+at
    return struct.pack('>IHHH',0xCAFEBABE,0,49,len(cp)+1)+b''.join(cp)+o
out=zipfile.ZipFile(sys.argv[1],'w',zipfile.ZIP_DEFLATED);viste=set()
tt=[];
for j in sys.argv[2:]:
    z=zipfile.ZipFile(j)
    for n in z.namelist():
        if n.endswith('.dex'):tt+=list(Dex(z.read(n)).classi())
tt=[x for x in tt if not x[0].startswith(('java/','javax/','sun/misc/'))
    and not x[0].startswith('android/compat/annotation/UnsupportedAppUsage')]   # serve con i valori predefiniti: c'e' il sorgente
fl={x[0]:x[1] for x in tt}
from collections import defaultdict
rad=defaultdict(dict)
for k,v in fl.items():rad[k.split('$')[0]][k]=v
for x in tt:
    if x[0] in viste:continue
    viste.add(x[0]);out.writestr(x[0]+'.class',classe(*x,rad[x[0].split('$')[0]]))
out.close();print(len(viste),'classi')
