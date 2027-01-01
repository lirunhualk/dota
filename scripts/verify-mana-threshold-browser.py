"""Real HUD mana threshold agrees with native skill affordability."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

COST={"Q":60,"W":75,"E":70,"R":125}
COOLDOWN={"Q":5,"W":10,"E":12,"R":32}
HOME={"x":245,"y":1970}

def scenario(browser,url,w,h,baseline,smooth):
    page=browser.new_page(viewport={"width":1368,"height":912},device_scale_factor=2 if smooth else 1);errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");
        if smooth:page.get_by_test_id("display-quality-menu").click()
        page.get_by_test_id("hero-guardian").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(n):return page.evaluate("n=>{window.__TRILANE_TEST__.advanceSeconds(n);return window.__TRILANE_TEST__.snapshot()}",n)
        def tick(n):
            old=snap()["tick"];assert old<=n
            if old<n:advance((n-old)/30)
            assert snap()["tick"]==n
        def button(k):return page.get_by_test_id("ability-"+k)
        def cost(k):return page.get_by_test_id("ability-mana-cost-"+k)
        def reason(k):return page.get_by_test_id("ability-readiness-"+k)
        def check_ready(k):
            expect(button(k)).to_be_enabled()
            expect(button(k)).to_have_attribute("data-readiness","ready")
            expect(cost(k)).to_have_text(str(COST[k]))
            expect(cost(k)).to_be_visible()
            assert button(k).get_attribute("data-mana-shortage")=="0"
            cb=cost(k).bounding_box();kb=button(k).locator(".ability-key").bounding_box();bb=button(k).bounding_box()
            assert cb and kb and bb and cb["x"]>=kb["x"]+kb["width"] and cb["x"]+cb["width"]<=bb["x"]+bb["width"]+1,(cb,kb,bb)
            assert cost(k).evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        def recenter():
            canvas.focus();page.keyboard.press("Space");page.wait_for_timeout(140)
        def cast(k):
            old=snap();check_ready(k)
            button(k).click()
            if k in ("Q","R"):
                expect(page.get_by_test_id("targeting-status")).to_be_visible()
                s=snap();p=s["player"]["position"];c=s["camera"];r=canvas.bounding_box()
                xy=(r["x"]+r["width"]/2+p["x"]+50-c["x"],r["y"]+r["height"]/2+p["y"]+20-c["y"])
                assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,p,c)
                page.mouse.move(*xy);page.wait_for_timeout(140)
                assert snap()["abilityAim"]["valid"],snap()["abilityAim"]
                page.mouse.click(*xy)
            page.wait_for_timeout(120)
            after=snap();assert abs(old["player"]["mana"]-after["player"]["mana"]-COST[k])<1e-8,(k,old["player"],after["player"])
            expect(button(k)).to_be_disabled();expect(button(k).locator(".cooldown-cover")).to_have_text(f"{COOLDOWN[k]:.1f}")
            expect(button(k)).to_have_attribute("data-readiness","cooldown")
            expect(cost(k)).to_have_text(str(COST[k]));expect(cost(k)).to_be_visible()
            return after
        mana_bar=page.locator(".hero-status .status-bar.mana")
        mana_text=mana_bar.locator("b")
        hp_text=page.locator(".hero-status .status-bar:not(.mana) b")
        def read_mana():
            s=snap();raw=s["player"]["mana"];maximum=round(s["player"]["stats"]["maxMana"])
            expected=math.ceil(raw) if baseline else math.floor(raw)
            expect(mana_text).to_have_text(f"{expected} / {maximum}")
            expect(mana_text).to_be_visible()
            expect(hp_text).to_have_text(f'{math.ceil(s["player"]["health"])} / {round(s["player"]["stats"]["maxHealth"])}')
            geom=mana_bar.evaluate("""e=>{const r=e.getBoundingClientRect(),b=e.querySelector('b'),t=document.createRange();t.selectNodeContents(b);const q=t.getBoundingClientRect();return {inside:q.left>=r.left&&q.right<=r.right&&q.top>=r.top-1&&q.bottom<=r.bottom+1,bar:[r.x,r.y,r.width,r.height],width:parseFloat(e.querySelector('span').style.width)}}""")
            assert geom["inside"] and abs(geom["width"]-100*raw/s["player"]["stats"]["maxMana"])<.001,geom
            assert 0<=geom["bar"][0] and geom["bar"][0]+geom["bar"][2]<=w+1
            return {"tick":s["tick"],"mana":raw,"display":expected,"max":maximum,"hp":hp_text.inner_text(),"geometry":geom}
        page.mouse.move(550,410)
        tick(30);box=mm.bounding_box();assert (box["width"],box["height"])==(204,142)
        page.mouse.click(box["x"]+math.floor(700/3200*204+.5),box["y"]+math.floor(1600/2200*142+.5),button="right")
        assert snap()["order"]["type"]=="move"
        tick(150);s=snap();assert math.hypot(s["player"]["position"]["x"]-HOME["x"],s["player"]["position"]["y"]-HOME["y"])>360
        assert s["player"]["mana"]==330
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(120);recenter()
        full=read_mana();assert full["mana"]==330 and full["display"]==330
        for k in COST:check_ready(k)
        integer_mana=[]
        for k in COST:
            cast(k);record=read_mana();assert record["mana"]==record["display"];integer_mana.append(record)
        assert [r["mana"] for r in integer_mana]==[270,195,125,0]
        dry=read_mana();assert dry["mana"]==0 and dry["display"]==0 and dry["tick"]==150
        tick(306);s=snap();assert 0<s["player"]["mana"]<59
        expect(button("Q")).to_have_attribute("data-readiness","mana")
        expect(button("Q")).to_be_disabled()
        page.get_by_test_id("shop-toggle").click();expect(page.get_by_test_id("return-to-shop")).to_be_visible()
        page.get_by_test_id("return-to-shop").click();expect(page.get_by_test_id("shop-dialog")).to_have_count(0)
        assert snap()["order"]=={"type":"move","destination":HOME}
        # Fixed exact native per-tick advancement (no state injection, no alternate seed).
        for _ in range(450):
            old=snap();mana=old["player"]["mana"];assert old["player"]["alive"] and old["timeScale"]==.5
            if mana>=59:break
            advance(1/30)
            assert snap()["tick"]==old["tick"]+1
        below=read_mana()
        assert 59<below["mana"]<60,(below,"native path did not expose fractional threshold")
        expect(button("Q")).to_have_attribute("data-readiness","mana")
        expect(button("Q")).to_be_disabled();expect(reason("Q")).to_have_text("缺1蓝")
        shortage=float(button("Q").get_attribute("data-mana-shortage"))
        assert abs(shortage-(60-below["mana"]))<1e-8
        # A trusted key really asks the native rule, not just the disabled DOM button.
        recenter();old=snap();canvas.focus();page.keyboard.press("q")
        expect(page.locator(".toast")).to_contain_text("法力不足")
        expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        new=snap();assert all(new[k]==old[k] for k in ("tick","timeScale","order","player"))
        assert read_mana()["display"]==(60 if baseline else 59)
        for _ in range(3):
            old=snap()
            if old["player"]["mana"]>=60:break
            advance(1/30);assert snap()["tick"]==old["tick"]+1
        ready=read_mana();assert ready["mana"]>=60 and ready["display"]>=60
        recenter();check_ready("Q");after=cast("Q")
        spent=read_mana();assert abs(ready["mana"]-spent["mana"]-60)<1e-8
        assert after["tick"]==ready["tick"]
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"full":full,"integerMana":integer_mana,"dry":dry,"below":below,"shortage":shortage,"actualRejectedQ":True,"ready":ready,"spent":spent,"actualRecoveredQCost":60,"pageErrors":errors}
    finally:page.close()
def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(b,a.url,w,h,a.baseline,a.smooth),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
