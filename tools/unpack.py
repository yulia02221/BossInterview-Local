"""Offline reader specific to the submitted Inno Setup 6.3 package."""
import csv, hashlib, lzma, re, struct, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads'/'BossInterview-Setup-latest (2).exe'
d = source.read_bytes()
if hashlib.sha256(d).hexdigest() != '51302eb10555b62b4fff5b9267ce2c13c939183621a73cb415b995861d99a0eb':
    raise ValueError('Different installer, aborting')
p = d.rindex(b'Inno Setup Setup Data')+64
headers=[]
for _ in range(2):
    n=struct.unpack_from('<I',d,p+4)[0]
    blocks=b''.join(d[k+4:min(p+9+n,k+4100)] for k in range(p+9,p+9+n,4100))
    dec=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[{'id':lzma.FILTER_LZMA1,'dict_size':2097152}])
    headers.append(dec.decompress(blocks[5:]))
    p+=9+n
a,b=headers
p=d.index(b'zlb\x1a')
dec=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[{'id':lzma.FILTER_LZMA2,'dict_size':8388608}])
data=dec.decompress(d[p+5:],max_length=204435282)
def unfilter(block):
    # Inno's executable transform uses 64 KiB blocks and a 24-bit displacement.
    out=bytearray(block)
    for start in range(0,len(block),65536):
        for match in re.finditer(rb'[\xe8\xe9]....', block[start:start+65536],re.S):
            pos=start+match.start()+1
            if out[pos+3] in (0,255):
                rel=(int.from_bytes(out[pos:pos+3],'little')-pos-4)&0xffffff
                out[pos:pos+3]=rel.to_bytes(3,'little')
                if rel&0x800000:out[pos+3]^=255
    return out
rows=[]
i=41160
for j in range(669):
    n=int.from_bytes(a[i-4:i],'little')
    name=a[i:i+n].decode('utf-16le').replace('\\','/').replace('{app}/','client/').replace('{tmp}/','prerequisites/')
    index=struct.unpack_from('<I',a,i+n+52)[0]
    if j!=index:raise ValueError((j,index))
    i+=n+83
    offset,length,_,sha=struct.unpack_from('<QQQ20s',b,j*75+12)
    block=data[offset:offset+length]
    if b[j*75+72]&16:block=unfilter(block)
    if len(block)!=length or hashlib.sha1(block).digest()!=sha:raise ValueError(name)
    target=root/name
    if not target.resolve().is_relative_to(root):raise ValueError(name)
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_bytes(block)
    rows.append((j,name,length,sha.hex(),hashlib.sha256(block).hexdigest()))
(root/'report').mkdir(exist_ok=True)
with (root/'report/files.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(('index','path','bytes','inno_sha1','sha256'))
    writer.writerows(rows)
print('verified',len(rows),sum(r[2] for r in rows))
