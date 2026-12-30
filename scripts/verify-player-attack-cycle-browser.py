"""Actual native ordinary attack cooldown, independent of hover/order."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        mm=p.get_by_test_id("minimap");hold=p.get_by_test_id("hold-position");stop=p.get_by_test_id("stop-command");a=p.get_by_test_id("attack-move-toggle");cue=p.get_by_test_id("player-attack-cycle");panel=p.get_by_test_id("target-inspection")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(100);return events
        def mapxy(x,y):
            r=mm.bounding_box();return (r["x"]+math.floor(x/3200*r["width"]+.5),r["y"]+math.floor(y/2200*r["height"]+.5))
        def check(value,label=None):
            if baseline:expect(cue).to_have_count(0);return
            expect(cue).to_be_visible();actual=float(cue.get_attribute("data-cooldown"));assert abs(actual-value)<1e-7 and abs(snap()["playerAttackCooldown"]-actual)<1e-7,(actual,value)
            if label:expect(cue).to_contain_text(label)
            else:assert cue.inner_text()==("普攻 就绪" if value<=0 else f"普攻 {math.ceil(value*10-1e-8)/10:.1f}s"),(cue.inner_text(),value)
            box=cue.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=p.viewport_size["width"]+1 and box["y"]+box["height"]<=p.viewport_size["height"]+1,box
            assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1")
            assert cue.evaluate("""e=>{const h=e.closest('.hero-status'),r=h.getBoundingClientRect(),a=e.getBoundingClientRect();return a.left>=r.left&&a.right<=r.right+1&&a.top>=r.top&&a.bottom<=r.bottom+1&&[...h.querySelectorAll('.hero-name-text,.status-bar,.stat-line,.gold-line')].every(x=>{if(!x.getClientRects().length)return true;let q=x.getBoundingClientRect();return q.top>=r.top-1&&q.bottom<=r.bottom+1&&q.right<=r.right+1&&!(Math.min(q.right,a.right)-Math.max(q.left,a.left)>1&&Math.min(q.bottom,a.bottom)-Math.max(q.top,a.top)>1)})}""")
            for loc in [a,hold,stop,mm,p.get_by_test_id("move-target-toggle"),p.get_by_test_id("shop-toggle"),*[p.get_by_test_id("ability-"+s) for s in 'QWER']]:
                r=loc.bounding_box();assert r
                assert not(min(box["x"]+box["width"],r["x"]+r["width"])-max(box["x"],r["x"])>1 and min(box["y"]+box["height"],r["y"]+r["height"])-max(box["y"],r["y"])>1),(box,r)
        check(0);tick(30);p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(120);assert snap()["order"]["type"]=="move"
        tick(255);hold.tap();assert snap()["order"]["type"]=="hold"
        own=next(r["id"] for t in snap()["scoreboard"] for r in t["rows"] if r["isPlayer"])
        first=tick(294);assert any(e["type"]=="attack" and e["sourceId"]==own for e in first)
        shot=None
        for _ in range(80):
            events=tick(snap()["tick"]+1);shot=next((e for e in events if e["type"]=="attack" and e["sourceId"]==own),None)
            if shot:break
        assert shot and shot["tick"]==327,"native ordinary attack absent or frozen route changed"
        s=snap();assert s["order"]["type"]=="hold" and s["player"]["alive"] and not any(x["type"]=="stun" for x in s["player"]["statuses"])
        assert s["inspection"] and s["inspection"]["preview"]["cooldown"]>0,s["inspection"]
        native=s["inspection"]["preview"]["cooldown"];assert abs(native-s["player"]["stats"]["attackInterval"])<1e-7,(native,s["player"])
        check(native)
        if (w,h)==(1368,912):
            for sw,sh in [(684,912),(760,768),(900,700),(1368,500),(1024,500),(390,550)]:
                p.set_viewport_size({"width":sw,"height":sh});p.wait_for_timeout(180);check(native)
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180);check(native)
        stop.tap();p.wait_for_timeout(100);assert snap()["order"]=={"type":"idle"};p.mouse.click(*mapxy(2300,560));p.mouse.move(pause.bounding_box()["x"]+2,pause.bounding_box()["y"]+2);p.wait_for_timeout(150)
        idle=snap();assert idle["inspection"] is None and idle["order"]=={"type":"idle"},idle["inspection"];expect(panel).to_have_count(0)
        check(native);p.wait_for_timeout(300);assert snap()["tick"]==idle["tick"];check(native)
        speed=p.get_by_test_id("speed-toggle")
        for val in [1,2,.5]:
            speed.tap();expect(speed).to_contain_text("×"+str(val));assert snap()["tick"]==idle["tick"];check(native)
        m=p.get_by_test_id("move-target-toggle");m.tap();p.touchscreen.tap(*mapxy(1400,1200));assert snap()["order"]["type"]=="move";check(native);stop.tap();assert snap()["order"]=={"type":"idle"};check(native)
        elapsed=6;ev=tick(idle["tick"]+elapsed);assert not any(e["type"]=="attack" and e["sourceId"]==own for e in ev)
        check(max(0,native-elapsed/30));checkValue=max(0,native-elapsed/30)
        ev=tick(idle["tick"]+math.ceil(native*30)+1);assert not any(e["type"]=="attack" and e["sourceId"]==own for e in ev)
        assert snap()["player"]["alive"];check(0)
        a.tap();expect(p.get_by_test_id("targeting-status")).to_contain_text("攻击移动");a.tap();assert snap()["order"]=={"type":"idle"}
        # Actual existing move-toward-hostile-tower input, without injecting death.
        p.set_viewport_size({"width":1368,"height":912});p.wait_for_timeout(180)
        p.mouse.click(*mapxy(2080,815),button="right");assert snap()["order"]["type"]=="move"
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180)
        def seek(kind,limit):
            return p.evaluate("""([kind,limit])=>{const t=window.__TRILANE_TEST__;for(let i=0;i<limit;i++){t.advanceSeconds(1/30,true);const s=t.snapshot();if(kind==="death"&&!s.player.alive||kind==="respawn"&&s.player.alive)return {tick:s.tick,player:s.player,cd:s.playerAttackCooldown??null};}return null}""",[kind,limit])
        death=seek("death",2400);assert death,"frozen natural encounter did not result in death"
        if not baseline:
            expect(cue).to_have_attribute("data-status","dead");check(death["cd"],"复活中")
        respawn=seek("respawn",1800);assert respawn,"native respawn absent"
        if not baseline:
            expect(cue).to_have_attribute("data-status","ready");check(0)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"smooth":smooth,"baseline":baseline,"shotTick":shot["tick"],"nativeCooldown":native,"previouslyShownWhenTargetInspected":True,"noInspectionWhenIdle":True,"readoutWhenIdle":not baseline,"partialExpected":checkValue,"ready":True,"pauseAndSpeedPreserved":True,"actualAInput":True,"deathTick":death["tick"],"respawnTick":respawn["tick"]},ensure_ascii=False),flush=True)
    finally:ctx.close()
def stunned(b,url,baseline,smooth):
    route=json.loads((Path.cwd()/"scripts"/"r35-meteor-route.json").read_text())
    ctx=b.new_context(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page()
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap()
        mm=p.get_by_test_id("minimap");box=mm.bounding_box();assert (box["width"],box["height"])==(204,142)
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def tick(n):
            old=snap()["tick"];assert old<=n;events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;return events
        for cmd in route["route"]:
            tick(cmd["tick"]);p.mouse.click(box["x"]+cmd["x"],box["y"]+cmd["y"],button="right")
            actual=snap()["order"];assert actual["type"]=="move",actual
            d=actual["destination"];expected=cmd["dest"];assert abs(d["x"]-max(24,min(3176,expected["x"])))<1e-5 and abs(d["y"]-max(24,min(2176,expected["y"])))<1e-5,(cmd,actual)
        obs=route["nativeObservation"];events=tick(obs["tick"]);cast=next(e for e in events if e["type"]=="cast" and e["tick"]==obs["tick"] and e["heroId"]==obs["event"]["heroId"] and e["slot"]=="R")
        assert cast["position"]==obs["event"]["position"] and snap()["player"]["position"]==obs["player"]["position"]
        p.set_viewport_size({"width":390,"height":844});p.wait_for_timeout(180);p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        impact=None;damage=None
        for _ in range(40):
            events=tick(snap()["tick"]+1)
            if any(e["type"]=="abilityImpact" and e["sourceId"]==cast["heroId"] and e["position"]==cast["position"] for e in events):
                impact=snap();own=next(r["id"] for t in impact["scoreboard"] for r in t["rows"] if r["isPlayer"]);damage=next(e["amount"] for e in events if e["type"]=="damage" and e["sourceId"]==cast["heroId"] and e["targetId"]==own);break
        assert impact and damage>0 and impact["player"]["alive"] and any(x["type"]=="stun" and x["remaining"]>0 for x in impact["player"]["statuses"])
        cue=p.get_by_test_id("player-attack-cycle")
        if baseline:expect(cue).to_have_count(0)
        else:
            for w,h in [(390,844),(1024,768),(1368,912)]:
                p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180);expect(cue).to_be_visible();expect(cue).to_have_attribute("data-status","stunned");expect(cue).to_contain_text("眩晕");assert snap()["tick"]==impact["tick"]
                assert abs(float(cue.get_attribute("data-cooldown"))-snap()["playerAttackCooldown"])<1e-7
        before=snap();tick(before["tick"]+math.ceil(max(x["remaining"] for x in before["player"]["statuses"] if x["type"]=="stun")*30)+1);after=snap()
        assert after["player"]["alive"] and not any(x["type"]=="stun" and x["remaining"]>0 for x in after["player"]["statuses"])
        if not baseline:expect(cue).to_have_attribute("data-status","ready")
        print(json.dumps({"actualStunTick":impact["tick"],"actualDamage":damage,"recoveredTick":after["tick"],"baseline":baseline,"smooth":smooth,"actualAllSizesStunReadout":not baseline},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,args.url,w,h,args.baseline,args.smooth)
        stunned(b,args.url,args.baseline,args.smooth)
        b.close()
