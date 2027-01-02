"""Natural public core-shield transitions and actual minimap core marker audit."""
import argparse,json,math,hashlib
from playwright.sync_api import sync_playwright,expect
TEAMS=("verdant","ember")
TRANSITIONS={"verdant":(22891,"tower-verdant-top-t2-12","core-verdant-17"),"ember":(25861,"tower-ember-mid-t2-21","core-ember-24")}
PARENT_HASHES={"1368:1:verdant":{"inner":"a776ae34c4b5ff245cbe4b0f8f10a5c4596f52e18b241911087836ffa97b3376","outer":"7d0ea307e2d09c5faca7b52911d17dd27ec92e07b9ab436cc6b0af4aed28dfed","camera":{"x":58.395,"y":41.56727272727273,"w":87.21,"h":58.86545454545455,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1368:1:ember":{"inner":"fe956f950852c1d40108daad5ef0a5f28fb1251a298caa7a7f0a20e104ed20ec","outer":"96d4bd8a84b91779a46878bad2b6d361201185bca2c8e7f841173efe7fbb4cf4","camera":{"x":58.395,"y":41.56727272727273,"w":87.21,"h":58.86545454545455,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1024:1:verdant":{"inner":"a776ae34c4b5ff245cbe4b0f8f10a5c4596f52e18b241911087836ffa97b3376","outer":"7d0ea307e2d09c5faca7b52911d17dd27ec92e07b9ab436cc6b0af4aed28dfed","camera":{"x":69.36,"y":46.21454545454545,"w":65.28,"h":49.5709090909091,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1024:1:ember":{"inner":"fe956f950852c1d40108daad5ef0a5f28fb1251a298caa7a7f0a20e104ed20ec","outer":"96d4bd8a84b91779a46878bad2b6d361201185bca2c8e7f841173efe7fbb4cf4","camera":{"x":69.36,"y":46.21454545454545,"w":65.28,"h":49.5709090909091,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"390:1:verdant":{"inner":"307a8f684f682cbc3ffe761429c0a1a1eca624f565da5485e9faa6bad5bed8dd","outer":"bf5f86e7ae9377e41529a91bace6894664f0e25af80b065b7776f578bb1e9a2e","camera":{"x":41.271875,"y":21.57272727272727,"w":11.456249999999999,"h":26.854545454545452,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"390:1:ember":{"inner":"716aaf365f4c35acf0f4e569736e323f4b7fe647ac8242f858dd98502c39cb87","outer":"e9b6dcb1cc51f156c7b746dd8fbdb07bfdcfdd5a7b6be8642bfedc75f033cb2d","camera":{"x":41.271875,"y":21.57272727272727,"w":11.456249999999999,"h":26.854545454545452,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1368:0:verdant":{"inner":"53616d58419f5145ca23db792eb53559f1ff199d9bdaed5af2326b971e974ab0","outer":"dc19cb889585962931e724fcba8d7e705b06acb4ddafe59d5f0f37e6a387d3f7","camera":{"x":58.395,"y":41.56727272727273,"w":87.21,"h":58.86545454545455,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1368:0:ember":{"inner":"49a97cabce666a0fdc5e44fecc19a70ad2c5cb678557b6b9cfed36e76bf5fdf5","outer":"7ff590b6d551fdee8b5f0b791dfbd32dc553982aad9ed78dd68274e39287a37d","camera":{"x":58.395,"y":41.56727272727273,"w":87.21,"h":58.86545454545455,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1024:0:verdant":{"inner":"53616d58419f5145ca23db792eb53559f1ff199d9bdaed5af2326b971e974ab0","outer":"dc19cb889585962931e724fcba8d7e705b06acb4ddafe59d5f0f37e6a387d3f7","camera":{"x":69.36,"y":46.21454545454545,"w":65.28,"h":49.5709090909091,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"1024:0:ember":{"inner":"49a97cabce666a0fdc5e44fecc19a70ad2c5cb678557b6b9cfed36e76bf5fdf5","outer":"7ff590b6d551fdee8b5f0b791dfbd32dc553982aad9ed78dd68274e39287a37d","camera":{"x":69.36,"y":46.21454545454545,"w":65.28,"h":49.5709090909091,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"390:0:verdant":{"inner":"98d2c1f04118650bb392da472e7ba7afedfe18a14398263c663611ca5613703e","outer":"b59c5f5390ad19c5b1f2480b3f04f98354588a069539e5f3b8e5835d49c9d4b0","camera":{"x":41.271875,"y":21.57272727272727,"w":11.456249999999999,"h":26.854545454545452,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}},"390:0:ember":{"inner":"49a97cabce666a0fdc5e44fecc19a70ad2c5cb678557b6b9cfed36e76bf5fdf5","outer":"78b9055555d0d9e1ac8457c83a94850104137ce1aeda6ba7f361b4abe1e5c0bc","camera":{"x":41.271875,"y":21.57272727272727,"w":11.456249999999999,"h":26.854545454545452,"color":"rgba(242, 232, 199, 0.72)","width":1,"dash":[]}}}
OBSERVE=r"""()=>{
 const proto=CanvasRenderingContext2D.prototype,fill=proto.fillRect,stroke=proto.strokeRect,arc=proto.arc,path=proto.stroke;
 const trace={frame:0,fill:[],stroke:[],arcs:[],paths:[],seq:0};window.__r123MinimapTrace=trace;
 function watchedFill(x,y,w,h){
   if(this.canvas.dataset?.testid==='minimap'){
    if(x===0&&y===0){trace.frame++;trace.fill=[];trace.stroke=[];trace.arcs=[];trace.paths=[];trace.seq=0}
    trace.fill.push({x,y,w,h,color:typeof this.fillStyle==='string'?this.fillStyle:'gradient',alpha:this.globalAlpha,seq:++trace.seq});
   }
   return fill.apply(this,arguments);
 };
 function watchedStroke(x,y,w,h){
   if(this.canvas.dataset?.testid==='minimap')trace.stroke.push({x,y,w,h,color:this.strokeStyle,width:this.lineWidth,dash:this.getLineDash(),seq:++trace.seq});
   return stroke.apply(this,arguments);
 }
 function watchedArc(x,y,radius,start,end,ccw){if(this.canvas.dataset?.testid==='minimap')trace.arcs.push({x,y,radius,start,end,seq:++trace.seq});return arc.apply(this,arguments);}
 function watchedPath(){if(this.canvas.dataset?.testid==='minimap')trace.paths.push({color:this.strokeStyle,width:this.lineWidth,dash:this.getLineDash(),seq:++trace.seq});return path.apply(this,arguments);}
 trace.toggle=on=>{proto.fillRect=on?watchedFill:fill;proto.strokeRect=on?watchedStroke:stroke;proto.arc=on?watchedArc:arc;proto.stroke=on?watchedPath:path};
 trace.toggle(true);
}"""
CAPTURE=r"""(c,data)=>{
 const ctx=c.getContext('2d'),r=c.getBoundingClientRect(),sx=c.width/r.width,sy=c.height/r.height,trace=window.__r123MinimapTrace;
 const point={x:data.position.x/3200*r.width,y:data.position.y/2200*r.height};
 const matches=trace.fill.filter(f=>Math.abs(f.x-(point.x-4))<.01&&Math.abs(f.y-(point.y-4))<.01&&f.w===8&&f.h===8);
 const near=a=>Math.abs(a.x-(point.x-5.5))<.01&&Math.abs(a.y-(point.y-5.5))<.01&&a.w===11&&a.h===11;
 const shields=trace.stroke.filter(near);
 const local=(radius)=>{
  const l=Math.floor((point.x-radius)*sx),t=Math.floor((point.y-radius)*sy),right=Math.ceil((point.x+radius)*sx),bottom=Math.ceil((point.y+radius)*sy);
  if(l<0||t<0||right>c.width||bottom>c.height)throw Error(JSON.stringify({point,sx,sy,l,t,right,bottom,width:c.width,height:c.height}));
  const d=ctx.getImageData(l,t,right-l,bottom-t).data,inside=[];let team=0,outer=0,pale=0;
  for(let i=0;i<d.length;i+=4){
   const p=i/4,x=(l+p%(right-l)+.5)/sx,y=(t+Math.floor(p/(right-l))+.5)/sy;
   if(Math.abs(x-point.x)<=radius&&Math.abs(y-point.y)<=radius){
    inside.push(...d.slice(i,i+4));if(data.rgb.every((n,k)=>Math.abs(n-d[i+k])<=4))team++;
    if(Math.abs(x-point.x)>4.25||Math.abs(y-point.y)>4.25){outer++;if(d[i]>=150&&d[i+1]>=170&&d[i+2]>=200&&d[i+2]>=d[i+1]+8)pale++;}
   }
  }
  return {bytes:inside,teamCssPixels:team/(sx*sy),outerCssPixels:outer/(sx*sy),paleCssPixels:pale/(sx*sy)};
 };
 const native=window.__TRILANE_TEST__.snapshot(true),colors={verdant:'#63d39b',ember:'#ff775d'};
 const loc=e=>({x:e.position.x/3200*r.width,y:e.position.y/2200*r.height});
 const expected=[...native.coreTactics.map(e=>({e,size:8,alpha:1})),...native.towerTactics.filter(e=>e.alive).map(e=>({e,size:5,alpha:1})),...native.creepTactics.filter(e=>e.alive).map(e=>({e,size:1.6,alpha:.45}))];
 const close=(a,b)=>Math.abs(a-b)<.01;
 const actual=trace.fill.slice(1);
 const fillsMatch=actual.length===expected.length&&expected.every(({e,size,alpha},i)=>{const p=loc(e),a=actual[i];return close(a.x,p.x-size/2)&&close(a.y,p.y-size/2)&&close(a.w,size)&&close(a.h,size)&&a.color===colors[e.team]&&close(a.alpha,alpha)});
 const heroExpected=[{...native.player,isPlayer:true},...native.aiTactics].filter(h=>h.alive);
 const arcsMatch=heroExpected.length===trace.arcs.length&&heroExpected.every((h,i)=>{const p=loc(h),a=trace.arcs[i];return close(a.x,p.x)&&close(a.y,p.y)&&close(a.radius,h.isPlayer?4:2.5)});
 return {frame:trace.frame,fillsMatch,arcsMatch,fillCount:actual.length,heroCount:heroExpected.length,shields,css:[r.width,r.height],backing:[c.width,c.height],point,matches,stroke:trace.stroke,inner:local(2.5),outer:local(6),
   actualHit:document.elementFromPoint(r.left+point.x,r.top+point.y)===c};
}"""
def scenario(b,url,w,h,smooth,baseline):
 p=b.new_page(viewport={"width":1368,"height":912},device_scale_factor=2 if smooth else 1,has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 try:
  p.goto(url,wait_until="networkidle");p.evaluate(OBSERVE)
  if smooth:p.get_by_test_id("display-quality-menu").click()
  p.get_by_test_id("hero-ranger").click();p.get_by_test_id("start-game").click()
  p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked");p.keyboard.press("p");expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
  p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
  def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
  def tick(n):
   old=snap()["tick"];assert old<=n,(old,n)
   events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true).filter(e=>e.type==='coreExposed'||(e.type==='death'&&e.entityKind==='tower')):[]",n-old)
   assert snap()["tick"]==n,(n,snap()["tick"]);p.wait_for_timeout(170);return events
  assert snap()["seed"]==20260728 and snap()["timeScale"]==.5
  tick(30);p.set_viewport_size({"width":w,"height":h});p.mouse.move(w*.44,h*.44);p.wait_for_timeout(170)
  c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap")
  def core(team):return next(x for x in snap()["coreTactics"] if x["team"]==team)
  def mapclick(x,y):
   box=mm.bounding_box();xy=(box["x"]+box["width"]*x/3200,box["y"]+box["height"]*y/2200)
   assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy)
   before=snap();p.mouse.click(*xy);p.wait_for_timeout(140);after=snap()
   assert all(before[k]==after[k] for k in ("tick","time","player","order","timeScale"))
   return after["camera"]
  center=mapclick(1600,1100)
  assert ("浅蓝框表示核心护盾" in mm.get_attribute("title"))==(not baseline)
  assert ("浅蓝框表示核心护盾" in mm.get_attribute("aria-label"))==(not baseline)
  # Actual own M route over the still-shielded enemy square; normal
  # movement path, anchor and marker must draw after both shield frames.
  p.evaluate("""window.__r123MapInput=[];document.addEventListener('mousedown',e=>{if(e.isTrusted&&e.target?.dataset?.testid==='minimap')window.__r123MapInput.push([e.clientX,e.clientY,e.button])},true)""")
  old=snap();box=mm.bounding_box();q=core("ember")
  target=(box["x"]+box["width"]*q["position"]["x"]/3200,box["y"]+box["height"]*q["position"]["y"]/2200)
  assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",target)
  c.focus();p.keyboard.press("m");expect(p.get_by_test_id("targeting-status")).to_be_visible();p.mouse.click(*target);p.wait_for_timeout(140)
  native=snap();event=p.evaluate("window.__r123MapInput.at(-1)")
  dest={"x":(event[0]-box["x"])*3200/box["width"],"y":(event[1]-box["y"])*2200/box["height"]}
  assert native["order"]["type"]=="move" and math.hypot(native["order"]["destination"]["x"]-dest["x"],native["order"]["destination"]["y"]-dest["y"])<1e-6
  assert all(native[k]==old[k] for k in ("tick","time","player","camera","timeScale","coreTactics"))
  route=p.evaluate("()=>{const t=window.__r123MinimapTrace;return {shields:t.stroke.filter(s=>s.color==='#cde6ff'),route:t.paths.filter(s=>s.color==='#79e7f0'),lastStroke:t.stroke.at(-1),arcs:t.arcs}}")
  assert len(route["route"])==2 and {r["width"] for r in route["route"]}=={1.5,2}
  assert len(route["shields"])==(0 if baseline else 2) and all(s["seq"]<route["route"][0]["seq"] for s in route["shields"])
  assert route["route"][-1]["seq"]<route["arcs"][-1]["seq"]<route["lastStroke"]["seq"]
  expect(p.get_by_test_id("targeting-status")).to_have_count(0)
  p.keyboard.press("s");p.wait_for_timeout(140);after=snap()
  assert all(after[k]==old[k] for k in ("tick","time","player","order","camera","timeScale","coreTactics"))
  def capture(team,shielded):
   s=snap();q=core(team);assert q["alive"] and q["shielded"]==shielded and s["status"]=="playing" and s["player"]["alive"]
   ref=p.get_by_test_id("core-objective-"+team);expect(ref).to_be_visible();expect(ref).to_have_attribute("data-status","shielded" if shielded else "exposed")
   color="#63d39b" if team=="verdant" else "#ff775d";rgb=[int(color[i:i+2],16) for i in (1,3,5)]
   m=mm.evaluate(CAPTURE,{"position":q["position"],"rgb":rgb})
   assert len(m["matches"])==1 and m["matches"][0]["color"]==color and m["matches"][0]["alpha"]==1 and m["actualHit"],m
   assert abs(m["backing"][0]-round(m["css"][0]*(1.35 if smooth else 1)))<=1
   assert m["inner"]["teamCssPixels"]>=12,m
   for key in ("inner","outer"):
    a=m[key];a["sha256"]=hashlib.sha256(bytes(a.pop("bytes"))).hexdigest()
   # The original core square, tower/creep rects, hero circles and actual
   # camera rectangle remain native, behind existing HUD hit semantics.
   assert m["fillsMatch"] and m["arcsMatch"],m
   camera=[{k:v for k,v in r.items() if k!="seq"} for r in m["stroke"] if r["color"]!="#cde6ff"]
   frozen=PARENT_HASHES[f"{w}:{int(smooth)}:{team}"]
   assert camera==[frozen["camera"]],(camera,frozen)
   assert m["inner"]["sha256"]==frozen["inner"],(team,m,frozen)
   assert len(m["shields"])==(1 if shielded and not baseline else 0),m["shields"]
   assert len(m["stroke"])==1+(0 if baseline else sum(q["shielded"] and q["alive"] for q in s["coreTactics"]))
   if shielded and not baseline:
    a=m["shields"][0];assert a["color"]=="#cde6ff" and a["width"]==1.25 and a["dash"]==[] and a["seq"]>m["matches"][0]["seq"]
    assert a["x"]-a["width"]/2>=0 and a["y"]-a["width"]/2>=0 and a["x"]+a["w"]+a["width"]/2<=m["css"][0] and a["y"]+a["h"]+a["width"]/2<=m["css"][1]
    assert m["outer"]["paleCssPixels"]>=8,m
   else:assert m["outer"]["sha256"]==frozen["outer"],(team,m,frozen)

   return {"tick":s["tick"],"core":q,"label":ref.inner_text(),"openLanes":ref.get_attribute("data-open-lanes"),"aria":ref.get_attribute("aria-label"),"camera":s["camera"],"map":m}
  def attack_core(shielded):
   s=snap();q=core("ember");assert s["player"]["alive"] and q["shielded"]==shielded
   cam=mapclick(q["position"]["x"],q["position"]["y"]);box=c.bounding_box()
   xy=(box["x"]+box["width"]/2+q["position"]["x"]-cam["x"],box["y"]+box["height"]/2+q["position"]["y"]-cam["y"])
   assert c.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy),(xy,cam,box)
   p.mouse.move(*xy);ins=p.get_by_test_id("target-inspection");expect(ins).to_have_attribute("data-target-id",q["id"])
   before=snap();assert before["inspection"]["preview"]["blocked"]==("shielded-core" if shielded else None)
   p.mouse.click(*xy,button="right");p.wait_for_timeout(120);after=snap()
   assert all(before[k]==after[k] for k in ("tick","time","player","timeScale","camera","coreTactics"))
   if shielded:
    expect(p.locator(".toast")).to_contain_text("核心仍受内塔护盾保护");assert after["order"]==before["order"]
   else:
    assert after["order"]["type"]=="attack" and after["order"]["targetId"]==q["id"]
   return {"shielded":shielded,"target":q["id"],"actualScreen":xy,"preview":before["inspection"]["preview"],"before":before["order"],"after":after["order"],"tick":after["tick"]}
  def measure_performance():
   performance=p.evaluate("""async()=>{const trace=window.__r123MinimapTrace;trace.toggle(false);const a=[];try{await new Promise(requestAnimationFrame);let t=performance.now();for(let i=0;i<60;i++){await new Promise(requestAnimationFrame);const n=performance.now();a.push(n-t);t=n}}finally{trace.toggle(true)}return {p95:[...a].sort((x,y)=>x-y)[56],over34:a.filter(v=>v>34).length,frames:a}}""")
   assert performance["p95"]<=20 and performance["over34"]<=1,performance
   p.wait_for_timeout(140)
   return performance
  results=[];attacks=[];performance=[]
  for team,(at,towerid,coreid) in TRANSITIONS.items():
   tick(at-1);assert snap()["order"]=={"type":"idle"};assert snap()["camera"]==center
   pre=capture(team,True);assert pre["openLanes"]==""
   if team=="verdant":
    old_perf=snap();performance.append({"phase":"bothShieldedLateGame","tick":old_perf["tick"],**measure_performance()})
    assert all(old_perf[k]==snap()[k] for k in ("tick","time","player","order","camera","timeScale","coreTactics"))
   if team=="ember":
    attacks.append(attack_core(True));assert mapclick(1600,1100)==center
   ev=tick(at);post=capture(team,False)
   assert pre["camera"]==post["camera"]==center and [{k:v for k,v in a.items() if k!="seq"} for a in pre["map"]["matches"]]==[{k:v for k,v in a.items() if k!="seq"} for a in post["map"]["matches"]]
   assert pre["map"]["inner"]["sha256"]==post["map"]["inner"]["sha256"],(team,pre,post)
   if baseline:assert pre["map"]["outer"]["sha256"]==post["map"]["outer"]["sha256"],(team,pre,post)
   else:assert pre["map"]["outer"]["sha256"]!=post["map"]["outer"]["sha256"] and pre["map"]["outer"]["paleCssPixels"]>=post["map"]["outer"]["paleCssPixels"]+8,(team,pre,post)
   assert any(e["type"]=="coreExposed" and e["coreId"]==coreid and e["tick"]==at for e in ev),ev
   assert any(e["type"]=="death" and e["entityId"]==towerid and e["tick"]==at for e in ev),ev
   assert post["openLanes"] and not next(t for t in snap()["towerTactics"] if t["id"]==towerid)["alive"]
   results.append({"team":team,"pre":pre,"post":post,"actualTransitionEvents":ev})
   if team=="ember":attacks.append(attack_core(False))
  # Touch camera gesture is real and cannot replace committed attack.
  before=snap();box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]/2,box["y"]+box["height"]/2);p.wait_for_timeout(150);after=snap()
  assert all(before[k]==after[k] for k in ("tick","time","player","order","timeScale","coreTactics")) and math.hypot(after["camera"]["x"]-1600,after["camera"]["y"]-1100)<20
  performance.append({"phase":"bothExposed","tick":after["tick"],**measure_performance()})
  assert all(after[k]==snap()[k] for k in ("tick","time","player","order","camera","timeScale"))

  assert not errors,errors
  return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"route":route,"actualTouchCamera":after["camera"],"performance":performance,"seed":20260728,"transitions":results,"actualEnemyCoreOrders":attacks,"pageErrors":errors}
 finally:p.close()
def main():
 x=argparse.ArgumentParser();x.add_argument("--url",required=True);x.add_argument("--chromium",required=True);x.add_argument("--baseline",action="store_true");x.add_argument("--smooth",action="store_true");a=x.parse_args()
 with sync_playwright() as pl:
  b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
  try:
   for w,h in [(1368,912),(1024,768),(390,844)]:print("R123_RESULT "+json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
  finally:b.close()
if __name__=="__main__":main()
