"""Actual shop gold shortage and passive threshold, native purchase unchanged."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
ITEMS={"blood_fang":("吸血獠牙",760),"wayfarer_stone":("远行符石",1450)}
def scenario(b,url,w,h,smooth,baseline):
    touch=w==390;ctx=b.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1,has_touch=True);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        cv=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");shop=p.get_by_test_id("shop-dialog");opener=p.get_by_test_id("shop-toggle");access=p.get_by_test_id("shop-access-state")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        assert snap()["seed"]==20260728 and snap()["timeScale"]==.5 and p.evaluate("document.pointerLockElement===null") and snap()["player"]["gold"]==650
        assert cv.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        def click(el):el.tap() if touch else el.click()
        def open_shop():click(opener);expect(shop).to_be_visible()
        def close_shop():click(shop.get_by_role("button",name="关闭 B / Esc"));expect(shop).to_have_count(0)
        def same(a,z):assert all(a[k]==z[k] for k in ("tick","player","order","timeScale","camera"))
        def buy(id):return p.get_by_test_id("buy-"+id)
        def geom(el):
            el.scroll_into_view_if_needed();r=el.bounding_box();assert r and r["x"]>=0 and r["x"]+r["width"]<=w+1 and r["y"]>=0 and r["y"]+r["height"]<=h+1
            assert el.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1")
            assert el.evaluate("e=>{const r=e.getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return t===e||e.contains(t)}")
            assert el.evaluate("""e=>{const c=e.closest('.shop-card').getBoundingClientRect(),r=e.getBoundingClientRect(),d=e.closest('.shop-card').querySelector('.shop-item-details').getBoundingClientRect();const over=(a,b)=>Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top));return r.left>=c.left&&r.right<=c.right+1&&r.top>=c.top&&r.bottom<=c.bottom+1&&over(r,d)<1}""")
            return r
        def attempt(id):
            el=buy(id);expect(el).to_be_disabled();r=geom(el);before=snap()
            p.evaluate("window.r138Clicks=[];if(!window.r138Bound){window.r138Bound=true;window.addEventListener('pointerdown',e=>window.r138Clicks.push({trusted:e.isTrusted,type:e.pointerType,target:e.target.closest('button')?.dataset.testid??null}),true)}")
            x,y=r["x"]+r["width"]/2,r["y"]+r["height"]/2
            if touch:p.touchscreen.tap(x,y)
            else:p.mouse.click(x,y)
            p.wait_for_timeout(100);same(before,snap());expect(el).to_be_disabled();events=p.evaluate("window.r138Clicks");assert any(e["trusted"] and e["target"]=="buy-"+id and e["type"]==("touch" if touch else "mouse") for e in events),events;return events
        def shortage(id):
            name,cost=ITEMS[id];g=snap()["player"]["gold"];assert g<cost
            el=buy(id);expect(el).to_be_disabled();want="金币不足" if baseline else "金币不足 · 缺"+str(math.ceil(cost-g))+"金"
            expect(el.locator("small")).to_have_text(want);expect(el).to_have_attribute("title",want);expect(el).to_have_attribute("aria-label",f"{name}，{cost} 金，{want}")
            expect(el.locator("span")).to_have_text(f"{cost} 金");r=geom(el)
            return {"gold":g,"cost":cost,"missing":math.ceil(cost-g),"text":el.inner_text(),"title":el.get_attribute("title"),"aria":el.get_attribute("aria-label"),"geometry":r}
        def reach(g):
            return p.evaluate("""g=>{const t=window.__TRILANE_TEST__;for(let i=0;i<1500;i++){const s=t.snapshot();if(s.player.gold>=g)return s;t.advanceSeconds(1/30,true)}return null}""",g)
        open_shop();expect(access).to_have_attribute("data-status","in-range");before=snap();rows=[shortage("blood_fang"),shortage("wayfarer_stone")];assert rows[0]["missing"]==110 and rows[1]["missing"]==800;same(before,snap())
        rejected=attempt("blood_fang");attempt("wayfarer_stone")
        near=reach(759);assert near and near["player"]["gold"]==759 and near["player"]["alive"] and near["player"]["inventory"]==[]
        p.wait_for_timeout(150);rows.append(shortage("blood_fang"));assert rows[-1]["missing"]==1
        attempt("blood_fang");p.wait_for_timeout(250);same(near,snap())
        ready=reach(760);assert ready and ready["player"]["gold"]==760 and 0<ready["tick"]-near["tick"]<=11
        blood=buy("blood_fang");expect(blood).to_be_enabled();expect(blood).to_have_attribute("title","购买 吸血獠牙");expect(blood).to_have_attribute("aria-label","吸血獠牙，760 金，可购买");expect(blood.locator("small")).to_have_count(0);geom(blood)
        before=snap();click(blood);after=snap();assert before["player"]["gold"]-after["player"]["gold"]==760 and after["player"]["gold"]==0 and after["player"]["inventory"]==["blood_fang"] and after["tick"]==before["tick"]
        assert after["player"]["stats"]["attackDamage"]-before["player"]["stats"]["attackDamage"]==12 and abs(after["player"]["stats"]["lifeSteal"]-before["player"]["stats"]["lifeSteal"]-.12)<1e-7
        rows.append(shortage("blood_fang"));rows.append(shortage("wayfarer_stone"));assert rows[-2]["missing"]==760 and rows[-1]["missing"]==1450
        close_shop();r=mm.bounding_box();pt=(r["x"]+math.floor(1000/3200*r["width"]+.5),r["y"]+math.floor(1500/2200*r["height"]+.5))
        assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt)
        if touch:click(p.get_by_test_id("move-target-toggle"));p.touchscreen.tap(*pt)
        else:p.mouse.click(*pt,button="right")
        assert snap()["order"]["type"]=="move";p.evaluate("window.__TRILANE_TEST__.advanceSeconds(8)");assert snap()["player"]["alive"]
        open_shop();expect(access).to_have_attribute("data-status","out-of-range")
        for id,(name,cost) in ITEMS.items():
            el=buy(id);expect(el).to_be_disabled();expect(el).to_have_attribute("title","必须在己方基地商店范围内购买");expect(el).to_have_attribute("aria-label",f"{name}，{cost} 金，必须在己方基地商店范围内购买");expect(el.locator("small")).to_have_count(0);attempt(id)
        assert not errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"rows":rows,"initialGold":650,"nativeBeforeThreshold":near["tick"],"nativeThreshold":ready["tick"],"actualPaid":760,"actualInventory":after["player"]["inventory"],"attackGain":12,"lifeStealGain":.12,"disabledActualInputs":rejected,"outOfRangePriorityPreserved":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in SIZES:print("R138_RESULT "+json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
