"""Actual friendly tower read-only inspection on a deterministic natural native match."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
TOWER="tower-verdant-mid-t1-13";ENEMY="hero-ember-3-8";SHOT_TICK=1424;DEATH_TICK=8729
HEALTH=2111.860465116278;MAX=2200;RANGE=430

def scenario(b,url,w,h,smooth,baseline):
    p=b.new_page(viewport={"width":1368,"height":912},device_scale_factor=2 if smooth else 1,has_touch=True)
    errors=[];p.on("pageerror",lambda e:errors.append(str(e)));touch=w==390
    try:
        print(json.dumps({"R85_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline}),flush=True)
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("friendly-tower-inspection");enemyPanel=p.get_by_test_id("target-inspection")
        q=p.get_by_test_id("ability-Q");stop=p.get_by_test_id("stop-command");banner=p.get_by_test_id("targeting-status")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            # The game uses its own actual fixed-step engine; no state patch.
            events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n,(snap()["tick"],n);p.wait_for_timeout(150);return events
        def mapxy(x,y):
            v=mm.bounding_box();return (v["x"]+math.floor(x/3200*v["width"]+.5),v["y"]+math.floor(y/2200*v["height"]+.5))
        def pan(x,y):p.mouse.click(*mapxy(x,y));p.wait_for_timeout(160)
        def xy(pos):
            v=canvas.bounding_box();cam=snap()["camera"];return (v["x"]+v["width"]/2+pos["x"]-cam["x"],v["y"]+v["height"]/2+pos["y"]-cam["y"])
        def visible(pos):return canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy(pos))
        def inspect(pos):
            assert visible(pos),(pos,xy(pos),snap()["camera"])
            if touch:p.touchscreen.tap(*xy(pos))
            else:p.mouse.move(*xy(pos))
            p.wait_for_timeout(180)
        def unchanged(before):
            after=snap();assert before["player"]==after["player"] and before["order"]==after["order"] and before["tick"]==after["tick"]
        def ally(expect_lock=True):
            before=snap();inspect(t["position"]);unchanged(before);expect(enemyPanel).to_have_count(0)
            if baseline:expect(panel).to_have_count(0)
            else:
                expect(panel).to_be_visible();expect(panel).to_have_attribute("data-tower-id",TOWER);expect(panel).to_contain_text("友方")
                expect(panel).to_contain_text("中路外塔");expect(panel).to_contain_text("2112 / 2200")
                assert abs(float(panel.get_attribute("data-health"))-HEALTH)<1e-8
                expect(panel).to_have_attribute("data-range",str(RANGE));expect(panel).to_contain_text("基础射程 430")
                expect(panel).to_contain_text("目标半径");assert panel.evaluate("e=>getComputedStyle(e).pointerEvents==='none'&&e.scrollWidth<=e.clientWidth+1")
                lock=p.get_by_test_id("friendly-tower-lock")
                if expect_lock:expect(lock).to_have_attribute("data-target-id",ENEMY);expect(lock).to_contain_text("暮弦")
                else:expect(lock).to_have_count(0)
                b=panel.bounding_box();assert b and b["x"]>=0 and b["y"]>=0 and b["x"]+b["width"]<=w+1 and b["y"]+b["height"]<=h
            return True
        assert snap()["seed"]==20260728
        events=tick(SHOT_TICK);s=snap()
        t=next(x for x in s["towerTactics"] if x["id"]==TOWER);target=next(x for x in s["aiTactics"] if x["id"]==ENEMY)
        shot=next(e for e in events if e["type"]=="attack" and e["sourceId"]==TOWER and e["targetId"]==ENEMY and e["tick"]==SHOT_TICK)
        damage=sum(e["amount"] for e in events if e["type"]=="damage" and e["targetId"]==TOWER)
        assert t["alive"] and t["team"]=="verdant" and t["attackRange"]==RANGE and t["targetId"]==ENEMY and target["alive"]
        assert abs(MAX-damage-HEALTH)<1e-8,(damage,shot)
        assert s["order"]=={"type":"idle"} and s["player"]["alive"]
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(160)
        pan((t["position"]["x"]+target["position"]["x"])/2,(t["position"]["y"]+target["position"]["y"])/2)
        assert visible(t["position"]) and visible(target["position"])
        # Visible real allied tower and actual hostile lock; ordinary touch
        # tap or hover preserves existing native player state and command.
        ally()
        # Enemy unit retains original legal inspection priority.
        before=snap();inspect(target["position"]);expect(enemyPanel).to_have_attribute("data-target-id",ENEMY);expect(panel).to_have_count(0);unchanged(before)
        p.mouse.click(*xy(target["position"]),button="right");p.wait_for_timeout(120)
        assert snap()["order"]=={"type":"attack","targetId":ENEMY}
        inspect(t["position"]);expect(enemyPanel).to_have_attribute("data-target-id",ENEMY);expect(panel).to_have_count(0)
        stop.tap();assert snap()["order"]=={"type":"idle"}
        ally()
        # No ally panel during a pending real skill or M/A command.
        q.tap();expect(banner).to_contain_text("贯风箭");p.mouse.move(*xy(t["position"]));p.wait_for_timeout(160);expect(panel).to_have_count(0);q.tap();expect(banner).to_have_count(0)
        ally()
        for testid in ["attack-move-toggle","move-target-toggle"]:
            btn=p.get_by_test_id(testid);btn.tap();expect(banner).to_be_visible();p.mouse.move(*xy(t["position"]));p.wait_for_timeout(160);expect(panel).to_have_count(0);btn.tap();expect(banner).to_have_count(0)
        # Current tower visible, actual native target outside current viewport:
        # no hidden target identity, even though native tower lock remains.
        pan(t["position"]["x"],t["position"]["y"]+h/2-160)
        assert visible(t["position"]) and not visible(target["position"]),(xy(t["position"]),xy(target["position"]),snap()["camera"])
        ally(False)
        # Hover empty ground clears same cue; no new order.
        pan(800,1000);inspect({"x":800,"y":1000});expect(panel).to_have_count(0)
        assert snap()["order"]=={"type":"idle"}
        # Return to actual tower and verify natural destruction removes cue.
        pan(t["position"]["x"],t["position"]["y"]);ally()
        events=tick(DEATH_TICK);death=next(e for e in events if e["type"]=="death" and e["entityId"]==TOWER)
        assert death["tick"]==DEATH_TICK and not next(x for x in snap()["towerTactics"] if x["id"]==TOWER)["alive"]
        expect(panel).to_have_count(0);assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"tower":TOWER,"actualShotTick":shot["tick"],"nativeHealth":MAX-damage,"nativeRange":t["attackRange"],"nativeLockedTarget":t["targetId"],"visibleNativeTarget":True,"noNewOrder":True,"enemyPriority":True,"aimClears":True,"hiddenTargetDoesNotAppear":True,"deathTick":death["tick"],"pageErrors":errors}
    finally:p.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
