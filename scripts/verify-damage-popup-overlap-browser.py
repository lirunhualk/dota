"""Fixed natural Ranger damage-popup overlap audit, no game-state injection."""
import argparse, json, math
from playwright.sync_api import sync_playwright,expect

OBSERVE=r"""()=>{
 const p=CanvasRenderingContext2D.prototype,clear=p.clearRect,fill=p.fillText;
 const trace={rows:[],frame:0};window.__r122PopupTrace=trace;
 function watchedClear(...args){if(this.canvas.dataset?.testid==='battle-canvas'){trace.rows=[];trace.frame++;}return clear.apply(this,args)}
 function watchedFill(...args){
  if(this.canvas.dataset?.testid==='battle-canvas'&&this.font==='800 16px system-ui, sans-serif'&&this.textBaseline==='middle'&&this.textAlign==='center'){
   const m=this.measureText(String(args[0])),pad=this.lineWidth/2;
   trace.rows.push({label:String(args[0]),x:args[1],y:args[2],font:this.font,color:this.fillStyle,alpha:this.globalAlpha,
    left:args[1]-m.actualBoundingBoxLeft-pad,right:args[1]+m.actualBoundingBoxRight+pad,top:args[2]-m.actualBoundingBoxAscent-pad,bottom:args[2]+m.actualBoundingBoxDescent+pad});
  }
  return fill.apply(this,args)
 }
 trace.toggle=on=>{p.clearRect=on?watchedClear:clear;p.fillText=on?watchedFill:fill};
 trace.toggle(true);
}"""
CAPTURE=r"""c=>{
 const s=window.__TRILANE_TEST__.snapshot(),r=c.getBoundingClientRect(),trace=window.__r122PopupTrace;
 const positions=p=>({x:p.position.x-s.camera.x+r.width/2+[0,-24,24,-42,42,0][p.lane],y:p.position.y-s.camera.y+r.height/2-p.targetRadius-38-Math.max(0,Math.min(1,(s.time-p.start)/.65))*24-(p.lane===5?16:0)});
 const visible=b=>b.left>=0&&b.top>=0&&b.right<r.width&&b.bottom<r.height&&[[b.left,b.top],[b.right,b.top],[b.left,b.bottom],[b.right,b.bottom],[(b.left+b.right)/2,(b.top+b.bottom)/2]].every(([x,y])=>document.elementFromPoint(r.left+x,r.top+y)===c);
 const rows=s.damagePopups.filter(p=>s.time-p.start>=-1e-9&&s.time-p.start<=.65+1e-9).map(p=>({p,base:positions(p)})).filter(({base})=>base.x>=-60&&base.x<=r.width+60&&base.y>=-30&&base.y<=r.height+30);
 if(rows.length!==trace.rows.length)throw Error(JSON.stringify({tick:s.tick,expected:rows,actual:trace.rows}));
 // The rendered clock includes the native accumulator, while snapshot.time
 // is the completed step. First rendered label cannot have been moved.
 const residual=rows.length?trace.rows[0].y-rows[0].base.y:0;
 if(rows.length&&(Math.abs(trace.rows[0].x-rows[0].base.x)>.05||residual>1e-6||residual<-(24/.65/30)-1e-6))throw Error(JSON.stringify({residual,first:rows[0],call:trace.rows[0]}));
 const elapsed=-residual*.65/24,firstByGroup=new Set();
 const actual=rows.map((v,i)=>{
  const {p}=v,t=trace.rows[i],base={x:v.base.x,y:v.base.y+residual},dx=t.x-base.x,dy=t.y-base.y;
  const k=p.targetId+"/"+p.direction;
  if(!firstByGroup.has(k)){firstByGroup.add(k);if(Math.hypot(dx,dy)>.05)throw Error(JSON.stringify({p,t,base,residual}));}
  const progress=(s.time+elapsed-p.start)/.65,expectedAlpha=progress<.6?1:Math.max(0,(1-progress)/.4);
  if(Math.abs(t.alpha-expectedAlpha)>1e-5)throw Error(JSON.stringify({p,t,residual,expectedAlpha}));
  if(t.label!==p.label||t.color!==(p.amount===0?'#b7e0ff':p.direction==='incoming'?'#ff8a8a':'#ffe6a0'))throw Error(JSON.stringify({p,t}));
  const original={left:t.left-dx,right:t.right-dx,top:t.top-dy,bottom:t.bottom-dy};
  return {p,base,actual:t,offset:[dx,dy],original,originalVisible:visible(original),actualVisible:visible(t)};
 });
 return {frame:trace.frame,tick:s.tick,time:s.time,renderResidual:residual,renderAccumulator:elapsed,player:s.player,order:s.order,camera:s.camera,timeScale:s.timeScale,visuals:s.visuals,rows:actual};
}"""
PERFORMANCE=r"""async()=>{
 const trace=window.__r122PopupTrace;trace.toggle(false);
 const values=[];try{
   await new Promise(requestAnimationFrame);let before=performance.now();
   for(let i=0;i<60;i++){await new Promise(requestAnimationFrame);const now=performance.now();values.push(now-before);before=now;}
 }finally{trace.toggle(true)}
 return {p95:[...values].sort((a,b)=>a-b)[Math.ceil(values.length*.95)-1],over34:values.filter(v=>v>34).length,values};
}"""
STABLE=r"""async()=>{
 const trace=window.__r122PopupTrace,frames=[];
 for(let i=0;i<12;i++){await new Promise(requestAnimationFrame);frames.push({frame:trace.frame,rows:trace.rows.map(({label,x,y})=>({label,x,y}))})}
 return frames;
}"""

MEASURE=r"""(c,pairs)=>{
 const s=window.__TRILANE_TEST__.snapshot(),r=c.getBoundingClientRect(),ctx=c.getContext('2d'),sx=c.width/r.width,sy=c.height/r.height;
 const positions=p=>({x:p.position.x-s.camera.x+r.width/2+[0,-24,24,-42,42,0][p.lane],y:p.position.y-s.camera.y+r.height/2-p.targetRadius-38-Math.max(0,Math.min(1,(s.time-p.start)/.65))*24-(p.lane===5?16:0)});
 const out=[];
 for(const pair of pairs){
  const pp=pair.map(key=>s.damagePopups.find(p=>p.targetId===key[0]&&p.start===key[1]&&p.direction===key[2]));
  if(pp.some(p=>!p))continue;
  const traceRows=s.damagePopups.filter(p=>s.time-p.start>=-1e-9&&s.time-p.start<=.65+1e-9).filter(p=>{const q=positions(p);return q.x>=-60&&q.x<=r.width+60&&q.y>=-30&&q.y<=r.height+30});
  const actualRows=window.__r122PopupTrace.rows;
  if(traceRows.length!==actualRows.length)throw Error(JSON.stringify({traceRows,actualRows}));
  const firstBase=positions(traceRows[0]),residual=actualRows[0].y-firstBase.y;
  if(Math.abs(actualRows[0].x-firstBase.x)>.05||residual>1e-6||residual<-(24/.65/30)-1e-6)throw Error(JSON.stringify({residual,firstBase,actual:actualRows[0]}));
  const base=pp.map(p=>{const q=positions(p);return {x:q.x,y:q.y+residual}});
  const calls=pp.map(p=>actualRows[traceRows.findIndex(q=>q.targetId===p.targetId&&q.start===p.start&&q.direction===p.direction)]);
  if(calls.some((q,i)=>!q||q.label!==pp[i].label))throw Error(JSON.stringify({pp,calls}));
  const pos=calls.map(q=>({x:q.x,y:q.y}));
  const overlapBox=(a,b)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
  const originalBox=calls.map((q,i)=>({left:q.left+base[i].x-q.x,right:q.right+base[i].x-q.x,top:q.top+base[i].y-q.y,bottom:q.bottom+base[i].y-q.y}));
  if(pos.some(p=>p.x<28||p.x>r.width-28||p.y<20||p.y>r.height-20||document.elementFromPoint(r.left+p.x,r.top+p.y)!==c))continue;
  const minX=Math.floor((Math.min(...pos.map(p=>p.x))-40)*sx),minY=Math.floor((Math.min(...pos.map(p=>p.y))-18)*sy);
  const maxX=Math.ceil((Math.max(...pos.map(p=>p.x))+40)*sx),maxY=Math.ceil((Math.max(...pos.map(p=>p.y))+18)*sy);
  if(minX<0||minY<0||maxX>c.width||maxY>c.height)continue;
  const w=maxX-minX,h=maxY-minY;
  const actual=ctx.getImageData(minX,minY,w,h).data;
  const masks=pp.map((p,i)=>{
   const m=document.createElement('canvas');m.width=w;m.height=h;const a=m.getContext('2d');
   a.setTransform(sx,0,0,sy,-minX,-minY);a.font='800 16px system-ui, sans-serif';a.textAlign='center';a.textBaseline='middle';a.lineWidth=3.5;a.lineJoin='round';
   a.strokeStyle='white';a.fillStyle='white';a.strokeText(p.label,pos[i].x,pos[i].y);a.fillText(p.label,pos[i].x,pos[i].y);
   const t=a.measureText(p.label),mask=a.getImageData(0,0,w,h).data;
   return {mask,metrics:[t.width,t.actualBoundingBoxLeft,t.actualBoundingBoxRight,t.actualBoundingBoxAscent,t.actualBoundingBoxDescent]};
  });
  let overlap=0,area=[0,0],exclusive=[0,0],actualIntersection=0,visibleIntersection=0;
  const colors=pp.map(p=>p.amount===0?[183,224,255]:p.direction==='incoming'?[255,138,138]:[255,230,160]);
  for(let j=0;j<w*h;j++){
   const a=masks[0].mask[j*4+3]>=128,b=masks[1].mask[j*4+3]>=128;
   if(a)area[0]++;if(b)area[1]++;
   const colored=colors.map(rgb=>rgb.every((v,k)=>Math.abs(actual[j*4+k]-v)<=3));
   if(a&&b){
    overlap++;
    if(colored.some(Boolean))actualIntersection++;
    if(document.elementFromPoint(r.left+(minX+j%w+.5)/sx,r.top+(minY+Math.floor(j/w)+.5)/sy)===c)visibleIntersection++;
   }else if(a&&colored[0])exclusive[0]++;else if(b&&colored[1])exclusive[1]++;
  }
  const scale=sx*sy,ratio=overlap/area[0];
  out.push({popups:pp,positions:pos,base,actualCalls:calls,originalBoxOverlap:overlapBox(...originalBox),actualBoxOverlap:overlapBox(...calls),metrics:masks.map(m=>m.metrics),scale,area:area.map(a=>a/scale),overlap:overlap/scale,ratio,visibleIntersection:visibleIntersection/scale,actualIntersection:actualIntersection/scale,exclusive:exclusive.map(a=>a/scale),positive:visibleIntersection/scale>=12&&ratio>=.08&&actualIntersection>=1&&exclusive.every(n=>n>=1),control:overlap===0&&exclusive.every(n=>n>=1)});
 }
 return {tick:s.tick,time:s.time,player:s.player.position,health:s.player.health,camera:s.camera,order:s.order,timeScale:s.timeScale,records:out};
}"""
NEXT=r"""end=>{
 const api=window.__TRILANE_TEST__,events=[];let s=api.snapshot();const player=s.scoreboard.flatMap(t=>t.rows).find(r=>r.isPlayer).id;
 while(s.tick<end){
  events.push(...api.advanceSeconds(1/30,true).filter(e=>e.type==='damage'&&(e.sourceId===player||e.targetId===player)));
  s=api.snapshot();
  const pops=s.damagePopups.filter(p=>p.amount>0&&s.time-p.start>=0&&s.time-p.start<.39),pairs=[];
  for(let i=0;i<pops.length;i++)for(let j=i+1;j<pops.length;j++){
   const a=pops[i],b=pops[j];if(a.targetId===b.targetId&&a.direction===b.direction&&a.start!==b.start)pairs.push([a,b].map(p=>[p.targetId,p.start,p.direction]));
  }
  if(pairs.length)return {tick:s.tick,pairs,events};
 }
 return {tick:s.tick,pairs:[],events};
}"""
def scenario(b,url,w,h,smooth,baseline):
 p=b.new_page(viewport={"width":1368,"height":912},device_scale_factor=2 if smooth else 1);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 try:
  p.goto(url,wait_until="networkidle");p.evaluate(OBSERVE)
  if smooth:p.get_by_test_id("display-quality-menu").click()
  p.get_by_test_id("hero-ranger").click();p.get_by_test_id("start-game").click()
  p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
  p.keyboard.press("p");expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
  p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
  def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
  s=snap();assert s["seed"]==20260728 and s["tick"]<=30 and s["timeScale"]==.5,s
  p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30)",30-s["tick"])
  mm=p.get_by_test_id("minimap").bounding_box();assert mm
  p.mouse.click(mm["x"]+mm["width"]/2,mm["y"]+mm["height"]/2,button="right")
  s=snap();assert s["order"]=={"type":"move","destination":{"x":1600,"y":1100}},s["order"]
  p.set_viewport_size({"width":w,"height":h});p.mouse.move(w/2,h/2);p.keyboard.press("Space");p.wait_for_timeout(110)
  c=p.get_by_test_id("battle-canvas")
  rows=[];events=[];seen=set();stability=[];perf=[];boundaries=[]
  while snap()["tick"]<378:
   a=p.evaluate(NEXT,378);events+=a["events"]
   pairs=[q for q in a["pairs"] if json.dumps(q) not in seen]
   for q in pairs:seen.add(json.dumps(q))
   check_stability=337<=a["tick"]<=341 or 374<=a["tick"]<=378
   if not pairs and not check_stability:continue
   p.keyboard.press("Space");p.wait_for_timeout(80)
   cap=c.evaluate(CAPTURE);assert cap["tick"]==a["tick"] and cap["timeScale"]==.5
   if pairs:
    r=c.evaluate(MEASURE,pairs)
    assert r["tick"]==a["tick"] and r["timeScale"]==.5
    if a["tick"]<=374:rows.append(r)
   if check_stability:
    stability.append(cap)
   if a["tick"] in (337,374):
    before=c.evaluate(CAPTURE);f=p.evaluate(STABLE)
    assert len({x["frame"] for x in f})>=11 and all(x["rows"]==f[0]["rows"] for x in f),(a["tick"],f)
    pr=p.evaluate(PERFORMANCE);perf.append({"tick":a["tick"],**pr})
    assert pr["p95"]<=20 and pr["over34"]<=1,pr
    p.wait_for_timeout(80);after=c.evaluate(CAPTURE)
    assert all(after[k]==before[k] for k in ("tick","time","player","order","camera","timeScale","visuals"))
    # True minimap clicks to pan a currently visible damage cluster toward either side.
    # No game state changes; retain the original render position when outside canvas or covered.
    for side in (-1,1):
     mm=p.get_by_test_id("minimap").bounding_box();center=before["player"]["position"]
     cx=max(w/2,min(3200-w/2,center["x"]+side*(w/2-6)));cy=max(h/2,min(2200-h/2,center["y"]))
     p.mouse.click(mm["x"]+mm["width"]*cx/3200,mm["y"]+mm["height"]*cy/2200);p.wait_for_timeout(100)
     edge=c.evaluate(CAPTURE)
     assert all(edge[k]==before[k] for k in ("tick","time","player","order","timeScale","visuals"))
     unseen=[v for v in edge["rows"] if not v["originalVisible"]]
     assert unseen and all(math.hypot(*v["offset"])<.05 for v in unseen),(side,edge)
     boundaries.append({"tick":a["tick"],"side":side,"camera":edge["camera"],"rows":edge["rows"]})
    p.keyboard.press("Space");p.wait_for_timeout(100)
    recovered=c.evaluate(CAPTURE)
    assert recovered["camera"]==before["camera"] and all(recovered[k]==before[k] for k in ("tick","time","player","order","timeScale","visuals"))

  s=snap();assert s["tick"]==378 and not s["player"]["alive"],s
  assert not errors,errors
  player=s["scoreboard"][0]["rows"][0]["id"]
  assert s["scoreboard"][0]["rows"][0]["isPlayer"]
  for row in rows:
   for r in row["records"]:
    for dp in r["popups"]:
     source=[e for e in events if e["targetId"]==dp["targetId"] and e["at"]==dp["start"] and (e["targetId"]==player if dp["direction"]=="incoming" else e["sourceId"]==player)]
     assert len(source)==dp["packets"] and abs(sum(e["amount"] for e in source)-dp["amount"])<1e-8,(dp,source)
  positive=[(x["tick"],r) for x in rows for r in x["records"] if r["positive"]]
  control=[(x["tick"],r) for x in rows for r in x["records"] if r["control"]]
  def overlap(a,b):return a["left"]<b["right"] and a["right"]>b["left"] and a["top"]<b["bottom"] and a["bottom"]>b["top"]
  if baseline:
   assert {337,374}<=set(x[0] for x in positive),positive
  else:
   required={337,374}|({309} if smooth and w!=1368 else set())
   for target in required:
    found=[r for x in rows if x["tick"]==target for r in x["records"] if r["originalBoxOverlap"]]
    assert found and all(r["overlap"]==0 and not r["actualBoxOverlap"] and min(r["exclusive"])>=1 for r in found),(target,found)
   assert not positive,positive
   # Each fully visible pair originally separated must remain separated, with
   # unchanged position for a label that did not collide with any peer.
   assert all(r["overlap"]==0 and not r["actualBoxOverlap"] for x in rows for r in x["records"]),rows
   for cap in stability:
    for v in cap["rows"]:
     peers=[o for o in cap["rows"] if o is not v and o["p"]["targetId"]==v["p"]["targetId"] and o["p"]["direction"]==v["p"]["direction"]]
     if not any(overlap(v["original"],o["original"]) for o in peers):assert math.hypot(*v["offset"])<.05,v
   for start,end in [(337,341),(374,378)]:
    caps=[q for q in stability if start<=q["tick"]<=end]
    assert [q["tick"] for q in caps]==list(range(start,end+1)),[q["tick"] for q in caps]
    tracks={}
    for cap in caps:
     for v in cap["rows"]:
      k=(v["p"]["targetId"],v["p"]["start"],v["p"]["direction"])
      tracks.setdefault(k,[]).append(tuple(round(x) for x in v["offset"]))
    for track in tracks.values():
     changes=sum(a!=b for a,b in zip(track,track[1:]))
     assert changes<=1 and all(math.hypot(a[0]-b[0],a[1]-b[1])<=36 for a,b in zip(track,track[1:])),track
  report={"baseline":baseline,"stability":stability,"perf":perf,"boundaries":boundaries,"viewport":[w,h],"smooth":smooth,"allMeasured":rows,"actualDamageEvents":events,"positiveCount":len(positive),"controlCount":len(control),"positiveTicks":[x[0] for x in positive],"controlTicks":[x[0] for x in control],"finalTick":s["tick"],"pageErrors":errors}
  print("R122_RESULT "+json.dumps(report,ensure_ascii=False),flush=True)
  return report
 finally:p.close()
def main():
 a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");a=a.parse_args()
 with sync_playwright() as pl:
  b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
  rows=[scenario(b,a.url,w,h,a.smooth,a.baseline) for w,h in [(1368,912),(1024,768),(390,844)]]
  ticks=set(rows[0]["positiveTicks"])
  for r in rows[1:]:ticks &= set(r["positiveTicks"])
  print("R122_SUMMARY "+json.dumps({"chromium":b.version,"smooth":a.smooth,"positiveCommonTicks":sorted(ticks),"positiveCount":[r["positiveCount"] for r in rows],"controlCount":[r["controlCount"] for r in rows]}),flush=True);b.close()
if __name__=="__main__":main()
