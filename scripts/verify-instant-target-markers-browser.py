"""Real native instant-skill coverage and individual visible target cue audit."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

INIT="""(()=>{const C=CanvasRenderingContext2D.prototype,m=[C.beginPath,C.moveTo,C.lineTo,C.stroke,C.clearRect];window.r116paths=[];let path=[];const isBattle=c=>c.canvas?.dataset?.testid==='battle-canvas';C.beginPath=function(...a){if(isBattle(this))path=[];return m[0].apply(this,a)};C.moveTo=function(x,y){if(isBattle(this)&&this.strokeStyle==='#e9ff9d')path.push([x,y]);return m[1].call(this,x,y)};C.lineTo=function(x,y){if(isBattle(this)&&this.strokeStyle==='#e9ff9d')path.push([x,y]);return m[2].call(this,x,y)};C.stroke=function(...a){const r=m[3].apply(this,a);if(isBattle(this)&&this.strokeStyle==='#e9ff9d'&&path.length)window.r116paths.push(path.slice());return r};C.clearRect=function(...a){if(isBattle(this))window.r116paths=[];return m[4].apply(this,a)};const wrappers=[C.beginPath,C.moveTo,C.lineTo,C.stroke,C.clearRect],names=['beginPath','moveTo','lineTo','stroke','clearRect'];window.r116Suspend=()=>names.forEach((n,i)=>C[n]=m[i]);window.r116Resume=()=>names.forEach((n,i)=>C[n]=wrappers[i]);})()"""

def scenario(browser,url,w,h,baseline,offscreen_aim=False,smooth=False,edge_aim=False,tick_check=False):
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);errors=[];page.on("pageerror",lambda e:errors.append(str(e)));page.add_init_script(INIT)
    try:
        page.goto(url,wait_until="networkidle");
        if smooth:page.get_by_test_id("display-quality-menu").tap();expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert page.evaluate("document.pointerLockElement===null")
        page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=page.get_by_test_id("battle-canvas");
        if smooth:assert canvas.evaluate("e=>e.width===Math.round(e.getBoundingClientRect().width*1.35) && window.devicePixelRatio===2")
        mm=page.get_by_test_id("minimap");banner=page.get_by_test_id("targeting-status");cue=page.get_by_test_id("instant-ability-coverage")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            e=page.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n;page.wait_for_timeout(120);return e
        def mapxy(p,integer=False):
            b=mm.bounding_box();assert b
            x=p[0]/3200*b["width"];y=p[1]/2200*b["height"]
            if integer:x=math.floor(x+.5);y=math.floor(y+.5)
            return b["x"]+x,b["y"]+y
        def pan(p):
            xy=mapxy(p);assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy);page.mouse.click(*xy);page.wait_for_timeout(160)
        def screen(p):
            s=snap();b=canvas.bounding_box();return b["x"]+b["width"]/2+p[0]-s["camera"]["x"],b["y"]+b["height"]/2+p[1]-s["camera"]["y"]
        def hover(p):
            xy=screen(p);assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,snap()["camera"]);page.mouse.move(*xy);page.wait_for_timeout(160);return xy
        def visible(p):
            xy=screen((p["x"],p["y"]));return bool(canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy))
        def dist(p,q):return math.hypot(p["x"]-q["x"],p["y"]-q["y"])
        def segment(p,a,b):
            dx=b["x"]-a["x"];dy=b["y"]-a["y"];l=dx*dx+dy*dy
            if l<=1e-5:return dist(p,a)
            t=max(0,min(1,((p["x"]-a["x"])*dx+(p["y"]-a["y"])*dy)/l))
            return math.hypot(p["x"]-(a["x"]+t*dx),p["y"]-(a["y"]+t*dy))
        def geometry(slot,s):
            v=s["abilityAim"];assert v and v["valid"]
            if slot=="Q":assert v["beamEnd"] and abs(dist(s["player"]["position"],v["beamEnd"])-720)<1e-6
            units=[{**e,"kind":"hero"} for e in s["aiTactics"] if e["team"]=="ember" and e["alive"]]+[{**e,"kind":"creep"} for e in s["creepTactics"] if e["team"]=="ember" and e["alive"]]
            full=[e for e in units if (segment(e["position"],s["player"]["position"],v["beamEnd"]) if slot=="Q" else dist(e["position"],v["position"]))<=v["radius"]+e["radius"]+1e-7]
            seen=[e for e in full if visible(e["position"])]
            return full,seen
        def check_cue(seen):
            counts=[sum(e["kind"]==k for e in seen) for k in ("hero","creep")]
            if True:
                expect(cue).to_be_visible();expect(cue).to_have_attribute("data-hero-count",str(counts[0]));expect(cue).to_have_attribute("data-creep-count",str(counts[1]))
                expect(cue).to_contain_text("当前画面");expect(cue).to_contain_text(f"{counts[0]}英雄");expect(cue).to_contain_text(f"{counts[1]}小兵")
                b=cue.bounding_box();assert b and b["x"]>=0 and b["x"]+b["width"]<=w+1 and b["y"]>=0 and b["y"]+b["height"]<=h
                assert cue.evaluate("e=>getComputedStyle(e).pointerEvents==='none'&&e.scrollWidth<=e.clientWidth+1")
                for e in [mm,page.get_by_test_id("pause-toggle"),page.get_by_test_id("recenter-hero"),*[page.get_by_test_id("ability-"+k) for k in "QWER"]]:
                    bb=e.bounding_box();assert bb
                    assert not(min(b["x"]+b["width"],bb["x"]+bb["width"])-max(b["x"],bb["x"])>1 and min(b["y"]+b["height"],bb["y"]+bb["height"])-max(b["y"],bb["y"])>1),(b,bb)
            return counts
        def scans():return snap().get("instantAimScans",0)
        def marker_audit(seen):
            old_scans=scans();page.wait_for_timeout(140);paths=page.evaluate("window.r116paths")
            if not baseline:assert scans()==old_scans,(scans(),old_scans,seen)
            positions=[]
            for e in seen:
                xy=screen((e["position"]["x"],e["position"]["y"]));b=canvas.bounding_box();positions.append({"id":e["id"],"x":xy[0]-b["x"],"y":xy[1]-b["y"],"radius":e["radius"]+7})
            if baseline:assert not paths,paths
            else:
                assert len(paths)==len(positions),(paths,positions)
                remaining=list(paths)
                for e in positions:
                    matched=next((a for a in remaining if abs((min(x[0] for x in a)+max(x[0] for x in a))/2-e["x"])<.01 and abs((min(x[1] for x in a)+max(x[1] for x in a))/2-e["y"])<.01),None)
                    assert matched and len(matched)==12,(e,paths)
                    remaining.remove(matched)
            pix=canvas.evaluate("""(cv,items)=>{const b=cv.getBoundingClientRect(),sx=cv.width/b.width,sy=cv.height/b.height,ctx=cv.getContext("2d");return items.map(e=>{let n=0,samples=0;for(const dx of [-1,1])for(const dy of [-1,1]){const x=e.x+dx*e.radius,y=e.y+dy*e.radius,l=Math.max(0,Math.floor((x-5)*sx)),t=Math.max(0,Math.floor((y-5)*sy)),r=Math.min(cv.width,Math.ceil((x+5)*sx)),bb=Math.min(cv.height,Math.ceil((y+5)*sy));if(r<=l||bb<=t)continue;const d=ctx.getImageData(l,t,r-l,bb-t).data;for(let i=0;i<d.length;i+=4){samples++;if(d[i]>170&&d[i+1]>205&&d[i+2]<175&&d[i+1]>d[i]+5)n++}}return {id:e.id,n,samples}})}""",positions)
            if not baseline and positions:assert all(e["n"]>0 for e in pix),pix
            return {"pathCount":len(paths),"pixels":pix,"ids":[e["id"] for e in positions],"stableScanCount":scans()}
        def packets(s):
            result={}
            for d in s["damagePopups"]:
                if d["direction"]=="outgoing":result[d["targetId"]]=result.get(d["targetId"],0)+d["packets"]
            return result
        tick(30);assert mm.bounding_box()["width"]==204
        page.mouse.click(*mapxy((1460,1160),True),button="right");page.wait_for_timeout(120)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6,d
        tick(255);page.get_by_test_id("hold-position").tap();ev=tick(294);assert scans()==0;own=next(r["id"] for t in snap()["scoreboard"] for r in t["rows"] if r["isPlayer"]);assert any(e["type"]=="attack" and e["sourceId"]==own for e in ev)
        page.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(150)
        # Existing aim validity does not turn an out-of-range click into
        # a coverage claim, and an actual cancellation removes any cue.
        q=page.get_by_test_id("ability-Q");q.tap();pan((2570,345));hover((2570,345));assert snap()["abilityAim"] and not snap()["abilityAim"]["valid"];expect(cue).to_have_count(0);marker_audit([]);invalid_scans=scans()
        q.tap();expect(banner).to_have_count(0);expect(cue).to_have_count(0);marker_audit([]);assert scans()==invalid_scans
        # True modal activation while a legal Q is armed must clear the cue.
        q.tap();pan((1726,989));hover((1726,989));mb=snap();_,ms=geometry("Q",mb);check_cue(ms);marker_audit(ms)
        page.get_by_role("button",name="打开操作说明",exact=True).tap();dialog=page.get_by_role("dialog",name="战场操作");expect(dialog).to_be_visible();expect(cue).to_have_count(0);marker_audit([])
        modal_scans=scans();page.wait_for_timeout(160);assert scans()==modal_scans
        dialog.get_by_role("button",name="返回游戏 Esc").tap();expect(dialog).to_have_count(0)
        qb=q.bounding_box();page.mouse.move(qb["x"]+qb["width"]/2,qb["y"]+qb["height"]/2);page.wait_for_timeout(160);marker_audit([])
        if banner.count():q.tap();expect(banner).to_have_count(0);marker_audit([])
        assert snap()["player"]==mb["player"] and snap()["order"]==mb["order"] and snap()["tick"]==mb["tick"]
        reports=[]
        for slot,name,cost in [("Q","贯风箭",55),("W","箭雨",85)]:
            button=page.get_by_test_id("ability-"+slot);button.tap();expect(banner).to_contain_text(name)
            if slot=="W":
                # A valid empty area behind our hero, fixed along own-base
                # direction; native geometry, not projected damage.
                s=snap();p=s["player"]["position"];dx=245-p["x"];dy=1970-p["y"];length=math.hypot(dx,dy);empty=(p["x"]+dx/length*500,p["y"]+dy/length*500)
                pan(empty);hover(empty);full0,seen0=geometry(slot,snap());assert not full0 and not seen0,(full0,empty);check_cue([]);marker_audit([])
            point=(1726,989)
            if offscreen_aim and slot=="Q":
                p=snap()["player"]["position"];dx=point[0]-p["x"];dy=point[1]-p["y"];length=math.hypot(dx,dy)
                point=(p["x"]+dx/length*80,p["y"]+dy/length*80);pan((p["x"],p["y"]))
            else:
                if slot=="W" and edge_aim:
                    enemy=next(e for e in snap()["aiTactics"] if e["id"]=="hero-ember-3-8" and e["alive"])
                    # Fixed same route, choose one actual body-edge interval;
                    # target centre is outside 190 but collision circle overlaps.
                    pos=enemy["position"];point=(pos["x"],pos["y"]+190+enemy["radius"]/2)
                pan(point)
            xy=hover(point);before=snap();full,seen=geometry(slot,before)
            assert full and (seen or offscreen_aim),(slot,full,seen,before["player"]["position"])
            if offscreen_aim and slot=="Q":assert len(full)>len(seen),(full,seen,before["camera"])
            counts=check_cue(seen);markers=marker_audit(seen)
            v=before["abilityAim"];boundary=[e["id"] for e in full if (segment(e["position"],before["player"]["position"],v["beamEnd"]) if slot=="Q" else dist(e["position"],v["position"]))>v["radius"]+1e-7]
            assert any(e["id"]=="hero-ember-3-8" for e in full),(slot,full)
            if tick_check and slot=="Q":
                old_scans=scans();tick(before["tick"]+1);live=snap();full2,seen2=geometry(slot,live);counts2=check_cue(seen2);m2=marker_audit(seen2)
                if not baseline:assert scans()==old_scans+1,(old_scans,scans())
                liveScans=scans();button.tap();expect(banner).to_have_count(0);marker_audit([]);assert scans()==liveScans and snap()["player"]==live["player"] and snap()["order"]==live["order"]
                return {"viewport":[w,h],"baseline":baseline,"tickCheck":True,"oldTick":before["tick"],"newTick":live["tick"],"scanDelta":liveScans-old_scans,"actualVisible":m2["ids"],"unitCount":live["heroes"]+live["creeps"],"marker":m2}
            if slot=="W" and edge_aim:
                assert "hero-ember-3-8" in boundary and any(e["id"]=="hero-ember-3-8" for e in seen),(point,v,boundary,seen)
                edge=next(e for e in seen if e["id"]=="hero-ember-3-8");gap=dist(edge["position"],v["position"])-v["radius"];assert 0<gap<edge["radius"],gap
                # Actual RAF baseline while current aim changes by genuine mouse
                # input, paused to avoid comparing a different native world.
                # Preserve observer but disable its work while sampling.
                scan_before=scans();page.evaluate("""()=>{window.r116Suspend();window.r116Perf=null;let prev=null,ds=[];function f(t){if(prev!==null)ds.push(t-prev);prev=t;if(ds.length>=90){let z=ds.slice().sort((a,b)=>a-b);window.r116Perf={p50:z[45],p95:z[85],max:z[z.length-1],over33:ds.filter(v=>v>34).length,count:ds.length};return;}requestAnimationFrame(f)}requestAnimationFrame(f)}""")
                for i in range(45):page.mouse.move(xy[0]+(-1 if i%2 else 1)*10,xy[1]);page.wait_for_timeout(20)
                page.wait_for_function("window.r116Perf!==null",timeout=12000);perf=page.evaluate("()=>{window.r116Resume();return window.r116Perf}");scan_after=scans()
                if not baseline:assert 1<=scan_after-scan_before<=45 and perf["p95"]<=20 and perf["over33"]<=1,(scan_before,scan_after,perf)
                perf["movingScanDelta"]=scan_after-scan_before
                page.mouse.move(*xy);page.wait_for_timeout(160)
                assert snap()["tick"]==before["tick"] and snap()["player"]==before["player"] and snap()["order"]==before["order"]
                v=snap()["abilityAim"];full2,seen2=geometry(slot,snap());assert {e["id"] for e in full2}=={e["id"] for e in full} and {e["id"] for e in seen2}=={e["id"] for e in seen}
                markers=marker_audit(seen2)
                if not baseline:assert 0<=scans()-scan_after<=1,(scans(),scan_after)
            else:gap=None;perf=None
            before_packets=packets(before);page.mouse.click(*xy);page.wait_for_timeout(190);after=snap();expect(banner).to_have_count(0);expect(cue).to_have_count(0);expect(button).to_be_disabled();marker_audit([]);done_scans=scans();page.wait_for_timeout(140);assert scans()==done_scans
            assert abs(before["player"]["mana"]-after["player"]["mana"]-cost)<1e-7 and before["tick"]==after["tick"] and before["order"]==after["order"]
            after_packets=packets(after);actual={k for k,v in after_packets.items() if v>before_packets.get(k,0)};expected={e["id"] for e in full}
            assert actual==expected,(slot,actual,expected,before_packets,after_packets)
            reports.append({"slot":slot,"visibleHeroes":counts[0],"visibleCreeps":counts[1],"actualHitIds":sorted(actual),"visibleTargetIds":sorted(e["id"] for e in seen),"collisionEdgeTargets":boundary,"markers":markers,"edgeGap":gap,"realRaf":perf,"fullActualCount":len(actual),"visibleCount":sum(counts),"manaCost":cost,"sameTick":after["tick"],"unitCount":before["heroes"]+before["creeps"],"cumulativeScans":scans()})
        assert not errors,errors
        return {"viewport":[w,h],"baseline":baseline,"offscreenAim":offscreen_aim,"edgeAim":edge_aim,"actualGeometryAndDamageEqual":True,"currentVisibleCue":True,"invalidSuppressed":True,"validEmptyW":True,"instantSkills":reports,"pageErrors":errors}
    finally:page.close()

def delayed(browser,url):
    page=browser.new_page(viewport={"width":390,"height":844},has_touch=True);page.add_init_script(INIT)
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-arcanist").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.get_by_test_id("recenter-hero").tap();s=page.evaluate("window.__TRILANE_TEST__.snapshot()");c=s["camera"];p=s["player"]["position"];r=page.get_by_test_id("battle-canvas").bounding_box();xy=(r["x"]+r["width"]/2+p["x"]+70-c["x"],r["y"]+r["height"]/2+p["y"]-30-c["y"])
        assert page.get_by_test_id("battle-canvas").evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy)
        for slot in ("R","E"):
            button=page.get_by_test_id("ability-"+slot);button.tap();page.mouse.move(*xy);page.wait_for_timeout(160);s=page.evaluate("window.__TRILANE_TEST__.snapshot()");assert s["abilityAim"] and s["abilityAim"]["valid"];expect(page.get_by_test_id("instant-ability-coverage")).to_have_count(0);assert not page.evaluate("window.r116paths")
            button.tap();expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        return {"delayedMeteorAndBlinkNeverShowCoverage":True}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline,smooth=a.smooth),ensure_ascii=False),flush=True)
            print(json.dumps(scenario(b,a.url,390,844,a.baseline,True,a.smooth),ensure_ascii=False),flush=True)
            print(json.dumps(delayed(b,a.url)),flush=True)
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline,smooth=a.smooth,edge_aim=True),ensure_ascii=False),flush=True)
            print(json.dumps(scenario(b,a.url,390,844,a.baseline,smooth=a.smooth,tick_check=True),ensure_ascii=False),flush=True)

        finally:b.close()
if __name__=="__main__":main()
