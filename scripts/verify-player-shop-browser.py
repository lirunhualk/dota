"""Real shop rejection baseline and explicit ordinary return/purchase flow."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
HOME={"x":245,"y":1970};SHOP_RADIUS=360

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(n):return page.evaluate("seconds=>{window.__TRILANE_TEST__.advanceSeconds(seconds);return window.__TRILANE_TEST__.snapshot()}",n)
        def distance(s):return math.hypot(s["player"]["position"]["x"]-HOME["x"],s["player"]["position"]["y"]-HOME["y"])
        def shop():
            page.get_by_test_id("shop-toggle").click();expect(page.get_by_test_id("shop-dialog")).to_be_visible()
        def close():
            page.keyboard.press("Escape");expect(page.get_by_test_id("shop-dialog")).to_have_count(0)
        access=page.get_by_test_id("shop-access-state");pot=page.get_by_test_id("buy-renewal_tonic");return_btn=page.get_by_test_id("return-to-shop")
        shop();expect(pot).to_be_enabled();expect(page.get_by_test_id("buy-wayfarer_stone")).to_be_disabled()
        if not baseline:expect(access).to_have_attribute("data-status","in-range");expect(return_btn).to_have_count(0)
        close()
        mm=page.get_by_test_id("minimap").bounding_box();assert mm
        page.mouse.click(mm["x"]+mm["width"]*1000/3200,mm["y"]+mm["height"]*1500/2200,button="right")
        page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
        out=advance(8);assert out["player"]["alive"] and distance(out)>SHOP_RADIUS,out["player"]
        shop();gold=snap()["player"]["gold"]
        if baseline:
            expect(access).to_have_count(0);expect(pot).to_be_enabled();expect(return_btn).to_have_count(0)
            pot.click();assert snap()["player"]["gold"]==gold
            expect(page.locator(".toast")).to_contain_text("必须在己方基地商店范围内购买")
            assert not errors,errors
            return {"viewport":[w,h],"baseline":True,"distance":distance(out),"invalidButtonEnabled":True,"actualPurchaseRejected":True,"pageErrors":errors}
        expect(access).to_have_attribute("data-status","out-of-range");expect(access).to_contain_text(f"距边界 {math.ceil(distance(out)-SHOP_RADIUS)}")
        expect(pot).to_be_disabled();expect(return_btn).to_be_visible()
        # Explicit return creates only ordinary move to actual fountain; no
        # teleport, automatic purchase, or change to camera when paused.
        before=snap();return_btn.click();expect(page.get_by_test_id("shop-dialog")).to_have_count(0)
        after=snap();assert after["order"]=={"type":"move","destination":HOME},after["order"]
        assert after["player"]["position"]==before["player"]["position"] and after["player"]["gold"]==gold
        assert after["camera"]==before["camera"],(after["camera"],before["camera"])
        page.get_by_test_id("battle-canvas").focus();page.keyboard.press("s");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
        shop();return_btn.click();expect(page.get_by_test_id("shop-dialog")).to_have_count(0)
        assert snap()["order"]["type"]=="move"
        # Shop open while hero is returning: the same button becomes enabled
        # only at the true range boundary, without reopening or auto-buying.
        shop();expect(pot).to_be_disabled()
        for _ in range(15):
            now=advance(1)
            if distance(now)<=SHOP_RADIUS:break
        assert distance(now)<=SHOP_RADIUS and now["player"]["alive"],now["player"]
        expect(access).to_have_attribute("data-status","in-range");expect(pot).to_be_enabled();expect(return_btn).to_have_count(0)
        purchase_before=snap()["player"]["gold"];pot.click();purchase_after=snap()["player"]["gold"]
        assert purchase_before-purchase_after==125,(purchase_before,purchase_after)
        assert not errors,errors
        return {"viewport":[w,h],"baseline":False,"outDistance":distance(out),"inDistance":distance(now),"invalidButtonDisabled":True,"ordinaryReturnCancelable":True,"liveShopEnabledAtBoundary":True,"actualPurchaseCost":purchase_before-purchase_after,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            sizes=[(1368,912)] if a.baseline else [(1368,912),(1024,768),(390,844)]
            print(json.dumps({"chromium":b.version,"results":[scenario(b,a.url,w,h,a.baseline) for w,h in sizes]},ensure_ascii=False,indent=2))
        finally:b.close()
if __name__=="__main__":main()
