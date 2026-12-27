"""Optional browser integration test against an already-running production game.

Requires Python playwright and Chromium. Run npm run build && npm run start,
then python scripts/verify-browser.py --url http://127.0.0.1:3000/.
In headless CDP, relative mouse deltas are dispatched as DOM MouseEvents
because Playwright absolute moves generate artificial OS warp-back events
during pointer lock. Lock acquisition/release and button inputs are native.
"""
import argparse
import json
import math
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:3000/")
    parser.add_argument("--chromium",default=None)
    parser.add_argument("--artifacts",type=Path,default=None)
    args=parser.parse_args()
    if args.artifacts:args.artifacts.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        results=[]
        for width,height in [(1368,912),(1024,768)]:
            page=b.new_page(viewport={"width":width,"height":height})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(args.url,wait_until="networkidle")
            page.get_by_test_id("hero-ranger").click()
            page.get_by_test_id("start-game").click()
            expect(page.get_by_test_id("game-ready")).to_be_visible(timeout=15000)
            page.wait_for_function("document.pointerLockElement!==null")
            def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().pointerLocked")
            start=snap();print("START",width,start["cursor"],start["camera"],flush=True)
            assert start["timeScale"]==.5 and start["pointerLocked"] and abs(start["cursor"]["x"]-width/2)<2
            t=time.monotonic();base=snap()["time"];page.wait_for_timeout(1250);elapsed=time.monotonic()-t;change=snap()["time"]-base
            assert .1<change/elapsed<.75,(change,elapsed)
            # Headless CDP absolute moves generate synthetic warp-back pairs with
            # opposite movements. Dispatch relative MouseEvents directly to the DOM
            # while browser Pointer Lock is actually active; native button presses
            # below remain trusted real Playwright mouse input.
            def relative(x,y):
                page.evaluate("([x,y])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:x,movementY:y}))",[x,y])
            def point(x,y):
                current=snap()["cursor"];relative(x-current["x"],y-current["y"])
                page.wait_for_timeout(80)
            def locked_click(x,y,button="left"):
                point(x,y);page.mouse.down(button=button);page.mouse.up(button=button)
            # Normalize CDP absolute cursor to its locked coordinate to avoid
            # artificial warp-back on later mouse button events.
            page.mouse.move(0,0);page.wait_for_timeout(100);point(width/2,height/2)
            relative(50000,0);page.wait_for_timeout(220);a=snap()
            assert a["cursor"]=={"x":width-1,"y":height/2},a
            page.wait_for_timeout(450);c=snap();assert c["camera"]["x"]>a["camera"]["x"]+100,(a,c)
            point(width/2,height/2);page.wait_for_timeout(150);a=snap();page.wait_for_timeout(220);c=snap();assert abs(c["camera"]["x"]-a["camera"]["x"])<2
            # Actual keyboard + minimap/HUD actions still work when physical lock is active.
            btn=page.get_by_test_id("pause-toggle").bounding_box();locked_click(btn["x"]+btn["width"]/2,btn["y"]+btn["height"]/2)
            expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续",timeout=3000)
            timer=snap()["tick"];page.wait_for_timeout(350);assert snap()["tick"]==timer
            mm=page.get_by_test_id("minimap").bounding_box();locked_click(mm["x"]+mm["width"]*.5,mm["y"]+mm["height"]*.5);page.wait_for_timeout(160)
            assert abs(snap()["camera"]["x"]-1600)<50,snap()
            page.keyboard.press("Space");page.wait_for_timeout(100);assert snap()["camera"]["x"]<width/2+10
            btn=page.get_by_test_id("pause-toggle").bounding_box();locked_click(btn["x"]+btn["width"]/2,btn["y"]+btn["height"]/2)
            expect(page.get_by_test_id("pause-toggle")).to_contain_text("暂停")
            # New A order through actual locked click and small-map input:
            # attack-move retains its world destination; S cancels it.
            page.keyboard.press("Space")
            page.keyboard.press("a")
            expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
            locked_click(width*.55,height*.46)
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attackMove'")
            move_order=snap()["order"]
            assert move_order["destination"] is not None
            if args.artifacts:
                args.artifacts.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(args.artifacts/f"attack-move-{width}.png"))
            page.keyboard.press("s")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
            page.keyboard.press("a")
            expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
            mm=page.get_by_test_id("minimap").bounding_box()
            locked_click(mm["x"]+mm["width"]*.6,mm["y"]+mm["height"]*.4)
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attackMove'")
            destination=snap()["order"]["destination"]
            assert abs(destination["x"]-1920)<60 and abs(destination["y"]-880)<60,destination
            page.keyboard.press("s")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
            page.keyboard.press("Space")
            # Native locked right click issues an order using virtual world position.
            locked_click(width*.55,height*.46,"right")
            page.wait_for_timeout(100);assert "order=move" in page.get_by_test_id("debug-summary").inner_text()
            # R10: keyboard H cancels a live route and any aim, while the
            # actual simulation keeps ticking without moving the hero.
            page.keyboard.press("a")
            expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
            page.keyboard.press("h")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
            expect(page.get_by_test_id("targeting-status")).to_have_count(0)
            hold_button=page.get_by_test_id("hold-position")
            expect(hold_button).to_have_attribute("aria-pressed","true")
            held=snap();page.wait_for_timeout(420);later=snap()
            assert later["tick"]>held["tick"] and later["player"]["position"]==held["player"]["position"],(held,later)
            box=hold_button.bounding_box();assert box and 0<=box["x"]<width and box["x"]+box["width"]<=width and box["y"]+box["height"]<=height,box
            assert page.evaluate("""() => { const el=document.querySelector('[data-testid=hold-position]');const r=el.getBoundingClientRect(); return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')===el; }""")
            if args.artifacts:page.screenshot(path=str(args.artifacts/f"hold-position-{width}.png"))
            page.keyboard.press("s")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
            expect(hold_button).to_have_attribute("aria-pressed","false")
            # Same command via trusted locked HUD mouse input; then direct
            # move overrides hold, and S returns to the old idle contract.
            locked_click(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
            expect(hold_button).to_have_attribute("aria-pressed","true")
            here=snap();hero_screen=(here["player"]["position"]["x"]-here["camera"]["x"]+width/2,here["player"]["position"]["y"]-here["camera"]["y"]+height/2)
            # Choose a genuinely distant ground point: on a compact viewport
            # the earlier click can be at the hero's current position and
            # legitimately complete the move before a poll sees it.
            move_target=next(((x,y) for x,y in [(width*.7,height*.45),(width*.3,height*.45),(width*.5,height*.25)]
                              if math.hypot(x-hero_screen[0],y-hero_screen[1])>150 and
                              page.evaluate("([x,y])=>document.elementFromPoint(x,y)===document.querySelector('.battle-canvas')",[x,y])),None)
            assert move_target is not None,here
            locked_click(*move_target,"right")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
            expect(hold_button).to_have_attribute("aria-pressed","false")
            page.keyboard.press("s")
            page.keyboard.press("Space");page.wait_for_timeout(100)
            ss=snap();world=ss["player"]["position"];cam=ss["camera"]
            x=world["x"]-cam["x"]+width/2+90;y=world["y"]-cam["y"]+height/2
            # R8: invalid E ground click must not masquerade as a clamped
            # cast; a nearby Q aim must show the full native ray.
            px=x-90;py=y
            options=[(px+360,py),(px-360,py),(px,py-360),(px,py+360)]
            far=next(((fx,fy) for fx,fy in options if 40<fx<width-40 and 40<fy<height-40
                      and page.evaluate("([x,y])=>document.elementFromPoint(x,y)===document.querySelector('.battle-canvas')",[fx,fy])),None)
            assert far is not None,(px,py,width,height)
            page.keyboard.press("e");point(*far)
            status=page.get_by_test_id("ability-aim-validity")
            expect(status).to_contain_text("超出施法距离",timeout=3000)
            banner=page.get_by_test_id("targeting-status").bounding_box()
            assert banner and 0<=banner["x"] and 70<=banner["y"]<height/3 and banner["x"]+banner["width"]<=width,banner
            assert page.get_by_test_id("targeting-status").evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
            preview=snap()["abilityAim"];assert not preview["valid"] and preview["range"]==300,preview
            if args.artifacts:page.screenshot(path=str(args.artifacts/f"aim-invalid-{width}.png"))
            before=snap()["player"]["position"]
            locked_click(*far);expect(status).to_contain_text("超出施法距离")
            assert snap()["player"]["position"]==before,"invalid E moved hero"
            assert not any(v["kind"]=="dash" for v in snap()["visuals"])
            locked_click(*far,"right")
            expect(page.get_by_test_id("targeting-status")).to_have_count(0)
            page.keyboard.press("q");expect(page.get_by_test_id("targeting-status")).to_be_visible()
            point(x,y);expect(status).to_contain_text("可施放",timeout=3000)
            assert not page.get_by_text("目标位置超出施法距离",exact=True).is_visible(),"old rejection toast obscures new valid aim"
            preview=snap()["abilityAim"];assert preview["valid"] and preview["beamEnd"],preview
            assert abs(math.hypot(preview["beamEnd"]["x"]-world["x"],preview["beamEnd"]["y"]-world["y"])-720)<.1,preview
            if args.artifacts:page.screenshot(path=str(args.artifacts/f"aim-valid-{width}.png"))
            locked_click(x,y)
            page.wait_for_timeout(100);ss=snap();assert any(v["kind"]=="beam" for v in ss["visuals"]),ss
            assert any(math.hypot(v["to"]["x"]-v["from"]["x"],v["to"]["y"]-v["from"]["y"])>700 for v in ss["visuals"] if v["kind"]=="beam")
            assert all(v["settledHead"]==v["to"] and v["duration"]==.32 for v in ss["visuals"] if v["kind"]=="beam"),ss
            if args.artifacts: page.screenshot(path=str(args.artifacts/f"settled-beam-{width}.png"))
            if args.artifacts:
                args.artifacts.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(args.artifacts/f"combat-{width}.png"))
            # Inspect a known stationary enemy tower by moving the minimap
            # camera, then actual locked hover. No command just from pointing.
            mm=page.get_by_test_id("minimap").bounding_box()
            locked_click(mm["x"]+mm["width"]*2080/3200,mm["y"]+mm["height"]*815/2200)
            page.wait_for_timeout(150)
            cam=snap()["camera"];tx=2080-cam["x"]+width/2;ty=815-cam["y"]+height/2
            point(tx,ty)
            inspection=page.get_by_test_id("target-inspection")
            expect(inspection).to_contain_text("中路外塔",timeout=3000)
            expect(inspection).to_contain_text("需要接近")
            expect(page.get_by_test_id("tower-inspection-threat")).to_contain_text("塔射程外")
            threat=snap()["inspection"]["towerThreat"]
            assert threat and not threat["inRange"] and threat["centerRange"]>430
            assert snap()["order"]["type"]=="idle" and snap()["inspection"]["kind"]=="tower"
            if args.artifacts: page.screenshot(path=str(args.artifacts/f"target-info-{width}.png"))
            locked_click(tx,ty,"right")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attack'")
            btn=page.get_by_test_id("pause-toggle").bounding_box();point(btn["x"]+btn["width"]/2,btn["y"]+btn["height"]/2)
            expect(inspection).to_contain_text("攻击目标",timeout=3000)
            # Native attack order advances the real hero toward the enemy tower;
            # the test bridge only advances normal fixed simulation ticks.
            warning=page.get_by_test_id("tower-threat-alert")
            for _ in range(20):
                page.evaluate("window.__TRILANE_TEST__.advanceSeconds(.5)")
                page.wait_for_timeout(60)
                if warning.is_visible():break
            expect(warning).to_be_visible(timeout=3000)
            assert snap()["inspection"]["towerThreat"]["inRange"]
            if args.artifacts:page.screenshot(path=str(args.artifacts/f"tower-threat-{width}.png"))
            page.keyboard.press("s")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
            expect(inspection).not_to_be_visible(timeout=3000)
            page.keyboard.press("Space")
            # Always escapable: browser lock released, ordinary absolute mouse edge pan works.
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            page.wait_for_function("!window.__TRILANE_TEST__.snapshot().pointerLocked")
            page.mouse.move(width-1,height/2);page.wait_for_timeout(300);a=snap();page.wait_for_timeout(300);c=snap();assert c["camera"]["x"]>a["camera"]["x"]+80
            page.mouse.move(width/2,height/2);page.wait_for_timeout(100);a=snap();page.wait_for_timeout(200);c=snap();assert abs(a["camera"]["x"]-c["camera"]["x"])<3
            assert not errors,errors
            results.append({"viewport":[width,height],"clockRatio":change/elapsed,"nativeLock":True,"relativeCursorClamped":True,"edgeScrollWhileStationary":True,"nativeLockedButtonsMinimapRightClick":True,"attackMoveAndMinimapVerified":True,"holdKeyboardAndNativeButton":True,"holdStationaryAndOrderOverride":True,"skillBeamCast":True,"invalidAbilityClickRejected":True,"nativeFullRayPreview":True,"visibleAimBanner":True,"targetHoverAndActiveInspection":True,"towerRangeAndWarning":True,"escapeUnlock":True,"unlockedEdgeScroll":True,"errors":errors})
            page.close()
        print(json.dumps({"chromium":b.version,"results":results},ensure_ascii=False,indent=2),flush=True);b.close()

if __name__=="__main__":
    main()
