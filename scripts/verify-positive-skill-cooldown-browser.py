"""Actual positive final skill cooldown must not display 0.0 while native cast rejects."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
CASES=[("guardian","Q","裂地斩",60,5,"point"),("ranger","R","猎手专注",110,30,"self")]

def scenario(b,url,w,h,case,baseline,smooth):
    klass,slot,name,cost,duration,mode=case
    p=b.new_page(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1)
    errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
    def advance_to(t):
        old=snap()["tick"];assert old<=t
        if old<t:p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30,true)",t-old)
        assert snap()["tick"]==t
    def same(a,z):
        assert all(a[k]==z[k] for k in ("tick","timeScale","player","order","camera"))
        assert a["timeScale"]==.5
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").click()
        p.get_by_test_id("hero-"+klass).click();p.get_by_test_id("start-game").click()
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        p.keyboard.press("p");expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=p.get_by_test_id("battle-canvas");button=p.get_by_test_id("ability-"+slot)
        cover=button.locator(".cooldown-cover");banner=p.get_by_test_id("targeting-status")
        p.evaluate("""window.r119Keys=[];window.addEventListener('keydown',e=>window.r119Keys.push({key:e.key,trusted:e.isTrusted}),true)""")
        def cast():
            before=snap();assert before["player"]["alive"]
            expect(button).to_have_attribute("data-readiness","ready");expect(button).to_be_enabled()
            bnd=button.bounding_box();assert bnd
            center=[bnd["x"]+bnd["width"]/2,bnd["y"]+bnd["height"]/2]
            assert button.evaluate("(e,p)=>e.contains(document.elementFromPoint(...p))",center)
            button.click()
            if mode=="point":
                expect(banner).to_contain_text(name)
                state=snap();hero=state["player"]["position"];cam=state["camera"];r=canvas.bounding_box()
                xy=(r["x"]+r["width"]/2+hero["x"]+50-cam["x"],r["y"]+r["height"]/2+hero["y"]+20-cam["y"])
                assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy),xy
                p.mouse.move(*xy);p.wait_for_timeout(140);assert snap()["abilityAim"]["valid"]
                p.mouse.click(*xy)
                expect(banner).to_have_count(0)
            expect(button).to_have_attribute("data-readiness","cooldown");expect(button).to_be_disabled()
            expect(cover).to_have_text(f"{duration:.1f}")
            after=snap();assert before["tick"]==after["tick"] and before["timeScale"]==after["timeScale"]==.5
            assert abs(before["player"]["mana"]-after["player"]["mana"]-cost)<1e-8
            assert before["order"]==after["order"]
            return {"tick":after["tick"],"manaBefore":before["player"]["mana"],"manaAfter":after["player"]["mana"],"cost":cost}
        def text_check(expected):
            expect(button).to_have_attribute("data-readiness","cooldown");expect(button).to_be_disabled();expect(cover).to_have_text(expected)
            title=button.get_attribute("title");aria=button.get_attribute("aria-label")
            assert f"技能尚未冷却 · {expected} 秒" in title and f"技能尚未冷却 · {expected} 秒" in aria
            assert button.get_attribute("data-mana-shortage")=="0"
            geom=cover.evaluate("""e=>{const r=e.getBoundingClientRect(),t=document.createRange();t.selectNodeContents(e);const q=t.getBoundingClientRect(),b=e.closest('button').getBoundingClientRect();return {inside:q.left>=b.left&&q.right<=b.right&&q.top>=b.top&&q.bottom<=b.bottom,button:[b.x,b.y,b.width,b.height],cover:[r.x,r.y,r.width,r.height]}}""")
            assert geom["inside"] and 0<=geom["button"][0] and geom["button"][0]+geom["button"][2]<=w+1 and geom["button"][1]+geom["button"][3]<=h+1
            return {"cover":cover.inner_text(),"title":title,"aria":aria,"geometry":geom}
        assert snap()["seed"]==20260728
        advance_to(30);canvas.focus();p.keyboard.press("Space");p.wait_for_timeout(130)
        initial=cast()
        # Normal countdown precision remains identical, away from final tick.
        advance_to(initial["tick"]+3);normal=text_check(f"{duration-.1:.1f}")
        # Known native fixed timestep: exactly one game tick of nominal
        # cooldown remains. Browser exposes native readiness, not raw float.
        final_tick=initial["tick"]+duration*30-1;advance_to(final_tick)
        expected="0.0" if baseline else "0.1"
        exhausted=text_check(expected)
        before=snap();assert before["player"]["mana"]>=cost
        canvas.focus();p.keyboard.press(slot.lower())
        expect(p.locator(".toast")).to_contain_text(f"{name}还有 {expected} 秒")
        toast=p.locator(".toast").inner_text()
        expect(banner).to_have_count(0);same(before,snap())
        events=p.evaluate("window.r119Keys")
        assert any(x["trusted"] and x["key"].lower()==slot.lower() for x in events)
        # Actual in-battle Help live details at the very same paused native tick.
        p.get_by_role("button",name="打开操作说明").click()
        dialog=p.get_by_role("dialog",name="战场操作");expect(dialog).to_be_visible()
        toggle=dialog.get_by_test_id("ability-guide-toggle-help");toggle.scroll_into_view_if_needed();toggle.click()
        row=dialog.get_by_test_id("ability-guide-row-"+slot);row.scroll_into_view_if_needed()
        expect(row).to_have_attribute("data-readiness","cooldown")
        live=row.locator(".ability-guide-live");expect(live).to_contain_text(f"冷却剩余 {expected} 游戏秒")
        expect(live).to_be_in_viewport()
        assert live.evaluate("e=>{const r=e.getBoundingClientRect();return r.x>=0&&r.right<=innerWidth+1&&e.scrollWidth<=e.clientWidth+1}")
        help_live=live.inner_text();same(before,snap())
        dialog.get_by_role("button",name="返回游戏 Esc").click();expect(dialog).to_have_count(0)
        expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续");same(before,snap())
        # Never change timing or round native cooldown down to ready. Stop
        # at the first actual ready tick (floating remainder may need one more).
        tail=[]
        for t in range(final_tick+1,final_tick+4):
            advance_to(t)
            p.wait_for_function("e=>e.getAttribute('data-readiness')==='ready'||e.getAttribute('data-readiness')==='cooldown'",arg=button.element_handle())
            p.wait_for_timeout(120)
            status=button.get_attribute("data-readiness");tail.append([t,status])
            if status=="ready":break
            assert status=="cooldown"
            text_check(expected)
        expect(button).to_have_attribute("data-readiness","ready");expect(cover).to_have_count(0)
        assert "技能尚未冷却" not in button.get_attribute("title")
        actual=cast()
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"hero":klass,"slot":slot,"initial":initial,"normal":normal,"finalTick":final_tick,"nominalRemaining":1/30,"nativePositiveReadiness":True,"final":exhausted,"toast":toast,"help":help_live,"actualRejectedNoMutation":True,"trustedKey":True,"firstReady":tail,"actualRecast":actual,"pageErrors":errors}
    finally:p.close()

def main():
    a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");a=a.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in SIZES:
                for case in CASES:print(json.dumps(scenario(b,a.url,w,h,case,a.baseline,a.smooth),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
