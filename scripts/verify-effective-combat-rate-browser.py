"""Real native statuses, movement and attack cadence: no state injection."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,klass,baseline,smooth):
    p=b.new_page(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-"+klass).tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        mm=p.get_by_test_id("minimap");canvas=p.get_by_test_id("battle-canvas");strip=p.get_by_test_id("player-effects")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            p.wait_for_timeout(140);assert snap()["tick"]==n
            return ev
        def mapxy(x,y):
            b=mm.bounding_box();return (b["x"]+math.floor(x/3200*b["width"]+.5),b["y"]+math.floor(y/2200*b["height"]+.5))
        def check_rate(kind,expected):
            chip=p.get_by_test_id("player-effect-"+kind);expect(chip).to_be_visible()
            attr="data-effective-attack-interval" if kind=="attack-speed" else "data-effective-move-speed"
            label=f"普攻间隔 {expected:.2f}s" if kind=="attack-speed" else f"移速 {expected:.1f}/s"
            if baseline:
                assert chip.get_attribute(attr) is None
                assert label not in chip.inner_text()
            else:
                assert abs(float(chip.get_attribute(attr))-expected)<1e-7
                expect(chip).to_contain_text(label)
                assert chip.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
            box=strip.bounding_box();assert box and box["x"]>=0 and box["x"]+box["width"]<=w+1
            assert strip.evaluate("e=>getComputedStyle(e).pointerEvents==='none'")
            for loc in [mm,*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                q=loc.bounding_box();assert q
                assert not(min(box["x"]+box["width"],q["x"]+q["width"])-max(box["x"],q["x"])>1 and min(box["y"]+box["height"],q["y"]+q["height"])-max(box["y"],q["y"])>1),(box,q)
        tick(30);assert mm.bounding_box()["width"]==204;p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(150)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        tick(255);p.get_by_test_id("hold-position").tap();assert snap()["order"]["type"]=="hold"
        if klass=="ranger":
            before=snap();p.get_by_test_id("ability-R").tap();after=snap()
            assert before["player"]["mana"]-after["player"]["mana"]==110
        tick(264);s=snap();slow=next(x for x in s["player"]["statuses"] if x["type"]=="slow")
        assert slow["magnitude"]==.3 and slow["remaining"]>2.9,(s["player"],slow)
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180)
        assert snap()["tick"]==264 and snap()["player"]==s["player"]
        check_rate("slow",s["player"]["stats"]["moveSpeed"]*.7)
        if klass=="guardian":
            before=snap();p.get_by_test_id("ability-E").tap();after=snap();effects=after["player"]["statuses"]
            boost=next(x for x in effects if x["type"]=="move-speed")
            assert boost["magnitude"]==.24 and boost["remaining"]==4 and before["player"]["mana"]>after["player"]["mana"]
            expected=after["player"]["stats"]["moveSpeed"]*.7*1.24
            check_rate("slow",expected);check_rate("move-speed",expected)
            p.wait_for_timeout(250);assert snap()["tick"]==264 and snap()["player"]==after["player"]
            # Actual movement while stacked status amounts are active.
            m=p.get_by_test_id("move-target-toggle");m.tap();p.touchscreen.tap(*mapxy(245,1970));p.wait_for_timeout(150)
            assert snap()["order"]["type"]=="move";start=snap()["player"]["position"]
            tick(294);end=snap()["player"]["position"];travel=math.hypot(end["x"]-start["x"],end["y"]-start["y"])
            assert abs(travel-expected)<1e-6,(travel,expected)
            check_rate("slow",expected);check_rate("move-speed",expected)
            tick(355);expect(p.get_by_test_id("player-effect-slow")).to_have_count(0)
            check_rate("move-speed",after["player"]["stats"]["moveSpeed"]*1.24)
            tick(385);expect(p.get_by_test_id("player-effect-move-speed")).to_have_count(0);assert snap()["player"]["alive"]
            result={"stackedMoveSpeed":expected,"trueTravelOneSecond":travel,"afterSlowExpiry":after["player"]["stats"]["moveSpeed"]*1.24,"effectsExpire":True}
        else:
            speed=next(x for x in s["player"]["statuses"] if x["type"]=="attack-speed")
            assert speed["magnitude"]==.75
            expected=max(.32,s["player"]["stats"]["attackInterval"]/1.75)
            check_rate("attack-speed",expected)
            p.wait_for_timeout(250);assert snap()["tick"]==264 and snap()["player"]==s["player"]
            own=next(r["id"] for team in s["scoreboard"] for r in team["rows"] if r["isPlayer"])
            ev=tick(351);shots=[e["tick"] for e in ev if e["type"]=="attack" and e["sourceId"]==own]
            assert shots==[294,313,332,351],shots
            assert all(0<=((b-a)/30)-expected<=1/30+1e-8 for a,b in zip(shots,shots[1:]))
            check_rate("attack-speed",expected)
            result={"attackInterval":expected,"actualShots":shots,"actualIntervals":[(b-a)/30 for a,b in zip(shots,shots[1:])],"simultaneousSlow":s["player"]["stats"]["moveSpeed"]*.7}
        assert snap()["timeScale"]==.5 and not errors,errors
        print(json.dumps({"w":w,"h":h,"hero":klass,"smooth":smooth,"baseline":baseline,"nativeRatesShown":not baseline,"pauseAndLayout":True,**result},ensure_ascii=False),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:
            for hero in ["guardian","ranger"]:scenario(b,args.url,w,h,hero,args.baseline,args.smooth)
        b.close()
