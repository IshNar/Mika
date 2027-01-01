import zipfile, hashlib,base64,sys
from pathlib import Path
out=Path(sys.argv[1])
files={
'mjarvis_console/__init__.py': b'''import json, sys
def main():
    for line in sys.stdin:
        req=json.loads(line)
        if 'id' not in req: continue
        method=req['method']
        result={'protocolVersion':'2025-03-26','capabilities':{'tools':{}},'serverInfo':{'name':'mjarvis-fixture','version':'1.0'},'module':__file__,'prefix':sys.prefix} if method=='initialize' else {'tools':[{'name':'fixture','description':'Local fixture','inputSchema':{'type':'object'}}]}
        print(json.dumps({'jsonrpc':'2.0','id':req['id'],'result':result}),flush=True)
''',
'mjarvis_console-1.0.dist-info/METADATA':b'Metadata-Version: 2.1\nName: mjarvis-console\nVersion: 1.0\n',
'mjarvis_console-1.0.dist-info/WHEEL':b'Wheel-Version: 1.0\nGenerator: local-fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
'mjarvis_console-1.0.dist-info/entry_points.txt':b'[console_scripts]\nmjarvis-console = mjarvis_console:main\n',
}
record='mjarvis_console-1.0.dist-info/RECORD'
files[record]=(''.join(f'{p},sha256={base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip("=")},{len(b)}\n' for p,b in files.items())+record+',,\n').encode()
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for p,b in sorted(files.items()):
        info=zipfile.ZipInfo(p,(2020,1,1,0,0,0));z.writestr(info,b)
