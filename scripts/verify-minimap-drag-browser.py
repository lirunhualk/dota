"""Real mouse-down/hold/move/up on minimap with actual lock and unlocked modes."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,locked,baseline):
    context=browser.new_context(viewport={"width":w,"height":h});page=context.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");box=mm.bounding_box();assert box
        def pos(fx,fy):return (box["x"]+box["width"]*fx,box["y"]+box["height"]*fy)
        def move(x,y):
            if snap()["pointerLocked"]:
                cur=snap()["cursor"]
                page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cur["x"],y-cur["y"]])
            else:page.mouse.move(x,y)
            page.wait_for_timeout(120)
        def mapmove(fx,fy):move(*pos(fx,fy))
        def camera_at(fx,fy):
            s=snap();target=(max(w/2,min(3200-w/2,3200*fx)),max(h/2,min(2200-h/2,2200*fy)))
            assert math.hypot(s["camera"]["x"]-target[0],s["camera"]["y"]-target[1])<40,(s["camera"],target)
            return s["camera"]
        def no_drift(cam):
            s=snap();assert math.hypot(s["camera"]["x"]-cam["x"],s["camera"]["y"]-cam["y"])<2,(s["camera"],cam)
        if locked:
            page.mouse.move(0,0);page.wait_for_timeout(100);move(w/2,h/2)
        else:
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            page.mouse.move(2,2);page.mouse.move(w/2,h/2)
        canvas.focus();page.keyboard.press("h");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        original=snap();old=original["camera"];mapmove(.50,.50)
        page.mouse.down();page.wait_for_timeout(120)
        if baseline:no_drift(old)
        else:camera_at(.50,.50)
        mapmove(.68,.25);held=snap()
        if baseline:no_drift(old)
        else:camera_at(.68,.25)
        assert held["order"]==original["order"] and held["tick"]==original["tick"] and held["player"]["position"]==original["player"]["position"]
        page.mouse.up();page.wait_for_timeout(120);released=camera_at(.68,.25)
        mapmove(.31,.72);no_drift(released)
        if baseline:
            assert not errors,errors
            return {"viewport":[w,h],"locked":locked,"baseline":True,"dragWhileHeld":False,"releaseJump":True,"heroOrderAndTickUnchanged":True,"pageErrors":errors}
        # A drag that leaves the minimap is held without panning; release
        # outside must not create a hero command or leave a stuck drag.
        mapmove(.49,.55);page.mouse.down();mapmove(.58,.40);outside=camera_at(.58,.40)
        move(w*.70,h*.45);no_drift(outside);page.mouse.up();mapmove(.26,.67);no_drift(outside)
        assert snap()["order"]==original["order"]
        # A mode owns its gesture: no camera move, no order before release,
        # then the existing valid attack-move target is the release point.
        page.keyboard.press("a");expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
        mapmove(.36,.42);page.mouse.down();mapmove(.65,.65)
        no_drift(outside);assert snap()["order"]==original["order"]
        page.mouse.up();page.wait_for_timeout(120);after=snap()
        assert after["order"]["type"]=="attackMove";d=after["order"]["destination"]
        assert abs(d["x"]-3200*.65)<50 and abs(d["y"]-2200*.65)<50,d
        no_drift(outside)
        # Real right click still issues pure movement without moving camera.
        mapmove(.44,.30);page.mouse.down(button="right");page.mouse.up(button="right");page.wait_for_timeout(120)
        assert snap()["order"]["type"]=="move";no_drift(outside)
        order=snap()["order"]
        # Arming A during an ordinary camera drag cannot turn that old click
        # into an attack command. The new aim remains until next gesture.
        mapmove(.50,.50);page.mouse.down();mapmove(.64,.44);during=camera_at(.64,.44)
        page.keyboard.press("a");mapmove(.35,.66);no_drift(during);page.mouse.up();page.wait_for_timeout(120)
        assert snap()["order"]==order;expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
        page.keyboard.press("s");expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        # Space explicitly cancels held drag and recenters/temporarily follows.
        mapmove(.66,.25);page.mouse.down();mapmove(.61,.42);camera_at(.61,.42)
        page.keyboard.press("Space");page.wait_for_timeout(120);hero=snap();hp=hero["player"]["position"]
        expected=(max(w/2,min(3200-w/2,hp["x"])),max(h/2,min(2200-h/2,hp["y"])))
        assert math.hypot(hero["camera"]["x"]-expected[0],hero["camera"]["y"]-expected[1])<3
        mapmove(.35,.70);no_drift(hero["camera"]);page.mouse.up();page.wait_for_timeout(100);no_drift(hero["camera"])
        # Escape really releases pointer lock where active, cancels drag in
        # both modes, and the pending mouse-up must not jump again.
        mapmove(.58,.40);page.mouse.down();mapmove(.63,.45);esc=camera_at(.63,.45)
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        page.mouse.move(w*.35,h*.40);page.mouse.move(*pos(.35,.55));page.wait_for_timeout(120);no_drift(esc)
        page.mouse.up();page.wait_for_timeout(120);no_drift(esc)
        # Playwright normally emulates focus independently of tab selection.
        # Disable that testing override so a real headed tab switch can blur
        # this window; do not synthesize a blur or visibility event.
        context.new_cdp_session(page).send("Emulation.setFocusEmulationEnabled",{"enabled":False})
        page.bring_to_front();page.wait_for_function("document.hasFocus()",polling=100,timeout=3000)
        if locked:
            page.get_by_test_id("pointer-lock-toggle").click()
            page.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            page.mouse.move(0,0);page.wait_for_timeout(100);move(w/2,h/2)
        canvas.focus();mapmove(.52,.43);page.mouse.down();mapmove(.64,.52);blur=camera_at(.64,.52)
        page.evaluate("window.__dragBlurObserved=false; window.addEventListener('blur',()=>{window.__dragBlurObserved=true},{once:true})")
        other=context.new_page()
        context.new_cdp_session(other).send("Emulation.setFocusEmulationEnabled",{"enabled":False})
        other.bring_to_front()
        other.wait_for_function("document.hasFocus()",polling=100,timeout=3000)
        page.wait_for_function("(window.__dragBlurObserved || document.visibilityState==='hidden') && !document.hasFocus()",polling=100,timeout=3000)
        if locked:page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked",polling=100,timeout=3000)
        page.bring_to_front();page.wait_for_function("document.hasFocus()",polling=100,timeout=3000)
        page.mouse.move(*pos(.32,.63));page.wait_for_timeout(120);no_drift(blur)
        page.mouse.up();other.close();page.wait_for_timeout(120);no_drift(blur)
        # A new ordinary gesture works after release/cancel, and edge scroll
        # still works when the actual pointer returns to bare battle canvas.
        canvas.focus();mapmove(.50,.50);page.mouse.down();mapmove(.60,.50);page.mouse.up();edge_start=camera_at(.60,.50)
        move(w-2,h*.44);page.wait_for_timeout(350);edge=snap()["camera"]
        assert edge["x"]>edge_start["x"]+25,(edge_start,edge)
        assert snap()["order"]["type"]=="idle" and snap()["tick"]==original["tick"] and not errors,errors
        return {"viewport":[w,h],"locked":locked,"baseline":False,"dragWhileHeld":True,"releaseStops":True,"outsideReleaseStops":True,"attackMoveOnReleaseOnly":True,"rightMove":True,"aimChangeNoAccidentalOrder":True,"spaceCancelsDrag":True,"escapeCancelsDrag":True,"realTabBlurCancelsDrag":True,"edgeScrollPreserved":True,"heroOrderAndTickUnchanged":True,"pageErrors":errors}
    finally:context.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--headed",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=not a.headed,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for locked in (True,False):
                    print(json.dumps(scenario(b,a.url,w,h,locked,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
