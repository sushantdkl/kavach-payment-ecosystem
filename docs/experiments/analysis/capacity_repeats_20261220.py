import csv,glob,gzip,io,subprocess,sys,tarfile,math,re
from statistics import median
tar=subprocess.run(["docker","exec","kavach-pay-control-plane","sh","-c","cd $(dirname $(find /var/local-path-provisioner -type d -name raw | head -1))/raw && tar cf - capacity-*"],capture_output=True).stdout
t=tarfile.open(fileobj=io.BytesIO(tar)); data={}
for m in t.getmembers():
    k=re.match(r"capacity-(backend-\w+)-(\d+)--",m.name)
    if not k: continue
    s,n=k[1],int(k[2])
    if (s=="backend-auth" and n<36) or (s=="backend-payments" and n<42) : continue
    rows=[r for r in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=t.extractfile(m)))) if float(r["planned_s"])>=20]
    lat=sorted((float(r["finished_s"])-float(r["planned_s"]))*1000 for r in rows)
    err=sum(not 0<int(r["status"])<500 for r in rows)/len(rows)
    data[s,n]=(len(rows)/60,lat[math.ceil(.95*len(lat))-1],err)
for s in ("backend-auth","backend-payments"):
    reps=[];cur=[];last=99
    for (x,n),(o,p,e) in sorted(data.items()):
        if x!=s or (s=="backend-payments" and n==80): continue   # 80: client was late
        if o<=last and cur: reps.append(cur);cur=[]
        cur.append((round(o,2),round(p),p<=300 and e<=.01,n)); last=o
    reps.append(cur)
    best=[]
    for r in reps:
        b=0
        for o,p,k,n in r:
            if not k: break
            b=o
        best.append(b); print(s,"best",b,r)
    print(s,"repeats",len(best),sorted(best),"median",median(best),"x0.8",round(.8*median(best),3))
