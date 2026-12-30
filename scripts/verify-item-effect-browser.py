"""Real fountain purchases: quantified preview versus actual native settlement."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

COST={"renewal_tonic":125,"swift_gloves":510,"watchers_plate":560,"wind_boots":480,"ironwood_blade":420,"sage_orb":620,"blood_fang":760,"wayfarer_stone":1450}

def scenario(browser,url,w,h,klass,items,baseline,injured=False):
    page=browser.new_page(viewport={"width":1368 if injured else w,"height":912 if injured else h})
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-"+klass).click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        page.mouse.move(w*.42,h*.44);page.mouse.move(w*.5,h*.5)
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(n):page.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n)",n);return snap()
        def tick(n):
            before=snap()["tick"];assert before<=n
            if before<n:advance((n-before)/30)
            assert snap()["tick"]==n,snap()["tick"]
        def shop():
            page.get_by_test_id("shop-toggle").click();expect(page.get_by_test_id("shop-dialog")).to_be_visible()
        dialog=page.get_by_test_id("shop-dialog")
        if injured:
            # Real same seed20260728 path and actual combat damage, not HP
            # mutation. Return via the existing native fountain command.
            tick(30);mm=page.get_by_test_id("minimap").bounding_box()
            assert (mm["width"],mm["height"])==(204,142)
            page.mouse.click(mm["x"]+math.floor(1460/3200*204+.5),mm["y"]+math.floor(1160/2200*142+.5),button="right")
            tick(255);page.get_by_test_id("battle-canvas").focus();page.keyboard.press("h")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
            tick(294);assert snap()["player"]["health"]<660
            page.set_viewport_size({"width":w,"height":h})
            shop();page.get_by_test_id("return-to-shop").click();expect(dialog).to_have_count(0)
            assert snap()["order"]=={"type":"move","destination":{"x":245,"y":1970}}
            tick(459);assert snap()["player"]["alive"] and snap()["player"]["health"]<360,snap()["player"]
            shop();expect(page.get_by_test_id("shop-access-state")).to_have_attribute("data-status","in-range")
        else:shop()
        results=[]
        for id in items:
            button=page.get_by_test_id("buy-"+id);card=button.locator("xpath=..");effect=page.get_by_test_id("item-effect-"+id)
            assert card.count()==1
            before_wait=snap()["player"]
            if baseline:
                expect(effect).to_have_count(0)
                if id=="swift_gloves":expect(card).to_contain_text("提高攻击速度。")
            else:
                effect.scroll_into_view_if_needed();expect(effect).to_be_visible()
                # Rendering or scrolling a hypothetical preview cannot buy,
                # spend, heal, move or alter inventory, even while disabled.
                assert snap()["player"]==before_wait
                expect(effect).to_have_attribute("data-eligible","true" if before_wait["gold"]>=COST[id] else "false")
                assert dialog.evaluate("e=>e.scrollWidth<=e.clientWidth+2"),"shop horizontal overflow"
            if before_wait["gold"]<COST[id]:
                expect(button).to_be_disabled()
                for _ in range(30):
                    current=advance(20)
                    if current["player"]["gold"]>=COST[id]:break
                    assert current["player"]["alive"] and current["status"]=="playing"
            expect(button).to_be_enabled()
            before=snap();player=before["player"];rows={}
            if baseline:
                rows={};heal_preview=None
            else:
                expect(effect).to_have_attribute("data-eligible","true")
                if id=="renewal_tonic":
                    heal_preview=float(effect.get_attribute("data-effective-heal"))
                    assert 0<=heal_preview<=300
                    if heal_preview==0:expect(effect).to_contain_text("仍耗")
                else:
                    rows=effect.locator("[data-stat]").evaluate_all("""es=>Object.fromEntries(es.map(e=>[e.dataset.stat,[Number(e.dataset.before),Number(e.dataset.after)]]))""")
                    assert rows,rows
                    for k,(old,new) in rows.items():
                        assert abs(old-player["stats"][k])<1e-8 and new!=old,(k,old,new,player["stats"])
                    if id=="swift_gloves":expect(effect).to_contain_text("不含临时效果")
                    heal_preview=None
                box=effect.bounding_box();cb=card.bounding_box();bb=button.bounding_box()
                assert box and cb and bb and box["x"]>=cb["x"] and box["x"]+box["width"]<=bb["x"]+1,(box,cb,bb)
                assert effect.evaluate("e=>e.scrollWidth<=e.clientWidth+2"),"effect horizontal overflow"
            button.click()
            page.wait_for_timeout(140);after=snap();pafter=after["player"]
            assert player["gold"]-pafter["gold"]==COST[id] and before["tick"]==after["tick"],(player,pafter)
            dh=pafter["health"]-player["health"];dm=pafter["mana"]-player["mana"]
            if id=="renewal_tonic":
                expected=0 if not injured else min(300,660-player["health"])
                assert abs(dh-expected)<1e-7,(dh,expected)
                if not baseline:
                    assert abs(dh-heal_preview)<1e-7 and pafter["inventory"]==player["inventory"]
                    assert pafter["stats"]==player["stats"]
            else:
                assert page.locator(".item-slot.filled").count()>=1
                if not baseline:
                    changed={k:[v,pafter["stats"][k]] for k,v in player["stats"].items() if v!=pafter["stats"][k]}
                    assert set(rows)==set(changed),(rows,changed)
                    for k,(a,b) in rows.items():assert abs(b-changed[k][1])<1e-8,(k,b,changed)
                    assert pafter["inventory"]==player["inventory"]+[id]
                    assert abs(dh-max(0,pafter["stats"]["maxHealth"]-player["stats"]["maxHealth"]))<1e-7
                    assert abs(dm-max(0,pafter["stats"]["maxMana"]-player["stats"]["maxMana"]))<1e-7
            results.append({"id":id,"time":after["time"],"goldBefore":player["gold"],"goldAfter":pafter["gold"],"healthGain":dh,"manaGain":dm,
                            "rows":rows,"previewExists":not baseline,"healPreview":heal_preview})
        assert not errors,errors
        return {"viewport":[w,h],"hero":klass,"injured":injured,"baseline":baseline,"purchases":results,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    cases=[(1368,912,"ranger",["renewal_tonic","swift_gloves","swift_gloves"],False),
           (1024,768,"guardian",["watchers_plate","wind_boots","ironwood_blade"],False),
           (390,844,"arcanist",["sage_orb","blood_fang"],False),
           (390,844,"arcanist",["wayfarer_stone"],False),
           (1024,768,"ranger",["renewal_tonic","renewal_tonic"],True)]
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h,klass,items,injured in cases:
                print(json.dumps(scenario(b,a.url,w,h,klass,items,a.baseline,injured),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
