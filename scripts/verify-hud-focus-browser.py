"""Real pointer/keyboard handoff after immediate HUD actions; no injected state."""
import argparse, json
from playwright.sync_api import sync_playwright, expect

def scenario(browser,url,w,h,locked,baseline):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        canvas=page.get_by_test_id("battle-canvas");pause=page.get_by_test_id("pause-toggle")
        speed=page.get_by_test_id("speed-toggle");skill=page.get_by_test_id("ability-Q")
        if locked:
            page.mouse.move(0,0);page.wait_for_timeout(100)
            cur=snap()["cursor"]
            page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[w/2-cur["x"],h/2-cur["y"]])
        else:
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            page.mouse.move(2,2);page.mouse.move(w/2,h/2)
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().cursor!==null")
        canvas.focus()
        def click(loc):
            if not locked:loc.click();return
            box=loc.bounding_box();cur=snap()["cursor"]
            x,y=box["x"]+box["width"]/2,box["y"]+box["height"]/2
            page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cur["x"],y-cur["y"]])
            page.wait_for_timeout(100);page.mouse.down();page.mouse.up()
        click(pause);expect(pause).to_contain_text("继续");page.wait_for_timeout(150)
        frozen=snap();page.keyboard.press("p");page.wait_for_timeout(350)
        if baseline and not locked:
            expect(pause).to_be_focused();expect(pause).to_contain_text("继续")
            assert snap()["tick"]==frozen["tick"]
            canvas.focus()
        else:
            expect(pause).to_contain_text("暂停");expect(canvas).to_be_focused()
            page.wait_for_function("tick=>window.__TRILANE_TEST__.snapshot().tick>tick",arg=frozen["tick"])
            page.keyboard.press("p");expect(pause).to_contain_text("继续")
        page.keyboard.press("h");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        before=snap();click(speed);page.wait_for_function("window.__TRILANE_TEST__.snapshot().timeScale===1")
        page.keyboard.press("s");page.wait_for_timeout(150)
        if baseline and not locked:
            expect(speed).to_be_focused();assert snap()["order"]==before["order"];canvas.focus();page.keyboard.press("s")
        else:
            expect(canvas).to_be_focused();page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
        click(skill);expect(page.get_by_test_id("targeting-status")).to_contain_text("贯风箭")
        page.keyboard.press("a");page.wait_for_timeout(150)
        if baseline and not locked:
            expect(skill).to_be_focused();expect(page.get_by_test_id("targeting-status")).to_contain_text("贯风箭")
            canvas.focus();page.keyboard.press("Escape")
        else:
            expect(canvas).to_be_focused();expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
            page.keyboard.press("s")
        # Actual keyboard activation still retains focused HUD control;
        # gameplay shortcuts are not globally stolen from it.
        pause.focus();page.keyboard.press("Enter");expect(pause).to_contain_text("暂停");expect(pause).to_be_focused()
        page.keyboard.press("Enter");expect(pause).to_contain_text("继续");expect(pause).to_be_focused()
        assert snap()["pointerLocked"]==locked and not errors,errors
        return {"viewport":[w,h],"locked":locked,"baseline":baseline,"pointerPauseResume":not(baseline and not locked),
                "pointerSpeedThenStop":not(baseline and not locked),"pointerSkillThenAttackAim":not(baseline and not locked),
                "keyboardEnterRetainsFocus":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for locked in (True,False):
                    print(json.dumps(scenario(b,a.url,w,h,locked,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
