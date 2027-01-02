"""R143 exact real basic ordinary attack profile, selection and in-game help."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
STATS={"guardian":(58,1.25),"ranger":(310,1.08),"arcanist":(285,1.35)}
def close(a,b):assert abs(a-b)<1e-7,(a,b)
def scenario(b,url,w,h,smooth,hero,baseline):
    ctx=b.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1,has_touch=True);p=ctx.new_page();errors=[];p.on("pageerror",lambda x:errors.append(str(x)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-"+hero).tap()
        rng,interval=STATS[hero]
        profileReads=[];profileGeometry=[]
        def guide(loc,r,i,extra=False):
            toggle=p.get_by_test_id("ability-guide-toggle-"+loc)
            if toggle.get_attribute("aria-expanded")!="true":toggle.tap()
            panel=p.get_by_test_id("ability-guide-"+loc);expect(panel).to_be_visible()
            for k in "QWER":expect(panel.get_by_test_id("ability-guide-row-"+k)).to_be_visible()
            if baseline:
                assert panel.get_by_test_id("ordinary-attack-profile").count()==0
                txt=panel.inner_text();assert "普攻射程" not in txt and "基础攻击间隔" not in txt,(loc,hero,txt)
            else:
                profile=panel.get_by_test_id("ordinary-attack-profile");expect(profile).to_be_visible()
                expect(profile).to_have_attribute("data-profile-source","initial" if loc=="menu" else "current")
                close(float(profile.get_attribute("data-attack-range")),r);close(float(profile.get_attribute("data-attack-interval")),i)
                expect(profile.locator("strong")).to_have_text("普通攻击 · "+("初始基础属性" if loc=="menu" else "当前基础属性（含装备）"))
                expect(profile.locator("p")).to_have_text(f"普攻射程 {r} · 基础攻击间隔 {i:.2f} 游戏秒")
                expect(profile.locator("small")).to_have_text("射程按双方边缘计算；不含临时效果，不是当前剩余冷却或命中保证。")
                profileReads.append({"location":loc,"range":r,"interval":i,"text":profile.inner_text()})
                layouts=[(w,h)] if not extra else [(w,h),(320,720),(390,550),(1024,500),(1368,500),(w,h)]
                for sw,sh in layouts:
                    if p.viewport_size!={"width":sw,"height":sh}:p.set_viewport_size({"width":sw,"height":sh});p.wait_for_timeout(140)
                    profile.scroll_into_view_if_needed()
                    expect(profile).to_be_in_viewport()
                    geom=profile.evaluate("""e=>{const R=x=>{const q=x.getBoundingClientRect();return {left:q.left,right:q.right,top:q.top,bottom:q.bottom}};const a=R(e);let texts=[];for(const x of e.querySelectorAll('strong,p,small')){const r=document.createRange();r.selectNodeContents(x);for(const q of r.getClientRects())texts.push({left:q.left,right:q.right,top:q.top,bottom:q.bottom})}const overlap=(b,c)=>Math.max(0,Math.min(b.right,c.right)-Math.max(b.left,c.left))*Math.max(0,Math.min(b.bottom,c.bottom)-Math.max(b.top,c.top));const rows=[...e.parentElement.querySelectorAll('[data-testid^=ability-guide-row-]')].map(R);return {box:a,texts,inside:a.left>=-1&&a.right<=innerWidth+1&&a.top>=-1&&a.bottom<=innerHeight+1&&texts.every(q=>q.left>=a.left-.5&&q.right<=a.right+.5&&q.top>=a.top-.5&&q.bottom<=a.bottom+.5),qwerOverlap:rows.reduce((n,b)=>n+overlap(a,b),0),qwerRows:rows.length,hit:e.contains(document.elementFromPoint((a.left+a.right)/2,(a.top+a.bottom)/2)),clip:e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1}}""")
                    assert geom["inside"] and geom["qwerOverlap"]==0 and geom["qwerRows"]==4 and geom["hit"] and not geom["clip"],geom
                    before=p.evaluate("window.__TRILANE_TEST__.snapshot()")
                    box=profile.bounding_box();p.touchscreen.tap(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
                    if loc=="menu":assert p.evaluate("window.__TRILANE_TEST__.snapshot()") is None;expect(p.get_by_test_id("hero-"+hero)).to_have_attribute("aria-pressed","true")
                    else:
                        after=p.evaluate("window.__TRILANE_TEST__.snapshot()");assert all(before[k]==after[k] for k in ("tick","player","order","timeScale")) and after["attackAim"] is None and after["abilityAim"] is None
                    control=p.get_by_test_id("start-game") if loc=="menu" else p.get_by_role("button",name="返回游戏 Esc")
                    control.scroll_into_view_if_needed()
                    assert control.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}"),control.bounding_box()
                    profileGeometry.append({"location":loc,"viewport":[sw,sh],**geom,"adjacentControlHit":True})
                return "\n".join(panel.get_by_test_id("ability-guide-row-"+k).inner_text() for k in "QWER")
            return panel.inner_text()
        selection=guide("menu",rng,interval)
        p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        s=snap();assert s["seed"]==20260728 and s["timeScale"]==.5 and not s["pointerLocked"];assert s["player"]["alive"]
        close(s["player"]["stats"]["attackRange"],rng);close(s["player"]["stats"]["attackInterval"],interval)
        cv=p.get_by_test_id("battle-canvas");assert cv.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        def open_help():p.get_by_role("button",name="打开操作说明").tap();expect(p.get_by_role("dialog",name="战场操作")).to_be_visible()
        def close_help():p.get_by_role("button",name="返回游戏 Esc").tap();expect(p.get_by_role("dialog",name="战场操作")).to_have_count(0)
        def same(a,z):assert all(a[k]==z[k] for k in ("tick","player","order","timeScale"))
        open_help();help0=guide("help",rng,interval);close_help();same(s,snap())
        p.get_by_test_id("attack-move-toggle").tap()
        box=cv.bounding_box();center=(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
        assert cv.evaluate("(e,p)=>document.elementFromPoint(...p)===e",center);p.mouse.move(*center)
        p.wait_for_function("window.__TRILANE_TEST__.snapshot().attackAim?.status==='ground'")
        g=snap()["attackAim"];assert g["target"] is None;close(g["bodyRange"],rng+25);close(g["centerRange"],rng+25)
        p.get_by_test_id("attack-move-toggle").tap();assert snap()["attackAim"] is None and snap()["order"]==s["order"]
        mm=p.get_by_test_id("minimap");m=mm.bounding_box();mappt=(m["x"]+math.floor(2080/3200*m["width"]+.5),m["y"]+math.floor(815/2200*m["height"]+.5))
        assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",mappt)
        if w==390:p.touchscreen.tap(*mappt)
        else:p.mouse.click(*mappt)
        p.wait_for_timeout(150)
        cam=snap()["camera"];pt=(box["x"]+2080-cam["x"]+box["width"]/2,box["y"]+815-cam["y"]+box["height"]/2)
        assert cv.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt)
        p.mouse.move(*pt);expect(p.get_by_test_id("target-inspection")).to_contain_text("中路外塔")
        p.get_by_test_id("attack-move-toggle").tap();p.mouse.move(*pt)
        p.wait_for_function("window.__TRILANE_TEST__.snapshot().attackAim?.status==='approach'")
        target=snap()["attackAim"];assert target["target"]["id"]=="tower-ember-mid-t1-20" and not target["preview"]["inRange"]
        close(target["preview"]["range"],rng);close(target["centerRange"],rng+25+target["target"]["radius"])
        if w==390:p.touchscreen.tap(*pt)
        else:p.mouse.click(*pt)
        assert snap()["order"]=={"type":"attack","targetId":"tower-ember-mid-t1-20"}
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        assert snap()["player"]==s["player"] and snap()["tick"]==s["tick"]
        p.get_by_test_id("shop-toggle").tap();expect(p.get_by_test_id("shop-dialog")).to_be_visible();expect(p.get_by_test_id("shop-access-state")).to_have_attribute("data-status","in-range")
        effect=p.get_by_test_id("item-effect-swift_gloves").locator("[data-stat=attackInterval]")
        expect(effect).to_be_visible();close(float(effect.get_attribute("data-before")),interval);close(float(effect.get_attribute("data-after")),interval/1.22)
        before=snap();p.get_by_test_id("buy-swift_gloves").tap();after=snap()
        assert after["player"]["gold"]==before["player"]["gold"]-510 and after["player"]["inventory"]==["swift_gloves"] and after["tick"]==before["tick"]
        close(after["player"]["stats"]["attackInterval"],interval/1.22);close(after["player"]["stats"]["attackRange"],rng)
        assert all(before["player"]["stats"][k]==after["player"]["stats"][k] for k in before["player"]["stats"] if k!="attackInterval")
        p.get_by_test_id("shop-dialog").get_by_role("button",name="关闭 B / Esc").tap();expect(p.get_by_test_id("shop-dialog")).to_have_count(0)
        p.get_by_test_id("recenter-hero").tap()
        beforeHelp=snap();open_help();help1=guide("help",rng,interval/1.22,extra=not baseline);close_help();same(beforeHelp,snap())
        assert not errors,errors
        print("R143_RESULT "+json.dumps({"hero":hero,"viewport":[w,h],"smooth":smooth,"baseline":baseline,"seed":s["seed"],"tick":s["tick"],"profileBefore":s["player"]["stats"],"profileAfter":after["player"]["stats"],"ground":g,"target":target,"actualGloveCost":510,"actualInventory":after["player"]["inventory"],"selectionGuide":selection,"beforeHelp":help0,"afterHelp":help1,"realTowerOrderAndStop":True,"actualStatePreserved":True,"profileReads":profileReads,"profileGeometry":profileGeometry,"pageErrors":errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for hero in STATS:
                for w,h in SIZES:scenario(b,a.url,w,h,a.smooth,hero,a.baseline)
        finally:b.close()
if __name__=="__main__":main()
