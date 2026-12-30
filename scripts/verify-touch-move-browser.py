"""Trusted actual touch input, not injected DOM events: explicit move and cancel."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until='networkidle');page.get_by_test_id('hero-ranger').tap()
        page.get_by_test_id('start-game').tap();page.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');page.wait_for_timeout(400)
        # Observe the natural start touch path; only stage the parent fixture
        # after its native lock, if any, was released. No keyboard is used in
        # the measured touch-only sequence after the frozen gameplay setup.
        start_locked=page.evaluate('!!document.pointerLockElement')
        if start_locked:page.keyboard.press('Escape');page.wait_for_function('document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked')
        page.get_by_test_id('pause-toggle').tap();expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续')
        canvas=page.get_by_test_id('battle-canvas');mm=page.get_by_test_id('minimap');banner=page.get_by_test_id('targeting-status');move=page.get_by_test_id('move-target-toggle');attack=page.get_by_test_id('attack-move-toggle');hold=page.get_by_test_id('hold-position')
        def snap():return page.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def advance(tick):
            n=tick-snap()['tick'];assert n>=0
            events=page.evaluate('n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]',n);assert snap()['tick']==tick
            return events
        def mapxy(x,y):
            box=mm.bounding_box();assert box
            return (box['x']+math.floor(x/3200*box['width']+.5),box['y']+math.floor(y/2200*box['height']+.5))
        def tap_map(x,y):page.touchscreen.tap(*mapxy(x,y));page.wait_for_timeout(140)
        def physical_point(x,y):
            c=snap()['camera'];r=canvas.bounding_box();point=(r['x']+r['width']/2+x-c['x'],r['y']+r['height']/2+y-c['y'])
            assert canvas.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',point),(point,c)
            return point
        # Real existing keyboard commands used only to position the same frozen
        # native natural encounter; all measured controls below are real taps.
        advance(30);canvas.focus();page.keyboard.press('m');expect(banner).to_contain_text('强制移动 M');tap_map(1460,1160)
        d=snap()['order']['destination'];assert abs(d['x']-1458.8235294117646)<1e-6 and abs(d['y']-1161.9718309859154)<1e-6,d
        advance(255);canvas.focus();page.keyboard.press('h');page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        advance(294);page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(160);tap_map(1726,989)
        target=next(q for q in snap()['aiTactics'] if q['id']=='hero-ember-3-8');point=physical_point(1726,989)
        cam=snap()['camera'];r=canvas.bounding_box();ground={'x':cam['x']+point[0]-r['x']-r['width']/2,'y':cam['y']+point[1]-r['y']-r['height']/2}
        dist=math.hypot(ground['x']-target['position']['x'],ground['y']-target['position']['y']);assert target['radius']<dist<target['radius']+32,(ground,target,dist)
        # Monitor actual browser input types, without dispatching any events.
        page.evaluate("window.touchInputs=[]; for(const name of ['touchstart','pointerdown','mousedown'])document.addEventListener(name,e=>{if(e.isTrusted)window.touchInputs.push([name,e.pointerType||'']);},true)")
        before=snap()['order'];page.touchscreen.tap(*point);page.wait_for_timeout(140);assert snap()['order']==before
        if attack.is_visible():
            attack.tap();expect(banner).to_contain_text('攻击移动 A');page.touchscreen.tap(*point);page.wait_for_timeout(140)
            assert snap()['order']['type']=='attack' and snap()['order']['targetId']==target['id'],snap()['order']
            expect(banner).to_have_count(0)
        elif not baseline:raise AssertionError('touch-size A hidden')
        a_visible=attack.is_visible();prior=snap()
        if baseline:
            expect(move).to_have_count(0);page.touchscreen.tap(*point);page.wait_for_timeout(140);assert snap()['order']==prior['order']
            events=page.evaluate('window.touchInputs');assert any(a[0]=='touchstart' for a in events)
            assert not errors,errors
            return {'viewport':[w,h],'baseline':True,'startTouchLocked':start_locked,'touchAVisible':a_visible,'actualOrder':snap()['order'],'tapCannotPureMove':True,'groundDistance':dist,'trustedInputs':events}
        expect(move).to_be_visible();expect(move).to_be_enabled();expect(hold).to_be_visible()
        assert not start_locked,'touch start must not lock the mouse'
        boxes=[e.bounding_box() for e in [move,attack,hold,*[page.get_by_test_id('ability-'+k) for k in 'QWER']]]
        for box in boxes:assert box and box['x']>=0 and box['y']>=0 and box['x']+box['width']<=w+1 and box['y']+box['height']<=h+1,box
        for i,a in enumerate(boxes):
            for b in boxes[:i]:assert not (min(a['x']+a['width'],b['x']+b['width'])-max(a['x'],b['x'])>1 and min(a['y']+a['height'],b['y']+b['height'])-max(a['y'],b['y'])>1),(a,b)
        if w<=600:assert boxes[0]['height']>=30,boxes[0]
        move.tap();expect(move).to_have_attribute('aria-pressed','true');expect(banner).to_contain_text('强制移动 M');assert snap()['order']==prior['order']
        move.tap();expect(move).to_have_attribute('aria-pressed','false');expect(banner).to_have_count(0);assert snap()['order']==prior['order']
        move.tap();page.touchscreen.tap(*point);page.wait_for_timeout(150);during=snap();assert during['order']['type']=='move' and not during['order'].get('targetId'),during['order'];assert math.hypot(during['order']['destination']['x']-ground['x'],during['order']['destination']['y']-ground['y'])<2,(during['order'],ground)
        expect(banner).to_have_count(0);expect(move).to_have_attribute('aria-pressed','false')
        p0=during['player']['position'];events=advance(300);p1=snap()['player']['position'];assert math.hypot(p1['x']-p0['x'],p1['y']-p0['y'])>20
        assert not any(e['type']=='attack' and e.get('sourceId')=='hero-verdant-1-1' for e in events)
        move.tap();old=snap();tap_map(1230,1290);new=snap();assert new['order']['type']=='move' and not new['order'].get('targetId');assert math.hypot(new['order']['destination']['x']-1230,new['order']['destination']['y']-1290)<45,new['order'];assert math.hypot(new['camera']['x']-old['camera']['x'],new['camera']['y']-old['camera']['y'])<2
        expect(banner).to_have_count(0);hold.tap();assert snap()['order']['type']=='hold';assert snap()['player']['mana']==new['player']['mana']
        ev=page.evaluate('window.touchInputs');assert sum(x[0]=='touchstart' for x in ev)>=9 and any(x==['pointerdown','touch'] for x in ev)
        assert not errors,errors
        return {'viewport':[w,h],'baseline':False,'startTouchLocked':start_locked,'attackAndHoldVisible':True,'tapCancelPreservedOrder':True,'actualMove':during['order'],'nativeTravel':math.hypot(p1['x']-p0['x'],p1['y']-p0['y']),'mapMoveNoPan':True,'moveButtonHeight':boxes[0]['height'],'groundDistance':dist,'trustedTouchEvents':sum(x[0]=='touchstart' for x in ev),'pageErrors':errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()
