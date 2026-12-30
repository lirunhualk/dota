"""Actual desktop vertical-split widths, native HUD hit tests and real commands."""
import argparse,json
from playwright.sync_api import sync_playwright,expect

def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        menu=p.locator(".menu-shell");start=p.get_by_test_id("start-game")
        def hit(loc):
            return loc.evaluate("""e=>{let r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x:r.x,y:r.y,w:r.width,h:r.height,inside:r.x>=-1&&r.y>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,hit:document.elementFromPoint(x,y)?.closest('button,canvas')===e}}""")
        mb=menu.evaluate("e=>({client:e.clientHeight,scroll:e.scrollHeight,width:e.clientWidth,scrollWidth:e.scrollWidth,overflow:getComputedStyle(e).overflowY})")
        start_before=hit(start)
        p.mouse.move(w*.6,h*.7);p.mouse.wheel(0,700);p.wait_for_timeout(220);start_after=hit(start);menu_scroll=menu.evaluate("e=>e.scrollTop")
        if baseline:
            # Establish real narrow-width menu accessibility without assuming
            # every width fails; resize to ordinary layout to enter reliably.
            p.set_viewport_size({"width":1368,"height":912});p.wait_for_timeout(160)
        else:
            assert mb["scrollWidth"]<=mb["width"]+2,(mb,start_before,start_after)
            def scroll_to(loc):
                for _ in range(20):
                    q=hit(loc)
                    if q["inside"] and q["hit"]:return
                    mid=q["y"]+q["h"]/2;p.mouse.move(w*.6,h*.65);p.mouse.wheel(0,120 if mid>h/2 else -120);p.wait_for_timeout(100)
                raise AssertionError(hit(loc))
            scroll_to(p.get_by_test_id("hero-ranger"));p.get_by_test_id("hero-ranger").tap()
            if smooth:
                q=p.get_by_test_id("display-quality-menu");scroll_to(q);q.tap();expect(q).to_have_attribute("aria-pressed","true")
            scroll_to(start);start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
            p.set_viewport_size({"width":1368,"height":912});p.wait_for_timeout(160)
        if baseline:
            if smooth:p.get_by_test_id("display-quality-menu").tap()
            p.get_by_test_id("hero-ranger").tap();start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(250)
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");a=p.get_by_test_id("attack-move-toggle");m=p.get_by_test_id("move-target-toggle");hold=p.get_by_test_id("hold-position");stop=p.get_by_test_id("stop-command");shop=p.get_by_test_id("shop-toggle");q=p.get_by_test_id("ability-Q")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        dims=c.evaluate("e=>({css:[e.getBoundingClientRect().width,e.getBoundingClientRect().height],backing:[e.width,e.height],viewport:[innerWidth,innerHeight]})")
        controls={name:hit(loc) for name,loc in [("A",a),("M",m),("H",hold),("S",stop),("Q",q),("W",p.get_by_test_id("ability-W")),("E",p.get_by_test_id("ability-E")),("R",p.get_by_test_id("ability-R")),("shop",shop),("minimap",mm),("pause",pause),("lock",p.get_by_test_id("pointer-lock-toggle")),("help",p.get_by_role("button",name="打开操作说明"))]}
        clipped=[name for name,info in controls.items() if not info["inside"] or not info["hit"]]
        panels=p.locator(".hud-bottom>.hud-panel").evaluate_all("es=>es.map(e=>{let r=e.getBoundingClientRect();return{x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom,scroll:e.scrollWidth,client:e.clientWidth}})")
        inventory_visible=p.locator(".inventory-grid").is_visible()
        if not baseline:
            assert inventory_visible==(w>820),inventory_visible
            assert dims["css"]==[w,h] and dims["viewport"]==[w,h] and dims["backing"]==[int(w*(1.35 if smooth else 1)+.5),int(h*(1.35 if smooth else 1)+.5)],dims
            assert not clipped and all(x["x"]>=0 and x["right"]<=w+1 and x["bottom"]<=h+1 for x in panels),(clipped,controls,panels)
            def tap_map(x,y):
                box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*x/3200,box["y"]+box["height"]*y/2200);p.wait_for_timeout(120)
            m.tap();tap_map(1800,1000);assert snap()["order"]["type"]=="move"
            hold.tap();assert snap()["order"]["type"]=="hold"
            stop.tap();assert snap()["order"]=={"type":"idle"}
            a.tap();tap_map(1900,1050);assert snap()["order"]["type"]=="attackMove"
            stop.tap();assert snap()["order"]=={"type":"idle"}
            q.tap();expect(p.get_by_test_id("targeting-status")).to_contain_text("贯风箭");q.tap();expect(p.get_by_test_id("targeting-status")).to_have_count(0)
            shop.tap();dialog=p.get_by_test_id("shop-dialog");expect(dialog).to_be_visible();buy=p.get_by_test_id("buy-ironwood_blade");before=snap();buy.tap();p.wait_for_timeout(120);after=snap()
            assert before["player"]["gold"]-after["player"]["gold"]==420 and after["player"]["inventory"]==["ironwood_blade"]
            roster=p.get_by_test_id("shop-owned-inventory");expect(roster).to_contain_text("铁木战刃")
            p.keyboard.press("Escape");expect(dialog).to_have_count(0)
            tap_map(1600,1100);box=c.bounding_box();point=(box["x"]+box["width"]-4,box["y"]+box["height"]*.44)
            assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",point)
            p.mouse.move(*point);p.wait_for_timeout(380);camera=snap()["camera"];assert camera["x"]>1620,camera
            p.mouse.move(box["x"]+box["width"]*.55,box["y"]+box["height"]*.44)
            p.get_by_test_id("pointer-lock-toggle").click();p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null")
            assert snap()["timeScale"]==.5
        assert not errors,errors
        print(json.dumps({"w":w,"h":h,"smooth":smooth,"baseline":baseline,"menu":mb,"startBefore":start_before,"startAfter":start_after,"menuWheel":menu_scroll,"canvas":dims,"clipped":clipped,"controls":controls,"panels":panels,"hudInventoryVisible":inventory_visible,"actualActions":not baseline},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(684,912),(760,768),(900,700)]:scenario(b,args.url,w,h,args.baseline,args.smooth)
        b.close()
