"""Actual short browser window: native visible canvas and hit-test controls."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(b,url,w,h,short,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":short},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        menu=p.locator(".menu-shell");start=p.get_by_test_id("start-game")
        def hit(loc):
            return loc.evaluate("""e=>{let r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x:r.x,y:r.y,w:r.width,h:r.height,inside:r.x>=-1&&r.y>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,hit:document.elementFromPoint(x,y)?.closest('button,canvas')===e}}""")
        mb=menu.evaluate("e=>({client:e.clientHeight,scroll:e.scrollHeight,top:e.scrollTop,overflow:getComputedStyle(e).overflowY,inner:innerHeight})")
        pre=hit(start);p.mouse.move(w*.75,short*.65);p.mouse.wheel(0,850);p.wait_for_timeout(300);post=hit(start);mt=menu.evaluate("e=>e.scrollTop")
        if baseline:
            # Noncompact menu uses hidden overflow; compact already scrolls.
            if w>600:assert mb["client"]>=580 and mb["overflow"]=="hidden" and mt<2,(mb,pre,post,mt)
        else:
            assert mb["client"]==short and mb["overflow"]=="auto",(mb,pre,post,mt)
            if mb["scroll"]>mb["client"]+20:assert mt>10
            # Every control can be reached by an actual scroll. Reset to top,
            # then physically scroll until the start control is hit-testable.
            p.mouse.wheel(0,-1400);p.wait_for_timeout(180)
            for _ in range(8):
                if hit(start)["inside"] and hit(start)["hit"]:break
                p.mouse.wheel(0,130);p.wait_for_timeout(100)
            assert hit(start)["inside"] and hit(start)["hit"],hit(start)
        # Corrected compact baseline: it already uses a 480px minimum
        # battlefield height. Only the demonstrated noncompact 580px clip
        # changes; all three still get actual controls and resize coverage.
        if baseline:
            p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(160)
            if smooth:p.get_by_test_id("display-quality-menu").tap()
            p.get_by_test_id("hero-ranger").tap();start.tap()
        else:
            def scroll_to_real(loc):
                for _ in range(24):
                    box=hit(loc)
                    if box["inside"] and box["hit"]:return
                    center=box["y"]+box["h"]/2
                    p.mouse.move(w*.75,short*.65);p.mouse.wheel(0,130 if center>short/2 else -130);p.wait_for_timeout(100)
                raise AssertionError(hit(loc))
            hero=p.get_by_test_id("hero-ranger");scroll_to_real(hero);hero.tap()
            if smooth:
                quality=p.get_by_test_id("display-quality-menu");scroll_to_real(quality);quality.tap()
                expect(quality).to_have_attribute("aria-pressed","true")
            scroll_to_real(start);start.tap() # true start in the short window
            p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
            p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(160)
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        p.set_viewport_size({"width":w,"height":short});p.wait_for_timeout(250)
        c=p.get_by_test_id("battle-canvas");m=p.get_by_test_id("move-target-toggle");a=p.get_by_test_id("attack-move-toggle");hold=p.get_by_test_id("hold-position");stop=p.get_by_test_id("stop-command");q=p.get_by_test_id("ability-Q");mm=p.get_by_test_id("minimap")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        dims=c.evaluate("e=>({css:e.getBoundingClientRect().height,backing:e.height,inner:innerHeight,stage:e.closest('.game-shell').getBoundingClientRect().height})")
        controls={name:hit(loc) for name,loc in [("A",a),("M",m),("H",hold),("S",stop),("Q",q),("W",p.get_by_test_id("ability-W")),("E",p.get_by_test_id("ability-E")),("R",p.get_by_test_id("ability-R")),("shop",p.get_by_test_id("shop-toggle")),("minimap",mm)]}
        clipped=[name for name,info in controls.items() if not info["inside"] or not info["hit"]]
        if baseline:
            if w>600:
                assert dims["css"]>=580 and dims["stage"]>=580 and dims["css"]>dims["inner"] and clipped,(dims,controls)
                assert not pre["inside"] and not post["hit"] and mt<2,(pre,post,mt)
            else:
                assert dims["css"]==short and dims["stage"]==short and not clipped,(dims,controls)
        else:
            assert dims["css"]==short and dims["stage"]==short and dims["inner"]==short,(dims,controls)
            assert not clipped,(dims,controls)
            # Native canvas uses Math.round (ties toward +infinity), not Python bankers rounding.
            assert dims["backing"]==math.floor(short*(1.35 if smooth else 1)+.5),dims
            def map_tap(x,y):
                box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*x/3200,box["y"]+box["height"]*y/2200);p.wait_for_timeout(120)
            m.tap();map_tap(1800,1100);assert snap()["order"]["type"]=="move"
            hold.tap();assert snap()["order"]["type"]=="hold"
            stop.tap();assert snap()["order"]=={"type":"idle"}
            a.tap();map_tap(1900,1050);assert snap()["order"]["type"]=="attackMove"
            stop.tap();assert snap()["order"]=={"type":"idle"}
            q.tap();expect(p.get_by_test_id("targeting-status")).to_contain_text("贯风箭");q.tap();expect(p.get_by_test_id("targeting-status")).to_have_count(0)
            assert snap()["timeScale"]==.5
            # Actual short-window camera edge still pans. Select center and
            # point at real visible battlefield right edge, not HUD.
            map_tap(1600,1100);p.wait_for_timeout(100)
            box=c.bounding_box();point=(box["x"]+box["width"]-4,box["y"]+box["height"]*.44)
            assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",point)
            p.mouse.move(*point);p.wait_for_timeout(380);after=snap()["camera"]
            p.mouse.move(box["x"]+box["width"]*.55,box["y"]+box["height"]*.44);p.wait_for_timeout(100);assert after["x"]>1620,after
            p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(200)
            assert c.evaluate("e=>e.getBoundingClientRect().height")==h and hit(stop)["hit"]
        assert not errors,errors
        print(json.dumps({"w":w,"h":h,"short":short,"smooth":smooth,"baseline":baseline,"menuBefore":mb,"menuStartBefore":pre,"menuWheel":mt,"menuStartAfter":post,"battle":dims,"clipped":clipped,"controls":controls,"actualShortCommandsAndEdge":not baseline},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h,short in [(1368,912,500),(1024,768,500),(390,844,550)]:scenario(b,a.url,w,h,short,a.baseline,a.smooth)
        b.close()
