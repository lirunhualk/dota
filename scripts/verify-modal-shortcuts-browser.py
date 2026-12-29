"""Real modal keyboard toggles; keep game focus, command isolation and pointer lock."""
import argparse,json
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,locked,baseline):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=page.get_by_test_id("battle-canvas");shop=page.get_by_test_id("shop-dialog");score=page.get_by_test_id("scoreboard-dialog")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        if locked:
            page.mouse.move(0,0);page.wait_for_timeout(100)
            cur=snap()["cursor"]
            page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[w/2-cur["x"],h/2-cur["y"]])
        else:
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            page.mouse.move(2,2);page.mouse.move(w/2,h/2)
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().cursor!==null")
        canvas.focus()
        def click_button(locator):
            if not locked:locator.click();return
            box=locator.bounding_box();assert box
            cur=snap()["cursor"];x=box["x"]+box["width"]/2;y=box["y"]+box["height"]/2
            page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cur["x"],y-cur["y"]])
            page.wait_for_timeout(100);page.mouse.down();page.mouse.up()
        def assert_unchanged(prior):
            now=snap();assert now["pointerLocked"]==locked and now["order"]==prior["order"] and now["player"]["mana"]==prior["player"]["mana"] and now["tick"]==prior["tick"],(prior,now)
            expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("h");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        before=snap();page.keyboard.press("b");expect(shop).to_be_visible()
        expect(shop.get_by_role("button").first).to_be_focused()
        page.keyboard.press("t");expect(score).to_have_count(0);page.keyboard.press("s");page.keyboard.press("a");page.keyboard.press("q")
        expect(shop).to_be_visible();assert_unchanged(before);expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        if baseline:
            page.keyboard.press("b");expect(shop).to_be_visible();assert_unchanged(before)
            click_button(shop.get_by_role("button",name="关闭 Esc"));expect(shop).to_have_count(0)
            canvas.focus();page.keyboard.press("t");expect(score).to_be_visible();page.keyboard.press("t");expect(score).to_be_visible()
            assert_unchanged(before);assert not errors,errors
            return {"viewport":[w,h],"locked":locked,"baseline":True,"BSecondPressFails":True,"TSecondPressFails":True,"pageErrors":errors}
        # Holding the close key may send repeated keydown events; the repeat
        # must never reopen the same dialog after its first keydown closes it.
        page.keyboard.down("b");page.keyboard.down("b");page.keyboard.up("b")
        expect(shop).to_have_count(0);expect(canvas).to_be_focused();assert_unchanged(before)
        page.keyboard.press("s");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
        click_button(page.get_by_test_id("shop-toggle"));expect(shop).to_be_visible();mouse_open=snap()
        page.keyboard.press("b");expect(shop).to_have_count(0);expect(canvas).to_be_focused();assert_unchanged(mouse_open)
        page.keyboard.press("h");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        before_score=snap();page.keyboard.press("t");expect(score).to_be_visible();expect(page.get_by_test_id("scoreboard-close")).to_be_focused()
        page.keyboard.press("b");expect(shop).to_have_count(0);page.keyboard.press("s");page.keyboard.press("q");assert_unchanged(before_score)
        page.keyboard.down("t");page.keyboard.down("t");page.keyboard.up("t")
        expect(score).to_have_count(0);expect(canvas).to_be_focused();assert_unchanged(before_score)
        page.keyboard.press("s");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
        click_button(page.get_by_test_id("scoreboard-toggle"));expect(score).to_be_visible();score_mouse=snap()
        page.keyboard.press("t");expect(score).to_have_count(0);expect(canvas).to_be_focused();assert_unchanged(score_mouse)
        page.keyboard.press("h");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        assert not errors,errors
        return {"viewport":[w,h],"locked":locked,"baseline":False,"BToggle":True,"TToggle":True,"repeatDoesNotReopen":True,"crossKeysAndGameplayBlocked":True,"pointerLockPreserved":True,"keyboardFocusRestoredAfterMouseOpen":True,"nativeHoldAndStopResume":True,"pausedTickUnchanged":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            results=[]
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for locked in [True,False]:
                    result=scenario(b,a.url,w,h,locked,a.baseline);print(json.dumps(result,ensure_ascii=False),flush=True);results.append(result)
            print(json.dumps({"chromium":b.version,"results":results},ensure_ascii=False,indent=2))
        finally:b.close()
if __name__=="__main__":main()
