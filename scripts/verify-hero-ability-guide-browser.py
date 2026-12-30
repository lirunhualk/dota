"""Actual touch skill descriptions before match and read-only in-game help."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
S={
"guardian":[("裂地斩","斩击目标区域，对小范围敌人造成伤害。",60,5,"point",260),("磐石护盾","获得一个持续数秒的伤害护盾。",75,10,"self",0),("战意怒吼","回复生命并短暂提高移动速度。",70,12,"self",0),("山崩震击","重击目标区域，伤害并眩晕敌人。",125,32,"point",430)],
"ranger":[("贯风箭","向目标方向射出穿透箭矢。",55,5.5,"point",720),("箭雨","攻击目标区域并使敌人减速。",85,9,"point",620),("疾影翻滚","朝目标方向快速位移。",45,8,"point",300),("猎手专注","数秒内显著提高攻击速度。",110,30,"self",0)],
"arcanist":[("奥术弹","对一个敌方单位造成魔法伤害。",65,4.5,"unit",560),("霜冻领域","伤害目标区域并使敌人减速。",90,9,"point",610),("相位跃迁","瞬移到附近目标位置。",70,11,"point",360),("星陨","短暂延迟后轰击目标区域，造成伤害和眩晕。",150,38,"point",720)]}
def scenario(b,url,w,h,klass,baseline):
    p=b.new_page(viewport={"width":w,"height":h},has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
    def layout(e):
        e.scroll_into_view_if_needed();expect(e).to_be_in_viewport()
        assert e.evaluate("e=>{const r=e.getBoundingClientRect();return r.x>=0&&r.right<=innerWidth+1&&e.scrollWidth<=e.clientWidth+1}"),e.bounding_box()
    def guide(place,cls,visible=True):
        toggle=p.get_by_test_id("ability-guide-toggle-"+place);panel=p.get_by_test_id("ability-guide-"+place)
        if baseline:expect(toggle).to_have_count(0);expect(panel).to_have_count(0);return
        expect(toggle).to_be_visible();layout(toggle);toggle.tap();expect(toggle).to_have_attribute("aria-expanded","true");expect(panel).to_be_visible()
        for slot,(name,desc,mana,cd,target,rng) in zip("QWER",S[cls]):
            row=panel.get_by_test_id("ability-guide-row-"+slot);layout(row)
            expect(row).to_contain_text(name);expect(row).to_contain_text(desc);expect(row).to_have_attribute("data-mana-cost",str(mana));expect(row).to_have_attribute("data-cooldown-seconds",str(cd));expect(row).to_have_attribute("data-target-mode",target);expect(row).to_have_attribute("data-base-range",str(rng))
            expect(row).to_contain_text("自身" if target=="self" else "敌方单位" if target=="unit" else "地面")
            if place=="help":
                btn=p.get_by_test_id("ability-"+slot);expect(row).to_have_attribute("data-readiness",btn.get_attribute("data-readiness"))
                expect(row).to_have_attribute("data-mana-shortage",btn.get_attribute("data-mana-shortage"))
        layout(toggle);toggle.tap();expect(toggle).to_have_attribute("aria-expanded","false");expect(panel).to_have_count(0)
    try:
        p.goto(url,wait_until="networkidle");p.get_by_test_id("hero-"+klass).tap();expect(p.get_by_test_id("hero-"+klass)).to_have_attribute("aria-pressed","true")
        # Current menu card never exposes the full descriptions directly on parent.
        if baseline:assert all(desc not in p.get_by_test_id("main-menu").inner_text() for _,desc,*_ in S[klass])
        guide("menu",klass)
        # Actual selected hero remains correct, and choosing a different hero updates all rows.
        other=next(k for k in S if k!=klass);p.get_by_test_id("hero-"+other).tap()
        if not baseline:guide("menu",other)
        p.get_by_test_id("hero-"+klass).tap();expect(p.get_by_test_id("hero-"+klass)).to_have_attribute("aria-pressed","true");start=p.get_by_test_id("start-game");layout(start);start.tap()
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        before=snap()
        for slot,(_,desc,*_) in zip("QWER",S[klass]):assert desc in p.get_by_test_id("ability-"+slot).get_attribute("title")
        helpb=p.get_by_role("button",name="打开操作说明");helpb.tap();dialog=p.get_by_role("dialog",name="战场操作");expect(dialog).to_be_visible()
        if baseline:assert all(desc not in dialog.inner_text() for _,desc,*_ in S[klass])
        guide("help",klass)
        after=snap();assert after["tick"]==before["tick"] and after["timeScale"]==before["timeScale"]==.5 and after["player"]==before["player"] and after["order"]==before["order"]
        dialog.get_by_role("button",name="返回游戏 Esc").tap();expect(dialog).to_have_count(0)
        # Actual skill button still casts normally, and reading help is not a cast.
        slot={"guardian":"W","ranger":"R","arcanist":"E"}[klass];btn=p.get_by_test_id("ability-"+slot);before=snap();btn.tap()
        if klass=="arcanist":
            expect(p.get_by_test_id("targeting-status")).to_contain_text("相位跃迁")
            c=p.get_by_test_id("battle-canvas");p.get_by_test_id("recenter-hero").tap();p.wait_for_timeout(180);s=snap();r=c.bounding_box();hero=s["player"]["position"];cam=s["camera"];xy=(r["x"]+r["width"]/2+hero["x"]+65-cam["x"],r["y"]+r["height"]/2+hero["y"]-45-cam["y"])
            assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy);p.mouse.move(*xy);p.wait_for_timeout(140);v=snap()["abilityAim"];assert v and v["valid"],(v,snap()["camera"],xy);p.touchscreen.tap(*xy)
        p.wait_for_function("(v)=>window.__TRILANE_TEST__.snapshot().player.mana<v",arg=before["player"]["mana"])
        after=snap();cost=S[klass]["QWER".index(slot)][2];assert abs(before["player"]["mana"]-after["player"]["mana"]-cost)<1e-7 and before["tick"]==after["tick"]
        expect(btn).to_have_attribute("data-readiness","cooldown");helpb.tap();expect(dialog).to_be_visible();guide("help",klass)
        assert snap()["player"]==after["player"] and snap()["tick"]==after["tick"];dialog.get_by_role("button",name="返回游戏 Esc").tap();expect(dialog).to_have_count(0)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"hero":klass,"baseline":baseline,"menuAndHelpActualGuide":not baseline,"allFourConfiguredDetails":not baseline,"touchNoCastOnGuide":True,"actualSlot":slot,"actualManaCost":cost,"actualCooldownAfterCast":True,"pausedNativeStateUnchangedReading":True,"pageErrors":errors}),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for klass in S:scenario(b,a.url,w,h,klass,a.baseline)
        finally:b.close()
