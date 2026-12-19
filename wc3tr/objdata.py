import struct
EXT_LEVELS={'w3a','w3d','w3q'}
def parse(data,ext):
    p=0
    def i32():
        nonlocal p; v=struct.unpack_from('<i',data,p)[0]; p+=4; return v
    def raw(n):
        nonlocal p; v=data[p:p+n]; p+=n; return v
    def cstr():
        nonlocal p; e=data.index(b'\0',p); v=data[p:e]; p=e+1; return v
    ver=i32(); tables=[]
    for t in range(2):
        objs=[]
        n=i32()
        for _ in range(n):
            o=raw(4); nw=raw(4); mods=[]
            for _ in range(i32()):
                mid=raw(4); lvl=dp=None
                ty=i32()
                if ext in EXT_LEVELS: lvl=i32(); dp=i32()
                if ty==0: val=i32()
                elif ty in (1,2): val=struct.unpack_from('<f',data,p)[0]; val=raw(4)
                elif ty==3: val=cstr()
                else: raise ValueError('type %d at %d'%(ty,p))
                end=raw(4)
                mods.append([mid,lvl,dp,ty,val,end])
            objs.append([o,nw,mods])
        tables.append(objs)
    # some maps (and some editors) append a trailing int32 / padding after the two tables
    trailer=data[p:]
    return ver,tables,trailer
def build(ver,tables,ext,trailer=b''):
    out=[struct.pack('<i',ver)]
    for objs in tables:
        out.append(struct.pack('<i',len(objs)))
        for o,nw,mods in objs:
            out+= [o,nw,struct.pack('<i',len(mods))]
            for mid,lvl,dp,ty,val,end in mods:
                out.append(mid)
                out.append(struct.pack('<i',ty))
                if ext in EXT_LEVELS: out.append(struct.pack('<ii',lvl,dp))
                if ty==0: out.append(struct.pack('<i',val))
                elif ty in (1,2): out.append(val)
                else: out.append(val+b'\0')
                out.append(end)
    return b''.join(out)+trailer
