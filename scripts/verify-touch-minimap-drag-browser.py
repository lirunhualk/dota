"""Real trusted native Chromium touch gestures, not synthetic DOM mouse/touch events."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline,smooth=False):
    context=browser.new_context(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=2 if smooth else 1);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until='networkidle');
        if smooth:page.get_by_test_id('display-quality-menu').tap();expect(page.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        page.get_by_test_id('hero-ranger').tap();page.get_by_test_id('start-game').tap();page.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');assert page.evaluate('document.pointerLockElement===null')
        page.get_by_test_id('pause-toggle').tap();expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续');page.get_by_test_id('hold-position').tap()
        canvas=page.get_by_test_id('battle-canvas');
        if smooth:assert canvas.evaluate('e=>e.width===Math.round(e.getBoundingClientRect().width*1.35) && window.devicePixelRatio===2')
        mm=page.get_by_test_id('minimap');banner=page.get_by_test_id('targeting-status');attack=page.get_by_test_id('attack-move-toggle');move=page.get_by_test_id('move-target-toggle')
        box=mm.bounding_box();assert box
        def snap():return page.evaluate('window.__TRILANE_TEST__.snapshot()')
        def pos(fx,fy):
            p=(box['x']+box['width']*fx,box['y']+box['height']*fy);assert mm.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',p),(p,box)
            return p
        session=context.new_cdp_session(page)
        page.evaluate("window.mapInputs=[];for(const name of ['pointerdown','pointermove','pointerup','pointercancel','touchstart','touchmove','touchend','touchcancel','mousedown','mousemove','mouseup','click'])document.addEventListener(name,e=>{if(e.isTrusted)window.mapInputs.push([name,e.pointerType||'',e.target?.dataset?.testid||'']);},true)")
        def touch(kind,p=None):
            session.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if p is None else [{'x':p[0],'y':p[1],'id':1,'radiusX':2,'radiusY':2,'force':1}]});page.wait_for_timeout(140)
        def same_camera(cam):
            s=snap()['camera'];assert math.hypot(s['x']-cam['x'],s['y']-cam['y'])<2,(s,cam)
        def camera_at(fx,fy):
            s=snap()['camera'];dst=(max(w/2,min(3200-w/2,3200*fx)),max(h/2,min(2200-h/2,2200*fy)))
            assert math.hypot(s['x']-dst[0],s['y']-dst[1])<40,(s,dst);return s
        def order_at(mode,fx,fy):
            order=snap()['order'];assert order['type']==mode and not order.get('targetId'),order
            d=order['destination'];assert abs(d['x']-3200*fx)<40 and abs(d['y']-2200*fy)<40,d;return order
        initial=snap();assert initial['order']['type']=='hold';old=initial['camera'];touch('touchStart',pos(.5,.5));down=snap()['camera'];touch('touchMove',pos(.68,.25));held=snap()['camera'];assert snap()['order']==initial['order'] and snap()['tick']==initial['tick']
        if baseline:
            same_camera(old);assert math.hypot(down['x']-old['x'],down['y']-old['y'])<2
            touch('touchEnd');end=snap()['camera'];same_camera(old)
            ev=page.evaluate('window.mapInputs');assert any(x[:2]==['pointerdown','touch'] for x in ev) and any(x[0]=='touchmove' for x in ev) and any(x[0]=='touchend' for x in ev)
            # Existing tap (not a drag) still works on the exact same canvas.
            page.touchscreen.tap(*pos(.68,.25));page.wait_for_timeout(140);tapped=camera_at(.68,.25);assert snap()['order']==initial['order'] and not errors
            return {'viewport':[w,h],'baseline':True,'initial':old,'afterDown':down,'whileHeld':held,'afterRelease':end,'existingTap':tapped,'trustedInputs':ev,'heroOrderTickUnchanged':True}
        camera_at(.68,.25);assert math.hypot(down['x']-1600,down['y']-1100)<40
        touch('touchEnd');released=camera_at(.68,.25);assert snap()['order']==initial['order']
        # Captured touch leaves the minimap: freeze until re-entry; releasing
        # outside must not issue a hero command or retain camera drag.
        touch('touchStart',pos(.49,.55));touch('touchMove',pos(.58,.40));outside=camera_at(.58,.40)
        touch('touchMove',(w*.70,h*.45));same_camera(outside);touch('touchMove',pos(.62,.42));returned=camera_at(.62,.42)
        touch('touchMove',(w*.70,h*.45));same_camera(returned);touch('touchEnd');same_camera(returned);assert snap()['order']==initial['order']
        # Real A/M tap controls claim a release-only gesture; no intermediate
        # movement/order, and no compatibility click may pan the camera.
        attack.tap();expect(banner).to_contain_text('攻击移动 A');touch('touchStart',pos(.36,.42));touch('touchMove',pos(.65,.65));same_camera(returned);assert snap()['order']==initial['order']
        touch('touchEnd');a=order_at('attackMove',.65,.65);same_camera(returned);expect(banner).to_have_count(0)
        move.tap();expect(banner).to_contain_text('强制移动 M');touch('touchStart',pos(.37,.45));touch('touchMove',pos(.62,.62));same_camera(returned);assert snap()['order']==a
        touch('touchEnd');m=order_at('move',.62,.62);same_camera(returned);expect(banner).to_have_count(0)
        # Native cancel and release outside while armed never issue an order.
        move.tap();touch('touchStart',pos(.4,.40));touch('touchMove',pos(.59,.58));touch('touchCancel');assert snap()['order']==m;same_camera(returned)
        expect(banner).to_contain_text('强制移动 M');touch('touchStart',pos(.4,.40));touch('touchMove',(w*.7,h*.45));touch('touchEnd');assert snap()['order']==m;same_camera(returned);expect(banner).to_contain_text('强制移动 M');move.tap();expect(banner).to_have_count(0)
        # A new aim during an ordinary drag must not turn its release into an
        # attack or movement order (hybrid touch + physical keyboard).
        touch('touchStart',pos(.43,.48));touch('touchMove',pos(.59,.47));prior=camera_at(.59,.47);canvas.focus();page.keyboard.press('a');expect(banner).to_contain_text('攻击移动 A');touch('touchMove',pos(.33,.63));same_camera(prior);touch('touchEnd');same_camera(prior);assert snap()['order']==m;page.keyboard.press('Escape');expect(banner).to_have_count(0)
        # Cancel a real camera drag, no later ghost move; next touch works.
        touch('touchStart',pos(.44,.48));touch('touchMove',pos(.60,.47));cancel=camera_at(.60,.47);touch('touchCancel');same_camera(cancel)
        page.touchscreen.tap(*pos(.51,.60));page.wait_for_timeout(140);tap=camera_at(.51,.60);assert snap()['order']==m
        # Hybrid device: normal actual mouse movement still works after touch.
        page.mouse.click(*pos(.43,.31),button='right');page.wait_for_timeout(140);order_at('move',.43,.31);same_camera(tap)
        page.mouse.move(*pos(.46,.46));page.mouse.down();page.mouse.move(*pos(.63,.40));page.wait_for_timeout(140);mousecam=camera_at(.63,.40);page.mouse.up();page.wait_for_timeout(140);same_camera(mousecam)
        ev=page.evaluate('window.mapInputs');assert any(x[:2]==['pointerdown','touch'] for x in ev) and any(x[:2]==['pointercancel','touch'] for x in ev) and any(x[0]=='touchcancel' for x in ev)
        assert snap()['tick']==initial['tick'] and snap()['player']['position']==initial['player']['position'] and not errors,errors
        return {'viewport':[w,h],'baseline':False,'heldCamera':held,'touchReleaseStops':True,'outsideFreezeAndReenter':True,'attackMoveReleaseOnly':True,'pureMoveReleaseOnly':True,'nativeCancelNoOrder':True,'outsideReleaseNoOrder':True,'aimChangeNoOrder':True,'tapStillWorks':True,'hybridMouseWorks':True,'trustedTouchEvents':sum(x[0].startswith('touch') for x in ev),'heroPositionTickUnchanged':True,'pageErrors':errors}
    finally:context.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');p.add_argument('--smooth',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline,a.smooth),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()
