"""Exact natural current Arcanist Q raw damage and applied combat audit."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
FIX={"base":(270,22,1,142.6,"creep-ember-mid-melee-41",390),"item":(270,46,1,161.8,"creep-ember-mid-melee-41",390),"level":(1129,46,2,166.8,"creep-ember-mid-melee-69",368.57142857142856)}

def scenario(b,url,w,h,smooth,kind,baseline):
 at,sp,level,raw,tid,hp=FIX[kind]
 p=b.new_page(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1,has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 try:
  p.goto(url,wait_until="networkidle")
  if smooth:p.get_by_test_id("display-quality-menu").click()
  p.get_by_test_id("hero-arcanist").click()
  menu_toggle=p.get_by_test_id("ability-guide-toggle-menu");menu_toggle.scroll_into_view_if_needed();menu_toggle.tap()
  menu=p.get_by_test_id("ability-guide-menu");row=menu.get_by_test_id("ability-guide-row-Q");row.scroll_into_view_if_needed();expect(row).to_be_in_viewport()
  expect(row).to_contain_text("奥术弹");expect(row).to_contain_text("对一个敌方单位造成魔法伤害。")
  assert "原始伤害" not in row.inner_text() and "减免前" not in row.inner_text();expect(row.get_by_test_id("arcanist-q-raw-damage")).to_have_count(0)
  assert row.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
  menu_toggle.scroll_into_view_if_needed();menu_toggle.tap();expect(menu).to_have_count(0)
  p.get_by_test_id("start-game").click();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
  p.keyboard.press("p");expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续");p.keyboard.press("Escape")
  p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
  c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");helpb=p.get_by_role("button",name="打开操作说明")
  def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
  def same(a,b):assert all(a[k]==b[k] for k in ("tick","time","player","order","camera","timeScale")),[k for k in ("tick","time","player","order","camera","timeScale") if a[k]!=b[k]]
  def tick(n):
   old=snap()["tick"];assert old<=n,(old,n)
   event=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true).filter(e=>e.type==='levelUp'):[]",n-old)
   assert snap()["tick"]==n,(n,snap()["tick"]);p.wait_for_timeout(160);return event
  def layout(e):
   e.scroll_into_view_if_needed();expect(e).to_be_in_viewport()
   assert e.evaluate("e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&e.scrollWidth<=e.clientWidth+1}"),e.bounding_box()
  def read_help(phase,expected_sp,expected_level,expected_raw):
   before=snap();assert before["player"]["stats"]["spellPower"]==expected_sp and before["player"]["level"]==expected_level
   helpb.tap();dialog=p.get_by_role("dialog",name="战场操作");expect(dialog).to_be_visible()
   toggle=p.get_by_test_id("ability-guide-toggle-help");layout(toggle);toggle.tap()
   panel=p.get_by_test_id("ability-guide-help");expect(panel).to_be_visible()
   rows={}
   for slot,name,cost,cd in [("Q","奥术弹","65","4.5"),("W","霜冻领域","90","9"),("E","相位跃迁","70","11"),("R","星陨","150","38")]:
    row=panel.get_by_test_id("ability-guide-row-"+slot);layout(row);expect(row).to_contain_text(name)
    expect(row).to_have_attribute("data-mana-cost",cost);expect(row).to_have_attribute("data-cooldown-seconds",cd)
    btn=p.get_by_test_id("ability-"+slot)
    expect(row).to_have_attribute("data-readiness",btn.get_attribute("data-readiness"))
    text=row.inner_text();label=row.get_by_test_id("arcanist-q-raw-damage");raw_label=None
    if slot=="Q" and not baseline:
     expect(label).to_have_text(f"当前单次原始魔法伤害 {expected_raw}（减免前，非实际损血）")
     assert abs(float(label.get_attribute("data-raw-damage"))-expected_raw)<1e-9
     layout(label)
     geom=label.evaluate("""e=>{const r=e.getBoundingClientRect(),row=e.closest('article').getBoundingClientRect(),t=document.createRange();t.selectNodeContents(e);const q=t.getBoundingClientRect();const siblings=[...e.parentElement.children].filter(x=>x!==e).map(x=>{const a=x.getBoundingClientRect();return [a.left,a.top,a.right,a.bottom]});return {box:[r.left,r.top,r.right,r.bottom],text:[q.left,q.top,q.right,q.bottom],row:[row.left,row.top,row.right,row.bottom],siblings,contained:q.left>=row.left&&q.right<=row.right+1&&q.top>=row.top&&q.bottom<=row.bottom+1,visible:q.left>=0&&q.top>=0&&q.right<=innerWidth+1&&q.bottom<=innerHeight+1,overflow:e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1}}""")
     assert geom["contained"] and geom["visible"] and geom["overflow"],geom
     a=geom["text"];assert all(min(a[2],z[2])-max(a[0],z[0])<=0 or min(a[3],z[3])-max(a[1],z[1])<=0 for z in geom["siblings"]),geom
     raw_label={"text":label.inner_text(),"value":float(label.get_attribute("data-raw-damage")),"geometry":geom}
    else:
     expect(label).to_have_count(0);assert "原始魔法伤害" not in text and "减免前" not in text
     if slot=="Q":assert str(expected_raw) not in text
    # Existing skill-button tooltips remain the original legal/readiness path.
    assert "原始魔法伤害" not in btn.get_attribute("title")
    rows[slot]={"text":text,"bounds":row.bounding_box(),"readiness":row.get_attribute("data-readiness"),"rawLabel":raw_label}
   layout(toggle);toggle.tap();expect(panel).to_have_count(0)
   close=dialog.get_by_role("button",name="返回游戏 Esc");layout(close);assert close.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))}");close.tap();expect(dialog).to_have_count(0)
   same(before,snap())
   return {"phase":phase,"tick":before["tick"],"level":expected_level,"spellPower":expected_sp,"rawFormula":expected_raw,"rows":rows}
  assert snap()["seed"]==20260728 and snap()["timeScale"]==.5
  tick(30);reads=[read_help("initial",22,1,142.6)]
  # Fixed large minimap for exact same native route coordinates.
  p.set_viewport_size({"width":1368,"height":912});p.mouse.move(650,400);p.wait_for_timeout(130)
  purchase=None
  if kind!="base":
   prior=snap();p.get_by_test_id("shop-toggle").click();shop=p.get_by_test_id("shop-dialog");expect(shop).to_be_visible()
   item=p.get_by_test_id("buy-sage_orb");item.scroll_into_view_if_needed();expect(item).to_be_enabled()
   preview=p.get_by_test_id("item-effect-sage_orb").locator('[data-stat="spellPower"]')
   expect(preview).to_have_attribute("data-before","22");expect(preview).to_have_attribute("data-after","46")
   item.click();p.wait_for_timeout(130);bought=snap()
   assert bought["player"]["stats"]["spellPower"]==46 and prior["player"]["gold"]-bought["player"]["gold"]==620 and "sage_orb" in bought["player"]["inventory"]
   assert bought["player"]["mana"]-prior["player"]["mana"]==180 and bought["tick"]==prior["tick"]
   shop.get_by_role("button",name="关闭 B / Esc").click();expect(shop).to_have_count(0)
   purchase={"oldSpellPower":22,"newSpellPower":46,"cost":620,"manaGain":180,"tick":bought["tick"]}
   p.set_viewport_size({"width":w,"height":h});p.mouse.move(w*.45,h*.45);p.wait_for_timeout(120);reads.append(read_help("purchased",46,1,161.8))
   p.set_viewport_size({"width":1368,"height":912});p.mouse.move(650,400);p.wait_for_timeout(120)
  box=mm.bounding_box();assert (box["width"],box["height"])==(204,142)
  world=(1120,1300) if kind=="level" else (1600,1100)
  xy=(math.floor(world[0]/3200*204+.5),math.floor(world[1]/2200*142+.5))
  p.mouse.click(box["x"]+xy[0],box["y"]+xy[1],button="right")
  dst={"x":xy[0]/204*3200,"y":xy[1]/142*2200}
  assert snap()["order"]=={"type":"move","destination":dst},(dst,snap()["order"])
  p.set_viewport_size({"width":w,"height":h});p.mouse.move(w*.45,h*.45);p.wait_for_timeout(140)
  ev=tick(at);s=snap();assert s["player"]["alive"] and s["player"]["stats"]["spellPower"]==sp and s["player"]["level"]==level and s["order"]=={"type":"idle"}
  if kind=="level":assert any(e["type"]=="levelUp" and e["heroId"]=="hero-verdant-1-1" and e["level"]==2 and e["tick"]==at for e in ev),ev
  reads.append(read_help("naturalLevel" if kind=="level" else "combat",sp,level,raw))
  target=next(q for q in snap()["creepTactics"] if q["id"]==tid);assert target["alive"] and target["team"]=="ember"
  box=mm.bounding_box();x=box["x"]+box["width"]*target["position"]["x"]/3200;y=box["y"]+box["height"]*target["position"]["y"]/2200
  p.mouse.click(x,y);p.wait_for_timeout(150);s=snap();r=c.bounding_box()
  point=(r["x"]+r["width"]/2+target["position"]["x"]-s["camera"]["x"],r["y"]+r["height"]/2+target["position"]["y"]-s["camera"]["y"])
  assert c.evaluate("(e,p)=>document.elementFromPoint(...p)===e",point),(point,s["camera"])
  p.mouse.move(*point);c.focus();p.keyboard.press("q");p.wait_for_timeout(150)
  expect(p.get_by_test_id("targeting-status")).to_be_visible();expect(p.get_by_test_id("target-inspection")).to_have_attribute("data-target-id",tid)
  before=snap();assert before["abilityAim"]["valid"] and before["abilityAim"]["targetId"]==tid
  assert before["inspection"]["kind"]=="creep" and abs(before["inspection"]["health"]-hp)<1e-6 and before["inspection"]["armor"]==2,before["inspection"]
  p.mouse.click(*point);expect(p.get_by_test_id("targeting-status")).to_have_count(0);p.wait_for_timeout(150)
  after=snap();assert all(before[k]==after[k] for k in ("tick","time","order","camera","timeScale"))
  assert before["player"]["mana"]-after["player"]["mana"]==65 and all(before["player"][k]==after["player"][k] for k in before["player"] if k!="mana")
  hits=[d for d in after["damagePopups"] if d["targetId"]==tid and d["direction"]=="outgoing"];assert hits and abs(hits[-1]["amount"]-raw*.82)<1e-6,hits
  assert after["inspection"]["id"]==tid and abs(before["inspection"]["health"]-after["inspection"]["health"]-hits[-1]["amount"])<1e-6
  expect(p.get_by_test_id("ability-Q")).to_have_attribute("data-readiness","cooldown")
  reads.append(read_help("cooldown",sp,level,raw))
  assert not errors,errors
  return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"scenario":kind,"seed":20260728,"purchase":purchase,"levelEvents":ev,"reads":reads,"nativeTarget":tid,"nativeRaw":raw,"settledDamage":hits[-1]["amount"],"actualHealthLoss":before["inspection"]["health"]-after["inspection"]["health"],"targetArmor":2,"actualManaCost":65,"sameTick":at,"point":point,"pageErrors":errors}
 finally:p.close()
def main():
 a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");x=a.parse_args()
 with sync_playwright() as pl:
  b=pl.chromium.launch(executable_path=x.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
  try:
   for w,h in [(1368,912),(1024,768),(390,844)]:
    for kind in FIX:print("R125_RESULT "+json.dumps(scenario(b,x.url,w,h,x.smooth,kind,x.baseline),ensure_ascii=False),flush=True)
  finally:b.close()
if __name__=="__main__":main()
