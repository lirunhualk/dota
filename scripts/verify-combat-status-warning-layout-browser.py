"""Real native simultaneous slow/shield/move-rate effects and tower warning geometry."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

SIZES=[(320,720),(320,500),(360,640),(390,844),(600,650),(684,650),(1024,768),(1368,912)]
def scenario(browser,url,size,smooth,baseline,prelock):
    w,h=size
    ctx=browser.new_context(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def loc(i):return p.get_by_test_id(i)
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def tick(n):
        old=snap()["tick"];assert old<=n
        ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
        p.wait_for_timeout(140);assert snap()["tick"]==n
        return ev
    def mapxy(x,y):
        b=loc("minimap").bounding_box();return (b["x"]+math.floor(x/3200*b["width"]+.5),b["y"]+math.floor(y/2200*b["height"]+.5))
    def same(a,b):
        assert all(a[k]==b[k] for k in ["tick","time","player","order","timeScale"]),[k for k in ["tick","time","player","order","timeScale"] if a[k]!=b[k]]
    def geometry(phase):
        p.wait_for_timeout(150)
        g=p.evaluate("""()=>{const strip=document.querySelector('.player-effects'),warning=document.querySelector('.tower-threat-alert'),canvas=document.querySelector('[data-testid=battle-canvas]'),map=document.querySelector('[data-testid=minimap]');
          const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}};
          const overlap=(a,b)=>a&&b?Math.max(0,Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y)):0;
          const texts=e=>{const walk=document.createTreeWalker(e,NodeFilter.SHOW_TEXT),rs=[];while(walk.nextNode()){if(!walk.currentNode.textContent.trim())continue;const r=document.createRange();r.selectNodeContents(walk.currentNode);rs.push(...Array.from(r.getClientRects(),r=>({x:r.x,y:r.y,width:r.width,height:r.height})));}return rs};
          const wr=warning?rect(warning):null,wt=warning?texts(warning):[],mr=rect(map);
          const viewport={x:0,y:0,width:innerWidth,height:innerHeight};
          const buttons=Array.from(document.querySelectorAll('.quick-controls button,.ability-row button,.command-hint button,.shop-button')).filter(e=>{const r=rect(e);return r.width>0&&r.height>0}).map(e=>({id:e.dataset.testid||e.textContent,rect:rect(e),hit:e.contains(document.elementFromPoint(e.getBoundingClientRect().x+e.getBoundingClientRect().width/2,e.getBoundingClientRect().y+e.getBoundingClientRect().height/2))}));
          const chips=Array.from(strip.querySelectorAll('.player-effect')).map(e=>{const r=rect(e),t=texts(e);return {id:e.dataset.testid,text:e.textContent,rect:r,font:getComputedStyle(e).fontSize,warningOverlap:overlap(r,wr),chipTextWarning:t.reduce((s,v)=>s+overlap(v,wr),0),warningTextOverlap:wt.reduce((s,v)=>s+overlap(v,r),0),mapOverlap:overlap(r,mr),buttonOverlap:buttons.reduce((s,v)=>s+overlap(v.rect,r),0),outside:r.width*r.height-overlap(r,viewport),textOutside:t.reduce((s,v)=>s+v.width*v.height-overlap(v,r),0),hit:document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===canvas,pointer:getComputedStyle(e).pointerEvents}});
          return {strip:rect(strip),stripLeft:getComputedStyle(strip).left,map:mr,warning:wr,warningText:warning?.textContent??null,warningZ:warning?getComputedStyle(warning).zIndex:null,chips,buttons}
        }""")
        s=snap()
        print(json.dumps({"R94_GEOMETRY":True,"phase":phase,"viewport":[w,h],"smooth":smooth,"baseline":baseline,"tick":s["tick"],"nativeStatuses":s["player"]["statuses"],"playerPosition":s["player"]["position"],"geometry":g},ensure_ascii=False),flush=True)
        assert all(chip["pointer"]=="none" for chip in g["chips"])
        assert all(b["hit"] for b in g["buttons"]),g["buttons"]
        speed=s["player"]["stats"]["moveSpeed"]
        for effect in s["player"]["statuses"]:
            if effect["type"]=="slow":speed*=max(.35,1-effect["magnitude"])
            elif effect["type"]=="move-speed":speed*=1+effect["magnitude"]
        for chip in g["chips"]:
            kind=chip["id"].removeprefix("player-effect-")
            effects=[z for z in s["player"]["statuses"] if z["type"]==kind and z["remaining"]>0 and z["magnitude"]>0]
            assert effects,(chip,s["player"]["statuses"])
            seconds=max(1,math.ceil(max(e["remaining"] for e in effects)*10-1e-8))/10
            assert f"{seconds:.1f}s" in chip["text"],(chip,effects)
            if kind=="shield":
                magnitude=sum(e["magnitude"] for e in effects)
                amount="<0.1" if magnitude<.1 else str(math.floor(magnitude*10+.5)/10).removesuffix(".0")
                assert "护盾 "+amount in chip["text"],(chip,amount)
            elif kind in ("slow","move-speed"):
                assert f"移速 {speed:.1f}/s" in chip["text"],(chip,speed)
            assert all(chip[k]<1 for k in ["mapOverlap","buttonOverlap","outside","textOutside"]),chip
            assert chip["hit"],chip
            exposed=baseline and not prelock and phase=="actual-tower-lock-then-shield" and w<=390 and chip["id"]=="player-effect-slow"
            if exposed:assert chip["warningOverlap"]>200 and chip["chipTextWarning"]>50,chip
            else:assert all(chip[k]<1 for k in ["warningOverlap","chipTextWarning","warningTextOverlap"]),chip
        if phase=="actual-tower-lock-then-shield":
            assert g["warningText"]=="敌塔已锁定你 · 注意撤退" and len(g["chips"])==3
            if w<=600:assert abs(g["warning"]["y"]+g["warning"]["height"]-(h-180))<.2,g["warning"]
            if not baseline and w<=440:
                assert g["strip"]["x"]>=g["map"]["x"]+g["map"]["width"]+3 and len({round(c["rect"]["y"],1) for c in g["chips"]})==2,g
                assert all(c["font"]=="8px" for c in g["chips"])

        if w<=440:
            expected_left="14px" if not baseline and not prelock and phase=="actual-tower-lock-then-shield" else "110px"
            assert g["stripLeft"]==expected_left,g["stripLeft"]
        return g
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:loc("display-quality-menu").tap();expect(loc("display-quality-menu")).to_have_attribute("aria-pressed","true")
        loc("hero-guardian").tap();loc("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        assert p.evaluate("document.pointerLockElement===null")
        loc("pause-toggle").tap();expect(loc("pause-toggle")).to_contain_text("继续")
        assert snap()["seed"]==20260728 and snap()["timeScale"]==.5
        # R70's exact natural, already verified hostile slow fixture.
        tick(30);assert loc("minimap").bounding_box()["width"]==204
        p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(140)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        tick(255);loc("hold-position").tap();assert snap()["order"]["type"]=="hold"
        tick(264);before=snap();slow=next(z for z in before["player"]["statuses"] if z["type"]=="slow")
        assert slow["magnitude"]==.3 and slow["remaining"]>2.9
        if prelock:loc("ability-W").tap()
        loc("ability-E").tap();cast=snap()
        assert abs(before["player"]["mana"]-cast["player"]["mana"]-(145 if prelock else 70))<1e-7
        statuses={x["type"]:x for x in cast["player"]["statuses"]}
        assert statuses["move-speed"]["remaining"]==4 and statuses["slow"]["remaining"]>2.9
        assert (statuses["shield"]["remaining"]==5 if prelock else "shield" not in statuses)
        for k in (["shield","move-speed","slow"] if prelock else ["move-speed","slow"]):expect(loc("player-effect-"+k)).to_be_visible()
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180);same(cast,snap())
        stackgeo=geometry("actual-stacked-three" if prelock else "actual-slow-speed-before-lock")
        p.set_viewport_size({"width":1368,"height":912});p.wait_for_timeout(180);same(cast,snap())
        # Same fixed actual map input toward enemy mid outer tower while all
        # three statuses naturally expire; do not inject a status or tower lock.
        p.mouse.click(*mapxy(2080,815),button="right");p.wait_for_timeout(130)
        s=snap();assert s["order"]["type"]=="move"
        found=None
        for _ in range(150):
            s=p.evaluate("()=>{window.__TRILANE_TEST__.advanceSeconds(1/30);return window.__TRILANE_TEST__.snapshot(true)}")
            assert s["player"]["alive"]
            own=next(r["id"] for t in s["scoreboard"] for r in t["rows"] if r["isPlayer"])
            if any(t["team"]=="ember" and t["alive"] and t["targetId"]==own for t in s["towerTactics"]):
                found=s;break
        assert found and {"slow","move-speed"}.issubset({q["type"] for q in found["player"]["statuses"]}),("no fixed actual combined exposure",found,s["player"]["statuses"])
        p.wait_for_timeout(180);expect(loc("tower-threat-alert")).to_contain_text("敌塔已锁定你")
        loc("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        # Actual defensive W after observing the first native tower lock,
        # instead of the earlier pre-lock shield that was depleted by damage.
        pre=snap()
        if not prelock:
            assert loc("ability-W").is_enabled(),"native W no longer available"
            loc("ability-W").tap();frozen=snap()
            assert frozen["tick"]==found["tick"] and abs(pre["player"]["mana"]-frozen["player"]["mana"]-75)<1e-7
            status={q["type"]:q for q in frozen["player"]["statuses"]}
            assert {"slow","move-speed","shield"}.issubset(status) and status["shield"]["remaining"]==5,status
            for k in ["shield","move-speed","slow"]:expect(loc("player-effect-"+k)).to_be_visible()
        else:
            frozen=pre
            assert frozen["tick"]==found["tick"] and {q["type"] for q in frozen["player"]["statuses"]}=={"slow","move-speed"},frozen["player"]["statuses"]

        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180);same(frozen,snap())
        expect(loc("tower-threat-alert")).to_contain_text("敌塔已锁定你")
        towerg=geometry("actual-tower-lock-buffs" if prelock else "actual-tower-lock-then-shield")
        p.wait_for_timeout(250);same(frozen,snap())
        assert not errors,errors
        print(json.dumps({"R94_RESULT":True,"viewport":size,"smooth":smooth,"baseline":baseline,"prelockShield":prelock,"stage1":stackgeo,"stage2":towerg,"actualTowerTick":frozen["tick"],"statusesAtTower":[q["type"] for q in frozen["player"]["statuses"]],"actualCost":145,"errors":errors},ensure_ascii=False),flush=True)
    finally:ctx.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--prelock-shield",action="store_true");p.add_argument("--quality",choices=["crisp","smooth","both"],default="both");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for smooth in ([False,True] if a.quality=="both" else [a.quality=="smooth"]):
                for size in SIZES:scenario(b,a.url,size,smooth,a.baseline,a.prelock_shield)
        finally:b.close()
