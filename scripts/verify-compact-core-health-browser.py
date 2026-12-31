"""Real exact natural core HP loss with compact topbar visibility and input."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912),(1024,768),(390,844),(320,720)]
MAX_HP=6500
FIXTURE_TICK=26029
FIXTURE_HP={"verdant":6340.110025252542,"ember":4391.5423863640735}

def scenario(browser,url,size,smooth,baseline):
    w,h=size
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        print(json.dumps({"R88_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline}),flush=True)
        page.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            page.get_by_test_id("display-quality-menu").tap()
            expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n,(old,n)
            # Use the real native engine, not a patched or synthetic game state.
            events=page.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n,(n,snap()["tick"]);page.wait_for_timeout(160)
            return events
        assert snap()["seed"]==20260728 and snap()["timeScale"]==.5
        assert page.evaluate("document.pointerLockElement===null")
        tick(30)
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(200)
        # Resize-only stale cursor edge pressure is a separately tracked parent
        # defect. For the HP comparison, use a real in-canvas pointer movement.
        point=(math.floor(w*.45),math.floor(h*.45))
        assert page.get_by_test_id("battle-canvas").evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",point)
        page.mouse.move(*point)
        page.wait_for_function("([x,y])=>{const c=window.__TRILANE_TEST__.snapshot().cursor;return !!c&&Math.abs(c.x-x)<2&&Math.abs(c.y-y)<2}",arg=point,timeout=4000)
        page.wait_for_timeout(200)
        stable=snap()["camera"];page.wait_for_timeout(250);assert snap()["camera"]==stable,(stable,snap()["camera"])
        canvas=page.get_by_test_id("battle-canvas")
        assert canvas.evaluate("(e,s)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*s))<=1",1.35 if smooth else 1)
        bar=page.locator(".topbar");clock=page.get_by_test_id("scoreboard-toggle")
        refs={team:page.get_by_test_id("core-objective-"+team) for team in ("verdant","ember")}
        def inside(inner,outer):
            return inner["x"]>=outer["x"]-1 and inner["y"]>=outer["y"]-1 and inner["x"]+inner["width"]<=outer["x"]+outer["width"]+1 and inner["y"]+inner["height"]<=outer["y"]+outer["height"]+1
        def overlaps(a,b):
            return min(a["x"]+a["width"],b["x"]+b["width"])-max(a["x"],b["x"])>1 and min(a["y"]+a["height"],b["y"]+b["height"])-max(a["y"],b["y"])>1
        def observe(expected):
            state=snap();assert state["timeScale"]==.5
            top=bar.bounding_box();cb=clock.bounding_box();assert top and cb
            assert inside(top,{"x":0,"y":0,"width":w,"height":h}) and inside(cb,top),(top,cb,w,h)
            quick=page.locator(".quick-controls button");assert quick.count()==6
            quick_boxes=[quick.nth(i).bounding_box() for i in range(quick.count())]
            assert all(b and inside(b,{"x":0,"y":0,"width":w,"height":h}) and not overlaps(cb,b) for b in quick_boxes),(cb,quick_boxes)
            for i in range(quick.count()):
                assert quick.nth(i).evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}")
            assert clock.evaluate("e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1")
            all_ui=[]
            for team,ref in refs.items():
                c=next(c for c in state["coreTactics"] if c["team"]==team)
                assert abs(c["health"]-expected[team])<1e-6 and c["alive"]
                expect(ref).to_be_visible();expect(ref).to_have_attribute("data-status","shielded" if c["shielded"] else "exposed")
                meter=ref.locator(".core-meter");label=ref.locator(".core-objective-label")
                expect(label).to_be_visible()
                assert label.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                ratio=100*c["health"]/MAX_HP
                actual=float(meter.locator("span").evaluate("e=>parseFloat(e.style.width)"))
                assert abs(actual-round(ratio,4))<1e-7,(actual,ratio)  # Chromium CSSOM serializes percent to 4 decimals
                data=meter.evaluate("e=>({display:getComputedStyle(e).display,height:e.getBoundingClientRect().height,width:e.getBoundingClientRect().width})")
                visible=meter.is_visible()
                assert visible==(not baseline or w>600),(team,data,baseline,w)
                rb=ref.bounding_box();lb=label.bounding_box();assert rb and lb and inside(rb,top) and not overlaps(rb,cb),(rb,top,cb)
                score=page.locator(".team-score."+team+" strong").bounding_box();assert score and not overlaps(rb,score),(rb,score)
                assert all(not overlaps(rb,b) and not overlaps(score,b) for b in quick_boxes),(rb,score,quick_boxes)
                if visible:
                    mb=meter.bounding_box();assert mb and data["height"]>=3 and data["width"]>=30 and inside(mb,rb) and not overlaps(mb,lb),(team,mb,rb,lb)
                    inner=meter.locator("span").bounding_box();assert inner and abs(inner["width"]/mb["width"]*100-ratio)<2.0,(inner,mb,ratio)
                else:
                    assert data["display"]=="none" and data["width"]==0
                all_ui.append({"team":team,"health":c["health"],"shielded":c["shielded"],"ratio":ratio,"visible":visible,"geometry":data,"objectiveBox":rb,"scoreBox":score})
            assert not overlaps(all_ui[0]["objectiveBox"],all_ui[1]["objectiveBox"])
            assert clock.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}")
            return all_ui
        initial=observe({"verdant":MAX_HP,"ember":MAX_HP})
        # Fixed native fixture: same seed, both exposed, actual opposing core
        # reduced below 70% by settled damage. No player command/state injection.
        events=tick(FIXTURE_TICK)
        assert snap()["status"]=="playing" and snap()["order"]=={"type":"idle"}
        assert any(e["type"]=="damage" and e["targetId"]=="core-ember-24" and e["tick"]==FIXTURE_TICK and e["amount"]>0 for e in events)
        assert all(not c["shielded"] for c in snap()["coreTactics"])
        final=observe(FIXTURE_HP)
        page.wait_for_timeout(300);assert snap()["tick"]==FIXTURE_TICK
        # Actual clock button still reachable and usable at every width/quality.
        before=snap();clock.tap();dialog=page.get_by_test_id("scoreboard-dialog")
        expect(dialog).to_be_visible();expect(page.get_by_test_id("scoreboard-row")).to_have_count(10)
        page.get_by_test_id("scoreboard-close").tap();expect(dialog).to_have_count(0)
        expect(canvas).to_be_focused()
        after=snap();assert after["tick"]==before["tick"] and after["player"]==before["player"] and after["order"]==before["order"] and after["camera"]==before["camera"]
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"initial":initial,"damaged":final,"actualNativeDamageTick":FIXTURE_TICK,"actualClockTap":True,"unchangedNativeState":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for size in SIZES:print(json.dumps(scenario(b,a.url,size,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
