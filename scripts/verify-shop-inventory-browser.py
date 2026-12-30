"""Actual fountain purchase and read-only ownership, even outside shop."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline,smooth):
    ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap()
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        assert p.evaluate("document.pointerLockElement===null")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        shop=p.get_by_test_id("shop-toggle");dialog=p.get_by_test_id("shop-dialog");roster=p.get_by_test_id("shop-owned-inventory")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def fixed():return {k:snap()[k] for k in ["tick","player","order","time","timeScale"]}
        def open_shop():shop.tap();expect(dialog).to_be_visible()
        def close_shop():dialog.get_by_role("button",name="关闭 B / Esc").tap();expect(dialog).to_have_count(0)
        def advance(n):p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n)",n);p.wait_for_timeout(150)
        def verify_inventory(ids,names):
            state=fixed();assert state["player"]["inventory"]==ids
            expect(dialog.locator(".modal-header")).to_contain_text(f"物品栏 {len(ids)}/6")
            if baseline:
                expect(roster).to_have_count(0)
                assert dialog.locator("[data-owned-count]").count()==0
            else:
                expect(roster).to_be_visible()
                assert roster.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                slots=roster.locator("[data-slot]");assert slots.count()==6
                actual=slots.evaluate_all("es=>es.map(e=>[e.dataset.itemId,e.textContent.trim()])")
                assert actual==[[id,name] for id,name in zip(ids,names)]+[["","空"]] * (6-len(ids)),actual
                for id in ["ironwood_blade","watchers_plate","wind_boots","sage_orb","blood_fang","swift_gloves","wayfarer_stone","renewal_tonic"]:
                    el=dialog.get_by_test_id("buy-"+id).locator("xpath=..").locator("[data-owned-count]")
                    if id=="renewal_tonic":expect(el).to_have_count(0)
                    else:
                        expect(el).to_have_attribute("data-owned-count",str(ids.count(id)))
                        expect(el).to_contain_text(f"已拥有 {ids.count(id)}")
                box=roster.bounding_box();hdr=dialog.locator(".modal-header").bounding_box();grid=dialog.locator(".shop-grid").bounding_box()
                assert box and hdr and grid and box["y"]>=hdr["y"]+hdr["height"]-1 and box["y"]+box["height"]<=grid["y"]+1
                assert dialog.evaluate("e=>e.scrollWidth<=e.clientWidth+2")
                # The first owned/empty cell is not a purchase or command control.
                # A real touch at its exact center must not spend or move.
                slot=slots.first;slot.scroll_into_view_if_needed();slot.tap();p.wait_for_timeout(100)
                expect(dialog).to_be_visible()
            assert fixed()==state
        open_shop();verify_inventory([],[])
        ids=[];names=[];purchases=[]
        for id,name,cost in [("ironwood_blade","铁木战刃",420),("ironwood_blade","铁木战刃",420),("renewal_tonic","再生药剂",125),("wind_boots","疾风长靴",480)]:
            buy=p.get_by_test_id("buy-"+id)
            for _ in range(20):
                if snap()["player"]["gold"]>=cost:break
                advance(20)
            expect(buy).to_be_enabled();buy.scroll_into_view_if_needed();before=fixed();buy.tap();p.wait_for_timeout(160);after=fixed()
            assert before["player"]["gold"]-after["player"]["gold"]==cost and before["tick"]==after["tick"]
            if id!="renewal_tonic":ids.append(id);names.append(name)
            purchases.append([id,cost,after["player"]["inventory"]])
            dialog.evaluate("e=>e.scrollTop=0");p.wait_for_timeout(150);verify_inventory(ids,names)
        close_shop()
        hud=p.locator(".inventory-grid");assert hud.locator(".filled").count()==3
        assert hud.is_visible()==(w>600)
        mm=p.get_by_test_id("minimap");m=p.get_by_test_id("move-target-toggle")
        m.tap();box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*.58,box["y"]+box["height"]*.51)
        assert snap()["order"]["type"]=="move";advance(8)
        open_shop();expect(p.get_by_test_id("shop-access-state")).to_have_attribute("data-status","out-of-range")
        verify_inventory(ids,names)
        for id in ["ironwood_blade","wind_boots","renewal_tonic"]:expect(p.get_by_test_id("buy-"+id)).to_be_disabled()
        close_shop()
        # Native actual ability interaction remains available after reading roster.
        q=p.get_by_test_id("ability-Q");q.tap();expect(p.get_by_test_id("targeting-status")).to_contain_text("贯风箭")
        q.tap();expect(p.get_by_test_id("targeting-status")).to_have_count(0)
        assert snap()["player"]["inventory"]==ids and not errors
        print(json.dumps({"w":w,"h":h,"smooth":smooth,"baseline":baseline,"hudVisible":hud.is_visible(),"purchases":purchases,"outsideInventory":ids,"rosterPresent":not baseline,"noStateMutation":True,"nativeQStillUsable":True},ensure_ascii=False))
    finally:ctx.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,args.url,w,h,args.baseline,args.smooth)
        b.close()
