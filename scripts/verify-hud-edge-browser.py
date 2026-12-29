"""Real pointer-lock and unlocked HUD-edge versus exposed battlefield scrolling."""
import argparse,json
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,locked,baseline):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def point(x,y):
            x,y=round(x),round(y)
            if locked:
                cur=snap()["cursor"]
                page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cur["x"],y-cur["y"]])
            else:page.mouse.move(x,y)
            page.wait_for_function("([x,y])=>{const p=window.__TRILANE_TEST__.snapshot().cursor;return p&&Math.abs(p.x-x)<=1&&Math.abs(p.y-y)<=1}",arg=[x,y],timeout=2000)
            page.wait_for_timeout(100)
            cur=snap()["cursor"];assert cur and abs(cur["x"]-x)<=1 and abs(cur["y"]-y)<=1,(locked,x,y,cur)
        def click(x,y):
            point(x,y)
            if locked:page.mouse.down();page.mouse.up()
            else:page.mouse.click(x,y)
        if locked:
            # Same actual lock + relative CDP event normalization as the original test.
            page.mouse.move(0,0);page.wait_for_timeout(100);point(w/2,h/2)
        else:
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            # A released pointer may still have its last OS coordinate. Two
            # distinct trusted positions ensure a fresh actual mousemove.
            page.mouse.move(2,2);point(w/2,h/2)
        mm=page.get_by_test_id("minimap").bounding_box();assert mm
        def center():
            click(mm["x"]+.5*mm["width"],mm["y"]+.5*mm["height"])
            page.wait_for_timeout(150);c=snap()["camera"]
            assert abs(c["x"]-1600)<50 and abs(c["y"]-1100)<50,c
        def hit(x,y,selector):
            return page.evaluate("([x,y,selector])=>!!document.elementFromPoint(x,y)?.closest(selector)",[x,y,selector])
        center()
        panel=page.get_by_role("region",name="物品栏").bounding_box();assert panel
        x=round(panel["x"]+panel["width"]/2);y=round(panel["y"]+panel["height"]-3)
        assert h-28<=y<h and hit(x,y,'[aria-label="物品栏"]'),(w,h,x,y,panel)
        point(x,y);before=snap()["camera"];page.wait_for_timeout(550);after=snap()["camera"]
        bottom=after["y"]-before["y"]
        assert bottom>25 if baseline else abs(bottom)<2,("bottom HUD",w,h,locked,before,after)
        if not baseline:
            page.get_by_test_id("battle-canvas").focus();page.keyboard.down("ArrowUp");page.wait_for_timeout(350);page.keyboard.up("ArrowUp")
            assert snap()["camera"]["y"]<after["y"]-100,("keyboard unavailable over HUD",after,snap()["camera"])
        center();top=page.locator(".topbar").bounding_box();assert top
        tx=round(top["x"]+top["width"]/2);ty=round(top["y"]+3)
        assert 0<=ty<28 and hit(tx,ty,'.topbar'),(w,h,tx,ty,top)
        point(tx,ty);before=snap()["camera"];page.wait_for_timeout(550);after=snap()["camera"]
        upper=before["y"]-after["y"]
        assert upper>25 if baseline else abs(upper)<2,("top HUD",w,h,locked,before,after)
        # User's original edge-scroll behavior remains on exposed battlefield.
        center();assert hit(w//2,h-1,'[data-testid="battle-canvas"]')
        point(w//2,h-1);before=snap()["camera"];page.wait_for_timeout(400);after=snap()["camera"]
        outer=after["y"]-before["y"];assert outer>100,("true battlefield edge",w,h,locked,before,after)
        if not baseline:
            point(x,y);page.get_by_test_id("battle-canvas").focus();page.keyboard.press("Space")
            page.wait_for_timeout(80);assert snap()["camera"]["x"]<max(w/2,415)+10
            # Actual HUD left click still opens the shop; this also checks the
            # pre-existing native pointer-lock button routing.
            b=page.get_by_test_id("shop-toggle").bounding_box();assert b
            click(b["x"]+b["width"]/2,b["y"]+b["height"]/2);expect(page.get_by_test_id("shop-dialog")).to_be_visible()
        assert not errors,errors
        return {"viewport":[w,h],"locked":locked,"baseline":baseline,"bottomHudDisplacement":bottom,"topHudDisplacement":upper,"exposedBattlefieldDisplacement":outer,"keyboardAndFollowPreserved":not baseline,"actualShopClick":not baseline,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            sizes=[(1368,912),(1024,768),(390,844)]
            results=[]
            for w,h in sizes:
                for locked in [True,False]:
                    result=scenario(b,a.url,w,h,locked,a.baseline)
                    print(json.dumps(result,ensure_ascii=False),flush=True);results.append(result)
            print(json.dumps({"chromium":b.version,"results":results},ensure_ascii=False,indent=2))
        finally:b.close()
if __name__=="__main__":main()
