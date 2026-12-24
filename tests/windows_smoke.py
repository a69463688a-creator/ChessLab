"""Start the packaged Windows .exe and ask its HTTP service for a real engine line."""
import json, socket, subprocess, time, urllib.request
from pathlib import Path

base=Path(__file__).resolve().parents[1]
with socket.socket() as s:
    s.bind(("127.0.0.1",0))
    port=s.getsockname()[1]
proc=subprocess.Popen([str(base/"ChessLab.exe"),"--port",str(port),"--no-open","--idle-timeout","6"],
                      creationflags=subprocess.CREATE_NO_WINDOW)
url=f"http://127.0.0.1:{port}"
client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def api(a,**args):
    req=urllib.request.Request(url+'/api/'+a,json.dumps(args).encode(),
                               headers={"Content-Type":"application/json","Origin":url})
    with client.open(req,timeout=8) as resp:
        return json.load(resp)

for i in range(100):
    try:
        home=api('home')
        break
    except OSError:
        if proc.poll() is not None:
            raise RuntimeError(f"exit {proc.returncode}")
        time.sleep(.25)
else:
    raise RuntimeError('could not start desktop host')
assert home['engine']
for route in ['/','/style.css','/app.js','/board-fx.js','/piece/n','/logo.svg',
              '/position-core.js','/position.js','/position.css','/tactics.js','/tactics.css']:
    with client.open(url+route,timeout=4) as resp:
        assert resp.status==200
        body=resp.read()
        assert len(body)>100
        if route=='/':
            assert b'<title>ChessLab ' in body
for sound in ['move','capture','brilliant','tricky','blunder']:
    with client.open(url+'/sounds/'+sound+'.wav',timeout=4) as resp:
        assert resp.headers.get_content_type()=='audio/wav'
        assert resp.read()==(base/'web'/'sounds'/(sound+'.wav')).read_bytes()
game=api('game',id='demo')
assert api("book")[1]["name"]=="Sicilian Defense: Open, Najdorf Variation"
opening_moves=api("branches",root=game["root"],moves=[])["branches"]
assert next(m for m in opening_moves if m["uci"]=="e2e4")["line"]["name"]=="King's Pawn Opening"
assert isinstance(api("branches",root=game["root"],moves=[],personal=True)["branches"],list)
args=dict(root=game["root"],moves=game["moves"][:30],opts=dict(ms=350,hash=64,threads=3))
result=api('live',**args)
print(home["count"],"openings. Best line:",result['lines'][0]['san'],flush=True)
assert result["mate"]==2
ev=dict(result,fen=api('path',**args)['frames'][-1]['fen'])
hit=api('tactics',**args,request='packaged-mate',evaluation=ev)['hit']
assert hit['kind']=='mate' and [m['san'] for m in hit['lines'][0]['moves']]==['Qb8+','Nxb8','Rd8#']
print("Packaged tactical warning passed.",flush=True)
assert "brilliant" not in api("sounds") or api("sounds")["brilliant"]["name"]
args.update(moves=["f2f3","e7e5","g2g4"],grade=True)
assert api("live",**args)["mark"]["kind"]=="blunder"
args["moves"].append("d8h4")
assert api("live",**args)["mark"]["kind"]=="best"
sample=dict(root="r1bqkb1r/pp3ppp/2np1n2/1N2p3/4P3/2N5/PPP2PPP/R1BQKB1R w KQkq - 0 7",
            moves=[],request="packaged-plans",opts=args["opts"])
result=api('position',**sample)
assert result['record']['schemes'][0]['target']=='d5'
assert api('probe',**sample,candidates=['c1g5'])['lines']['c1g5']['uci'][0]=='c1g5'
print('Packaged Kibitz and Stockfish position check passed.',flush=True)
sample.update(root='r2qkb1r/pp1bpppp/2np1n2/6B1/3NP3/2N5/PPPQ1PPP/R3KB1R b KQkq - 3 7')
for mode in ('rapid','blitz'):
    policy=api('human',players={'speed':mode},**sample)
    assert policy['mode']==mode and len(policy['rows'])>10
    assert abs(sum(m['p'] for m in policy['rows'])-1)<.0001
    p=next(m['p'] for m in policy['rows'] if m['uci']=='h7h6')
    if mode=='rapid':
        assert abs(p-.099644)<.0001
    print('Packaged Maia-2',mode,p,flush=True)
trial=api("live",root=game['root'],moves=game['moves'][:19],grade=True,opts=args['opts'])
assert trial['mark']['kind']=='brilliant' and trial['mark']['verification']['accept']=='cxb5'
print('Packaged second pass verified.',flush=True)
assert proc.wait(timeout=12)==0
print("Packaged Windows smoke test passed.")
