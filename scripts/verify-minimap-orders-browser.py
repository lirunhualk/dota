"""Native locked/unlocked minimap input, camera stability, and order semantics."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True)
    p.add_argument("--chromium",required=True)
    a=p.parse_args()
    report=[]
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for width,height in [(1368,912),(1024,768)]:
            page=b.new_page(viewport={"width":width,"height":height})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(a.url,wait_until="networkidle")
            page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
            page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
            def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
            # Freeze only simulation so orders and camera can be checked exactly.
            page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
            page.mouse.move(0,0);page.wait_for_timeout(100)
            mm=page.get_by_test_id("minimap")
            box=mm.bounding_box();assert box
            def point(x,y):
                cursor=snap()["cursor"]
                page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cursor["x"],y-cursor["y"]])
                page.wait_for_timeout(100)
            def click(fx,fy,button="left",locked=True):
                x,y=box["x"]+box["width"]*fx,box["y"]+box["height"]*fy
                if locked:
                    point(x,y);page.mouse.down(button=button);page.mouse.up(button=button)
                else:page.mouse.click(x,y,button=button)
                page.wait_for_timeout(120)
            def check_move(fx,fy):
                order=snap()["order"]
                assert order["type"]=="move" and order.get("targetId") is None,order
                d=order["destination"];assert abs(d["x"]-3200*fx)<35 and abs(d["y"]-2200*fy)<35,d
            def stable_camera():
                first=snap()["camera"];page.wait_for_timeout(300);after=snap()["camera"]
                assert abs(after["x"]-first["x"])<1 and abs(after["y"]-first["y"])<1,(first,after)
            for locked in [True,False]:
                if not locked:
                    page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
                    # Focus the real battlefield, not the browser chrome.
                    page.get_by_test_id("battle-canvas").focus()
                    page.evaluate("""() => { window.__minimapContextPrevented=false; document.addEventListener('contextmenu',e=>{window.__minimapContextPrevented=e.defaultPrevented;},{once:true}); }""")
                click(.5,.5,locked=locked)
                first=snap()["camera"];assert abs(first["x"]-1600)<35 and abs(first["y"]-1100)<35,first
                page.keyboard.press("s");assert snap()["order"]["type"]=="idle"
                # Left edge of the map is within camera scroll margin. Hover
                # must not pan the camera before or after a right-click.
                click(.03,.65,"right",locked);check_move(.03,.65)
                assert snap()["camera"]==first,(first,snap()["camera"])
                stable_camera()
                if not locked:assert page.evaluate("window.__minimapContextPrevented"),"native browser menu was not suppressed"
                # Map pointer must not suppress keyboard scrolling.
                page.keyboard.down("ArrowRight");page.wait_for_timeout(240);page.keyboard.up("ArrowRight")
                assert snap()["camera"]["x"]>first["x"]+20
                # Existing A-left command stays distinct; right-click while
                # aiming cancels, preserves pre-existing order, and never moves.
                page.keyboard.press("a");expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
                prior=snap()["order"];click(.7,.25,"right",locked)
                expect(page.get_by_test_id("targeting-status")).to_have_count(0)
                assert snap()["order"]==prior
                page.keyboard.press("a");click(.7,.25,locked=locked)
                assert snap()["order"]["type"]=="attackMove";d=snap()["order"]["destination"]
                assert abs(d["x"]-2240)<35 and abs(d["y"]-550)<35,d
                page.keyboard.press("q");expect(page.get_by_test_id("targeting-status")).to_be_visible()
                prior=snap()["order"];click(.25,.6,"right",locked)
                expect(page.get_by_test_id("targeting-status")).to_have_count(0)
                assert snap()["order"]==prior and not any(v["kind"]=="beam" for v in snap()["visuals"])
                click(.8,.35,"right",locked);check_move(.8,.35)
                # Right button cancels hold only when issuing a move, not by
                # inadvertently turning a HUD click into a left interaction.
                page.keyboard.press("h");assert snap()["order"]["type"]=="hold"
                click(.3,.4,"right",locked);check_move(.3,.4)
                before=snap();d=before["order"]["destination"]
                def distance(s):return math.hypot(d["x"]-s["player"]["position"]["x"],d["y"]-s["player"]["position"]["y"])
                page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("暂停")
                page.wait_for_timeout(420)
                after=snap();assert after["tick"]>before["tick"] and distance(after)<distance(before)-5,(before,after)
                page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
                page.keyboard.press("s");assert snap()["order"]["type"]=="idle"
                assert not errors,errors
                report.append({"viewport":[width,height],"locked":locked,"move":True,"actualMovement":True,"cameraNoDrift":True,"keyboardPan":True,"contextMenuSuppressed":True,"attackMove":True,"aimCancelNoMove":True,"holdOverride":True,"pageErrors":errors[:]})
            page.close()
        print(json.dumps({"chromium":b.version,"results":report},indent=2));b.close()

if __name__=="__main__":main()
