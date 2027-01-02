"""Fixed natural Guardian E actual healing feedback, three separate real games per viewport."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
FIXTURES={"full":(30,840,840,0,"mouse"),"capped":(228,755.4411764705883,840,84.55882352941171,"keyboard"),"sufficient":(270,678.8294117647081,807.8294117647081,129,"mouse")}

def scenario(b,url,w,h,smooth,kind,baseline):
 at,before_hp,after_hp,gain,origin=FIXTURES[kind]
 p=b.new_page(viewport={"width":1368,"height":912},device_scale_factor=2 if smooth else 1);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 try:
  p.goto(url,wait_until="networkidle")
  if smooth:p.get_by_test_id("display-quality-menu").click()
  p.get_by_test_id("hero-guardian").click();p.get_by_test_id("start-game").click()
  p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked");p.keyboard.press("p");expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
  p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
  def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
  def tick(n):
   old=snap()["tick"];assert old<=n
   if old<n:p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30,true)",n-old)
   assert snap()["tick"]==n,(n,snap()["tick"]);p.wait_for_timeout(150)
  assert snap()["seed"]==20260728 and snap()["timeScale"]==.5
  tick(30);mm=p.get_by_test_id("minimap");r=mm.bounding_box();assert r
  p.mouse.click(r["x"]+r["width"]/2,r["y"]+r["height"]/2,button="right")
  assert snap()["order"]=={"type":"move","destination":{"x":1600,"y":1100}}
  p.set_viewport_size({"width":w,"height":h});p.mouse.move(w*.44,h*.44);p.wait_for_timeout(140)
  c=p.get_by_test_id("battle-canvas");c.focus();p.keyboard.press("Space");p.wait_for_timeout(140)
  tick(at);p.keyboard.press("Space");p.wait_for_timeout(140)
  p.evaluate("""window.r124inputs=[];for(const t of ['keydown','click'])document.addEventListener(t,e=>{if(e.isTrusted)window.r124inputs.push({type:t,key:e.key??null,target:e.target?.closest?.('[data-testid]')?.dataset?.testid??null,detail:e.detail??null})},true)""")
  e=p.get_by_test_id("ability-E");wbutton=p.get_by_test_id("ability-W");toast=p.locator(".toast")
  hp=p.locator(".hero-status .status-bar:not(.mana) b")
  def same(a,b,keys=("tick","time","order","camera","timeScale")):assert all(a[k]==b[k] for k in keys),[k for k in keys if a[k]!=b[k]]
  def toast_geometry():
   expect(toast).to_be_visible()
   a=toast.evaluate("""e=>{const r=e.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(e);const t=range.getBoundingClientRect();return {box:[r.left,r.top,r.right,r.bottom],text:[t.left,t.top,t.right,t.bottom],inViewport:r.left>=0&&r.top>=0&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,inside:t.left>=r.left&&t.right<=r.right+1&&t.top>=r.top&&t.bottom<=r.bottom+1,overflow:e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1,pointer:getComputedStyle(e).pointerEvents}}""")
   assert a["inViewport"] and a["inside"] and a["overflow"] and a["pointer"]=="none",a
   controls=p.locator(".quick-controls button, .ability-row button, [data-testid='attack-move-toggle'], [data-testid='move-target-toggle'], [data-testid='hold-position'], [data-testid='stop-command'], [data-testid='shop-toggle'], [data-testid='scoreboard-toggle']")
   hits=controls.evaluate_all("""es=>es.map(e=>{const r=e.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {id:e.dataset.testid||e.textContent,actual:e===hit||e.contains(hit)}})""")
   assert len(hits)==16 and all(x["actual"] for x in hits),hits
   return {"toast":a,"controls":hits}
  before=snap();assert before["tick"]==at and before["player"]["alive"] and before["player"]["level"]==1 and before["player"]["mana"]==330 and before["player"]["stats"]["maxHealth"]==840
  assert abs(before["player"]["health"]-before_hp)<1e-6,before
  expect(e).to_have_attribute("data-readiness","ready");expect(e).to_be_enabled();expect(hp).to_have_text(f"{math.ceil(before_hp)} / 840")
  if origin=="mouse":e.click()
  else:c.focus();p.keyboard.press("e")
  displayed={"full":"0","capped":"84.56","sufficient":"129"}[kind]
  expected="施放 战意怒吼" if baseline else f"施放 战意怒吼 · 实际回复 {displayed} 生命"
  expect(toast).to_have_text(expected);p.wait_for_timeout(120)
  after=snap();same(before,after);assert abs(after["player"]["health"]-after_hp)<1e-6 and abs(after["player"]["health"]-before["player"]["health"]-gain)<1e-6
  assert after["player"]["mana"]==260 and after["player"]["position"]==before["player"]["position"]
  assert all(before["player"][k]==after["player"][k] for k in before["player"] if k not in ("health","mana","statuses"))
  assert abs(float(displayed)-gain)<=.005000001
  assert after["player"]["statuses"]==[{"type":"move-speed","remaining":4,"magnitude":.24,"sourceId":"hero-verdant-1-1"}],after["player"]["statuses"]
  expect(p.get_by_test_id("player-effect-move-speed")).to_be_visible()
  expect(e).to_have_attribute("data-readiness","cooldown");expect(e.locator(".cooldown-cover")).to_have_text("12.0")
  expect(hp).to_have_text(f"{math.ceil(after_hp)} / 840")
  geo=toast_geometry();message=toast.inner_text();feed=p.locator(".event-feed").inner_text();assert ("回复" not in message)==baseline and "回复" not in feed
  # The longer receipt must not hide the actual speed effect or minimap.
  effect=p.get_by_test_id("player-effect-move-speed")
  ranges=effect.evaluate("""e=>{const r=document.createRange();r.selectNodeContents(e);const q=r.getBoundingClientRect();return [q.left,q.top,q.right,q.bottom]}""")
  tb=geo["toast"]["box"];assert min(tb[2],ranges[2])-max(tb[0],ranges[0])<=0 or min(tb[3],ranges[3])-max(tb[1],ranges[1])<=0,(tb,ranges)
  mapbox=mm.bounding_box();assert mapbox
  assert min(tb[2],mapbox["x"]+mapbox["width"])-max(tb[0],mapbox["x"])<=0 or min(tb[3],mapbox["y"]+mapbox["height"])-max(tb[1],mapbox["y"])<=0,(tb,mapbox)
  geo["effectText"]=ranges;geo["minimap"]=mapbox
  inputs=p.evaluate("window.r124inputs")
  assert any((x["type"]=="click" and x["target"]=="ability-E" and x["detail"]>0) if origin=="mouse" else (x["type"]=="keydown" and x["key"].lower()=="e") for x in inputs),inputs
  # The existing 2.4s toast still expires while native game time remains paused.
  if kind=="full":
   expect(toast).to_have_count(0,timeout=4000);same(after,snap());assert after["player"]==snap()["player"]
  c.focus();p.keyboard.press("e");expect(toast).to_have_text("战意怒吼还有 12.0 秒");reject=snap();same(after,reject);assert reject["player"]==after["player"]
  rejected=toast.inner_text();reject_geo=toast_geometry()
  # A different self skill is not healing feedback and retains its exact cost.
  wbutton.click();expect(toast).to_have_text("施放 磐石护盾");p.wait_for_timeout(120);other=snap();same(reject,other)
  assert other["player"]["health"]==reject["player"]["health"] and other["player"]["mana"]==185
  assert any(x["type"]=="shield" and x["remaining"]==5 and x["magnitude"]==198 for x in other["player"]["statuses"])
  expect(wbutton).to_have_attribute("data-readiness","cooldown");expect(wbutton.locator(".cooldown-cover")).to_have_text("10.0")
  assert not errors,errors
  return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"scenario":kind,"origin":origin,"tick":at,"beforeHp":before["player"]["health"],"afterHp":after["player"]["health"],"gain":after["player"]["health"]-before["player"]["health"],"beforeMana":330,"afterMana":260,"order":after["order"],"statuses":after["player"]["statuses"],"toast":message,"feed":feed,"geometry":geo,"rejected":rejected,"rejectedGeometry":reject_geo,"nonHealW":{"toast":toast.inner_text(),"mana":other["player"]["mana"],"hp":other["player"]["health"]},"inputs":inputs,"pageErrors":errors}
 finally:p.close()
def main():
 a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");x=a.parse_args()
 with sync_playwright() as pl:
  b=pl.chromium.launch(executable_path=x.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
  try:
   for w,h in [(1368,912),(1024,768),(390,844)]:
    for kind in FIXTURES:print("R124_RESULT "+json.dumps(scenario(b,x.url,w,h,x.smooth,kind,x.baseline),ensure_ascii=False),flush=True)
  finally:b.close()
if __name__=="__main__":main()
