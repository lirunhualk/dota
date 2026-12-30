"""Native direct attack identity remains distinct from transient inspected enemy."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert page.evaluate("document.pointerLockElement===null")
        page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");panel=page.get_by_test_id("target-inspection");locked=page.get_by_test_id("locked-attack-context");a=page.get_by_test_id("attack-move-toggle");m=page.get_by_test_id("move-target-toggle");stop=page.get_by_test_id("stop-command");hold=page.get_by_test_id("hold-position")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            e=page.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n;page.wait_for_timeout(100);return e
        def dist(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
        def mapxy(p,integer=False):
            b=mm.bounding_box();assert b
            x=p[0]/3200*b["width"];y=p[1]/2200*b["height"]
            if integer:x=math.floor(x+.5);y=math.floor(y+.5)
            return (b["x"]+x,b["y"]+y)
        def pan(p):
            xy=mapxy(p);assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy);page.mouse.click(*xy);page.wait_for_timeout(170)
        def hover(p):
            s=snap();b=canvas.bounding_box();xy=(b["x"]+b["width"]/2+p[0]-s["camera"]["x"],b["y"]+b["height"]/2+p[1]-s["camera"]["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,s["camera"]);page.mouse.move(*xy);page.wait_for_timeout(160);return xy
        def inspect(id):
            expect(panel).to_have_attribute("data-target-id",id);expect(panel).to_have_attribute("data-source","hover")
        def same_order(old):
            s=snap();assert s["order"]==old["order"] and s["player"]==old["player"] and s["tick"]==old["tick"]
        def context(id,name,status=None):
            if baseline:
                expect(locked).to_have_count(0)
                expect(panel).not_to_contain_text("普攻锁定")
            else:
                expect(locked).to_be_visible();expect(locked).to_have_attribute("data-locked-id",id);expect(locked).to_contain_text(name)
                if status:expect(locked).to_have_attribute("data-status",status)
                box=locked.bounding_box();assert box and box["x"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]>=0 and box["y"]+box["height"]<=h
                assert locked.evaluate("e=>getComputedStyle(e).pointerEvents==='none'&&e.scrollWidth<=e.clientWidth+1")
                assert panel.evaluate("e=>getComputedStyle(e).pointerEvents")== "none"
                label=locked.locator(".locked-attack-name");assert label.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                if status=="approach":expect(locked).to_contain_text("接近")
                for control in [mm,page.get_by_test_id("pause-toggle"),page.get_by_test_id("speed-toggle"),page.get_by_test_id("recenter-hero"),*[page.get_by_test_id("ability-"+k) for k in "QWER"],a,m,stop,hold]:
                    b=control.bounding_box();assert b
                    assert not (min(box["x"]+box["width"],b["x"]+b["width"])-max(box["x"],b["x"])>1 and min(box["y"]+box["height"],b["y"]+b["height"])-max(box["y"],b["y"])>1),(box,b)
        def tower(p):
            return next(x for x in snap()["towerTactics"] if x["team"]=="ember" and x["position"]=={"x":p[0],"y":p[1]})
        # Known original direct target from R31 and another independently
        # inspectable enemy tower from R36. Native actual attack pursuit.
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(150)
        p1=(2080,815);p2=(2570,345);t1=tower(p1);t2=tower(p2);assert t1["id"]!=t2["id"]
        pan(p1);xy=hover(p1);page.mouse.click(*xy,button="right");page.wait_for_timeout(130)
        original=snap();assert original["order"]=={"type":"attack","targetId":t1["id"]};assert dist(original["player"]["position"],t1["position"])>700
        inspect(t1["id"]);context(t1["id"],"中路外塔","approach")
        pan(p2);hover(p2);inspect(t2["id"]);context(t1["id"],"中路外塔","approach");same_order(original)
        expect(panel.locator(".inspection-heading b")).to_have_text("上路内塔")
        # A real replacement order updates lock, not a stale previous target.
        xy=hover(p2);page.mouse.click(*xy,button="right");page.wait_for_timeout(130);s=snap();assert s["order"]=={"type":"attack","targetId":t2["id"]}
        context(t2["id"],"上路内塔","approach")
        m.tap();expect(panel).to_have_count(0);expect(locked).to_have_count(0);m.tap();assert snap()["order"]==s["order"]
        pan(p1);hover(p1);inspect(t1["id"]);context(t2["id"],"上路内塔","approach")
        stop.tap();assert snap()["order"]=={"type":"idle"};expect(locked).to_have_count(0)
        # Same natural R47 encounter route; preserve native input geometry.
        page.set_viewport_size({"width":1368,"height":912});page.wait_for_timeout(140);tick(30)
        page.mouse.click(*mapxy((1460,1160),True),button="right");page.wait_for_timeout(100)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6,d
        tick(255);hold.tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        own=next(r["id"] for t in snap()["scoreboard"] for r in t["rows"] if r["isPlayer"])
        ev=tick(294);assert any(e["type"]=="attack" and e["sourceId"]==own for e in ev);expect(locked).to_have_count(0)
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(140);pan((1726,989));xy=hover((1726,989));a.tap();page.touchscreen.tap(*xy);page.wait_for_timeout(150)
        direct=snap();victim=next(x for x in direct["aiTactics"] if x["id"]=="hero-ember-3-8")
        assert direct["order"]=={"type":"attack","targetId":victim["id"]} and victim["alive"]
        name=next(r["name"] for t in direct["scoreboard"] for r in t["rows"] if r["id"]==victim["id"])
        pan(p2);hover(p2);inspect(t2["id"]);context(victim["id"],name)
        shot=None
        for _ in range(45):
            events=tick(snap()["tick"]+1);shot=next((e for e in events if e["type"]=="attack" and e["sourceId"]==own and e["targetId"]==victim["id"]),None)
            if shot:break
        assert shot, "actual native attack did not settle on locked hero in frozen encounter"
        after=snap();assert after["order"]["targetId"]==victim["id"] and after["player"]["alive"];inspect(t2["id"]);context(victim["id"],name)
        if not baseline and dist(after["player"]["position"],next(x for x in after["aiTactics"] if x["id"]==victim["id"])["position"])<=after["player"]["stats"]["attackRange"]+25+victim["radius"] and not any(x["type"]=="stun" for x in after["player"]["statuses"]):
            expect(locked).to_have_attribute("data-status","cooldown")
        # Observe real native attack order ending (target/player death) on the
        # fixed route. No forced damage, no world-state injection.
        reason=None
        for _ in range(60):
            s=snap()
            if not s["player"]["alive"]:reason="player-death";break
            vic=next(x for x in s["aiTactics"] if x["id"]==victim["id"])
            if not vic["alive"]:reason="target-death";break
            if s["order"].get("targetId")!=victim["id"]:reason="native-order-ended";break
            tick(s["tick"]+30)
        assert reason, "fixed natural attack did not end within 60 game seconds"
        expect(locked).to_have_count(0);assert not errors,errors
        return {"viewport":[w,h],"baseline":baseline,"realFirstTarget":t1["id"],"realOtherHover":t2["id"],"sameHoverLockedShown":not baseline,"differentHoverLockedShown":not baseline,"directTowerRetarget":True,"panOrderPreserved":True,"nativeHeroTarget":victim["id"],"nativeHeroName":name,"actualShotTick":shot["tick"],"actualAttackEnded":reason,"clearedAfterNativeEnd":True,"noPageErrors":True}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
