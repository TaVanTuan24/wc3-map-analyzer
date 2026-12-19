import re
def parse(data):
    t=data.decode('utf-8-sig')
    t=t.replace('\r\n','\n')
    out=[]; 
    for m in re.finditer(r'STRING (\d+)[^\n]*\n(?://[^\n]*\n)*\{\n(.*?)\n\}',t,re.S):
        out.append((int(m.group(1)),m.group(2)))
    return out
def build(items):
    s=''.join('STRING %d\n{\n%s\n}\n\n'%(i,v) for i,v in items)
    return ('\ufeff'+s.replace('\n','\r\n')).encode('utf-8')
