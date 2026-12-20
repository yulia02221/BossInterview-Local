"""Extract the PyInstaller archive. Never import the target application here."""
from pathlib import Path
import csv,dis,hashlib,io,marshal,struct,types,zlib,importlib.util
root=Path(__file__).resolve().parents[1]
out=root/'recovered'
report=root/'report'
data=(root/'client/BossInterview.exe').read_bytes()
if hashlib.sha256(data).hexdigest()!=next(csv.DictReader((report/'files.csv').open(encoding='utf-8-sig')))['sha256']:
    raise ValueError("Unexpected executable")
end=data.rindex(b'MEI\x0c\x0b\x0a\x0b\x0e')
size,off,n,py=struct.unpack_from('!IIII',data,end+8)
base=end+88-size
p=base+off
scripts={}
while p<base+off+n:
    l,start,count,raw,z,k=struct.unpack_from('!IIIIBc',data,p)
    key=data[p+18:p+l].rstrip(b'\0').decode()
    value=data[base+start:base+start+count]
    if z:value=zlib.decompress(value)
    assert len(value)==raw
    if k==b'z':pyz=value
    elif k in (b's',b'm'):scripts[key]=value
    p+=l
magic=pyz[4:8]
assert magic==importlib.util.MAGIC_NUMBER
toc=marshal.loads(pyz[int.from_bytes(pyz[8:12],'big'):])
modules=[]
functions=[]
def walk(co):
    yield co
    for c in co.co_consts:
        if isinstance(c,types.CodeType):yield from walk(c)
def emit(name,code,pkg,folder):
    path=out/folder/(name.replace('.','/')+('/__init__' if pkg else '')+'.pyc')
    if not path.resolve().is_relative_to(out):raise ValueError(name)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(magic+bytes(12)+code)
    obj=marshal.loads(code)
    assert isinstance(obj,types.CodeType)
    parts=list(walk(obj))
    modules.append((name,folder,obj.co_filename,len(parts),len(code),hashlib.sha256(code).hexdigest()))
    if name=='entry' or name.split('.')[0]=='bossinterview':
        txt=report/'dis'/(name+'.txt')
        txt.parent.mkdir(exist_ok=True)
        with txt.open('w',encoding='utf8') as f:
            for co in parts:
                args=co.co_varnames[:co.co_argcount+co.co_kwonlyargcount]
                functions.append((name,co.co_qualname,co.co_firstlineno,', '.join(args),len(co.co_code)))
                print(f'\n### {co.co_qualname}({", ".join(args)})  {co.co_filename}:{co.co_firstlineno}',file=f)
                dis.dis(co,depth=0,file=f,show_offsets=True)
for name,code in scripts.items():emit(name,code,False,'startup')
for name,(pkg,pos,count) in toc:
    if pkg==3:
        (out/'modules'/name.replace('.','/')).mkdir(parents=True,exist_ok=True)
        continue
    emit(name,zlib.decompress(pyz[pos:pos+count]),pkg==1,'modules')
for name,header,rows in [('modules','name,archive,source,objects,bytes,marshal_sha256',modules),('functions','module,object,line,parameters,bytecode_size',functions)]:
    with (report/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header.split(','))
        w.writerows(rows)
print(len(scripts),len(toc),len(modules),len(functions))
